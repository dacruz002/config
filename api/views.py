from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.http import urlsafe_base64_decode

from rest_framework import status
from rest_framework.authtoken.models import Token
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from accounts.forms import SignUpForm
from accounts.backends import EmailBackend
from accounts.views import send_verification_email

from assistant.llm import stream_ai, HISTORY_LIMIT
from assistant.models import (
    AssistantPersona,
    ChatMessage,
    ChatSession,
    PricingConfig,
    BillingLog,
)
from assistant.services import (
    _random_persona_defaults,
    close_or_discard_session,
)
from assistant.tts import generate_speech

from profiles.models import UserProfile

from wallet.models import WalletTransaction
from wallet import paypal

from django.db.models import Sum

from .serializers import (
    PersonaSerializer,
    ChatMessageSerializer,
    ProfileSerializer,
    WalletSerializer,
    WalletTransactionSerializer,
)


# ==================================================
# AUTH
# ==================================================

@api_view(["POST"])
@permission_classes([AllowAny])
def api_signup(request):
    form = SignUpForm(request.data)

    if not form.is_valid():
        return Response(
            form.errors,
            status=status.HTTP_400_BAD_REQUEST
        )

    user = form.save()
    user.is_active = False
    user.save(update_fields=["is_active"])

    send_verification_email(request, user)

    return Response(
        {
            "detail": (
                "Verification email sent. "
                "Please check your inbox."
            )
        },
        status=status.HTTP_201_CREATED
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def api_verify_email(request):
    uidb64 = request.data.get("uid")
    token = request.data.get("token")

    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(pk=uid)

    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is None or not default_token_generator.check_token(user, token):
        return Response(
            {"detail": "Invalid or expired verification link."},
            status=status.HTTP_400_BAD_REQUEST
        )

    user.is_active = True
    user.save(update_fields=["is_active"])

    auth_token, _ = Token.objects.get_or_create(user=user)

    return Response({"token": auth_token.key})


@api_view(["POST"])
@permission_classes([AllowAny])
def api_login(request):
    email = request.data.get("email", "").strip()
    password = request.data.get("password", "")

    backend = EmailBackend()

    user = backend.authenticate(
        request,
        username=email,
        password=password
    )

    if user is None:
        return Response(
            {
                "detail": (
                    "Invalid email or password, or "
                    "account not yet verified."
                )
            },
            status=status.HTTP_401_UNAUTHORIZED
        )

    auth_token, _ = Token.objects.get_or_create(user=user)

    return Response({"token": auth_token.key})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_logout(request):
    request.user.auth_token.delete()

    return Response({"detail": "Logged out."})


# ==================================================
# PERSONA
# ==================================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_persona(request):
    persona, _ = AssistantPersona.objects.get_or_create(
        user=request.user,
        defaults=_random_persona_defaults(),
    )

    return Response(PersonaSerializer(persona).data)


# ==================================================
# CHAT
# ==================================================

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_new_chat(request):
    active = ChatSession.objects.filter(
        user=request.user,
        active=True
    ).first()

    if active:
        return Response({"session_id": active.id})

    wallet = request.user.wallet
    pricing = PricingConfig.objects.first()

    if not pricing:
        return Response(
            {"detail": "Pricing configuration not found."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE
        )

    if wallet.balance < pricing.cost_per_minute:
        return Response(
            {
                "detail": (
                    f"You need at least "
                    f"£{pricing.cost_per_minute} "
                    f"to start a session."
                )
            },
            status=status.HTTP_402_PAYMENT_REQUIRED
        )

    allowed_seconds = int(
        (wallet.balance / pricing.cost_per_minute) * 60
    )

    session = ChatSession.objects.create(
        user=request.user,
        title="New Chat",
        active=True,
        allowed_seconds=allowed_seconds,
    )

    return Response(
        {"session_id": session.id},
        status=status.HTTP_201_CREATED
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_chat_messages(request, session_id):
    session = get_object_or_404(
        ChatSession,
        id=session_id,
        user=request.user
    )

    messages = session.messages.order_by("created_at")

    return Response(
        ChatMessageSerializer(messages, many=True).data
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_stream_message(request, session_id):
    """
    Mirrors assistant.views.stream_message exactly -- same
    deferred billing/persistence logic, same history assembly,
    same failure handling. Kept as a separate implementation
    (rather than a shared import) since the web version reads
    session_id from POST body while this reads it from the URL;
    a future refactor could extract the shared generator into
    assistant/services.py if that duplication becomes annoying.
    """

    message = request.data.get("message", "").strip()

    if not message:
        return Response(
            {"detail": "Message cannot be empty."},
            status=status.HTTP_400_BAD_REQUEST
        )

    session = ChatSession.objects.filter(
        id=session_id,
        user=request.user,
    ).first()

    if not session:
        return Response(
            {"detail": "Conversation not found."},
            status=status.HTTP_404_NOT_FOUND
        )

    pricing = PricingConfig.objects.first()

    if not pricing:
        return Response(
            {"detail": "Pricing configuration not found."},
            status=status.HTTP_503_SERVICE_UNAVAILABLE
        )

    wallet = request.user.wallet

    if not session.active:

        if wallet.balance < pricing.cost_per_minute:
            return Response(
                {
                    "detail": (
                        "Insufficient balance to "
                        "continue this conversation."
                    )
                },
                status=status.HTTP_402_PAYMENT_REQUIRED
            )

        session.active = True
        session.billing_started_at = None
        session.allowed_seconds = int(
            (wallet.balance / pricing.cost_per_minute) * 60
        )
        session.last_activity = timezone.now()
        session.save()

    if wallet.balance < pricing.cost_per_minute:
        return Response(
            {"detail": "Insufficient balance."},
            status=status.HTTP_402_PAYMENT_REQUIRED
        )

    persona, _ = AssistantPersona.objects.get_or_create(
        user=request.user,
        defaults=_random_persona_defaults(),
    )

    history_qs = session.messages.order_by(
        "-created_at"
    )[:HISTORY_LIMIT]

    history = [
        {"role": m.role, "message": m.message}
        for m in reversed(list(history_qs))
    ]

    def generate():

        full_reply = ""
        first_token = True
        user_message_saved = False

        try:

            for token in stream_ai(
                    message,
                    history=history,
                    persona_name=persona.name,
            ):

                if first_token:

                    first_token = False

                    ChatMessage.objects.create(
                        session=session,
                        role="user",
                        message=message
                    )

                    user_message_saved = True

                    if (
                            not session.title
                            or session.title == "New Chat"
                    ):

                        title = message.strip()

                        if len(title) > 50:
                            title = title[:47] + "..."

                        session.title = title

                    if session.billing_started_at is None:
                        session.billing_started_at = (
                            timezone.now()
                        )

                    session.save(
                        update_fields=[
                            "title",
                            "billing_started_at"
                        ]
                    )

                full_reply += token

                yield token

        except Exception:

            if not user_message_saved:
                yield (
                    "\n\n⚠️ The assistant is "
                    "temporarily unavailable. "
                    "Please try again."
                )

                return

            interruption_note = (
                "\n\n⚠️ Response interrupted. "
                "Please try again."
            )

            full_reply += interruption_note

            yield interruption_note

        if user_message_saved:
            ChatMessage.objects.create(
                session=session,
                role="assistant",
                message=full_reply
            )

            session.last_activity = timezone.now()

            session.save(
                update_fields=["last_activity"]
            )

    response = StreamingHttpResponse(
        generate(),
        content_type="text/plain",
    )

    response["X-Accel-Buffering"] = "no"
    response["Cache-Control"] = "no-cache"

    return response


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_end_session(request):
    session = ChatSession.objects.filter(
        user=request.user,
        active=True
    ).first()

    if not session:
        return Response(
            {"detail": "No active session."},
            status=status.HTTP_404_NOT_FOUND
        )

    was_deleted = close_or_discard_session(session)

    if was_deleted:
        return Response({
            "duration_seconds": 0,
            "amount": "0.00"
        })

    session.refresh_from_db()

    return Response({
        "duration_seconds": session.duration_seconds,
        "amount": str(session.amount_charged),
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_session_status(request):
    session = ChatSession.objects.filter(
        user=request.user,
        active=True
    ).first()

    # No active session currently exists.
    if not session:
        return Response({
            "active": False,
            "reason": "no_session",
        })

    inactive_for = (
            timezone.now() - session.last_activity
    )

    # Automatically close stale sessions.
    if inactive_for > timedelta(minutes=10):
        close_or_discard_session(session)

        return Response({
            "active": False,
            "reason": "timeout",
        })

    # Session exists but billing has not started yet.
    if session.billing_started_at is None:
        return Response({
            "active": True,
            "billing_started": False,
            "remaining_seconds":
                session.allowed_seconds,
        })

    elapsed = int(
        (
                timezone.now() -
                session.billing_started_at
        ).total_seconds()
    )

    remaining = max(
        0,
        session.allowed_seconds - elapsed
    )

    # Allocated session time has been exhausted.
    if remaining <= 0:
        close_or_discard_session(session)

        return Response({
            "active": False,
            "reason": "time_exhausted",
        })

    return Response({
        "active": True,
        "billing_started": True,
        "remaining_seconds": remaining,
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_speak(request):
    text = request.data.get("text", "").strip()

    if not text:
        return Response(
            {"detail": "No text provided."},
            status=status.HTTP_400_BAD_REQUEST
        )

    persona, _ = AssistantPersona.objects.get_or_create(
        user=request.user,
        defaults=_random_persona_defaults(),
    )

    try:
        audio_url = generate_speech(
            text,
            voice=persona.voice_model,
        )

    except Exception:
        return Response({
            "audio_url": None,
            "detail": "Voice generation failed."
        })

    # Mobile needs a full absolute URL -- there's no browser
    # context to resolve a relative /media/... path against,
    # unlike the web templates.
    return Response({
        "audio_url": request.build_absolute_uri(audio_url)
    })


# ==================================================
# WALLET
# ==================================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_wallet(request):
    return Response(
        WalletSerializer(request.user.wallet).data
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_wallet_transactions(request):
    transactions = WalletTransaction.objects.filter(
        user=request.user
    ).order_by("-created_at")[:50]

    return Response(
        WalletTransactionSerializer(
            transactions, many=True
        ).data
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_create_order(request):
    amount = request.data.get("amount")

    try:
        amount = Decimal(str(amount))

        if amount <= 0:
            raise ValueError()

    except Exception:
        return Response(
            {"detail": "Invalid amount."},
            status=status.HTTP_400_BAD_REQUEST
        )

    # The mobile app opens approval_url in an in-app browser
    # (Capacitor's Browser plugin) rather than redirecting the
    # whole app. PayPal still needs real return/cancel URLs --
    # these point at the existing web bridge pages, which the
    # in-app browser watches for to know when to close itself.
    return_url = (
        request.build_absolute_uri(
            "/wallet/mobile-payment-success/"
        )
    )

    cancel_url = (
        request.build_absolute_uri(
            "/wallet/mobile-payment-cancel/"
        )
    )

    try:
        order = paypal.create_order(
            amount, return_url, cancel_url
        )

    except Exception:
        return Response(
            {"detail": "Unable to reach PayPal right now."},
            status=status.HTTP_502_BAD_GATEWAY
        )

    approval_url = paypal.get_approval_url(order)

    if not approval_url:
        return Response(
            {"detail": "PayPal did not return a checkout link."},
            status=status.HTTP_502_BAD_GATEWAY
        )

    WalletTransaction.objects.create(
        user=request.user,
        amount=amount,
        paypal_order_id=order["id"],
        status="pending",
    )

    return Response({
        "approval_url": approval_url,
        "order_id": order["id"],
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_payment_status(request, order_id):
    transaction = WalletTransaction.objects.filter(
        paypal_order_id=order_id,
        user=request.user,
    ).first()

    if not transaction:
        return Response(
            {"detail": "Transaction not found."},
            status=status.HTTP_404_NOT_FOUND
        )

    return Response({
        "status": transaction.status,
        "amount": str(transaction.amount),
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def api_capture_payment(request, order_id):
    transaction = WalletTransaction.objects.filter(
        paypal_order_id=order_id,
        user=request.user,
    ).first()

    if not transaction:
        return Response(
            {"detail": "Transaction not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    # Already completed — do not credit the wallet again.
    if transaction.status == "completed":
        return Response({
            "status": "completed",
            "amount": str(transaction.amount),
        })

    try:
        result = paypal.capture_order(order_id)

    except Exception:
        # The buyer may simply not have approved the PayPal
        # order yet. The mobile app can safely try again.
        return Response(
            {"status": "pending"},
            status=status.HTTP_200_OK,
        )

    if result.get("status") == "COMPLETED":
        wallet = transaction.user.wallet

        wallet.credit(transaction.amount)

        transaction.status = "completed"
        transaction.save(update_fields=["status"])

        return Response({
            "status": "completed",
            "amount": str(transaction.amount),
        })

    return Response({
        "status": "pending",
        "amount": str(transaction.amount),
    })

# ==================================================
# PROFILE
# ==================================================

@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def api_profile(request):
    profile, _ = UserProfile.objects.get_or_create(
        user=request.user
    )

    if request.method == "GET":
        return Response(ProfileSerializer(profile).data)

    serializer = ProfileSerializer(
        profile,
        data=request.data,
        partial=True
    )

    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)

    return Response(
        serializer.errors,
        status=status.HTTP_400_BAD_REQUEST
    )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def api_remove_photo(request):
    profile, _ = UserProfile.objects.get_or_create(
        user=request.user
    )

    if profile.photo:
        profile.photo.delete(save=False)

    profile.photo = None
    profile.save()

    return Response({"detail": "Profile photo removed."})


# ==================================================
# DASHBOARD (lightweight summary for a mobile home tab)
# ==================================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def api_dashboard_summary(request):
    wallet = request.user.wallet

    # Most recent completed billing record.
    # This represents the user's latest charged session.
    last_billing = (
        BillingLog.objects
        .filter(
            user=request.user,
        )
        .order_by("-created_at")
        .first()
    )

    last_session_spent = (
        last_billing.amount
        if last_billing
        else Decimal("0.00")
    )

    active_session = (
        ChatSession.objects
        .filter(
            user=request.user,
            active=True,
        )
        .first()
    )

    return Response({
        "wallet_balance": str(wallet.balance),

        "last_session_spent": str(
            last_session_spent
        ),

        "active_session_id": (
            active_session.id
            if active_session
            else None
        ),
    })
