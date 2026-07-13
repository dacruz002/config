import logging
from datetime import timedelta

from django.shortcuts import redirect, render
from django.http import JsonResponse
from django.utils import timezone
from decimal import Decimal
from wallet.models import Wallet
import json
import time
from django.http import StreamingHttpResponse
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse

from .llm import stream_ai, HISTORY_LIMIT
from .models import BillingLog, PricingConfig, ChatSession, ChatMessage, AssistantPersona
from .services import close_session, close_or_discard_session, process_message, _random_persona_defaults
from .tts import generate_speech


logger = logging.getLogger(__name__)


@login_required
def new_chat(request):

    # -----------------------------
    # Resume active session
    # -----------------------------
    active = ChatSession.objects.filter(
        user=request.user,
        active=True
    ).first()

    if active is not None:

        return redirect(
            "chat_session",
            session_id=active.id
        )


    # -----------------------------
    # Load wallet & pricing
    # -----------------------------
    wallet = request.user.wallet

    pricing = PricingConfig.objects.first()

    if not pricing:

        return render(
            request,
            "assistant/error.html",
            {
                "message":
                    "Pricing configuration not found."
            }
        )


    if wallet.balance < pricing.cost_per_minute:

        return render(
            request,
            "assistant/error.html",
            {
                "message":
                    f"You need at least "
                    f"£{pricing.cost_per_minute} "
                    f"to start a session."
            }
        )


    # -----------------------------
    # Convert wallet balance
    # into seconds
    # -----------------------------
    allowed_minutes = (
        wallet.balance
        / pricing.cost_per_minute
    )

    allowed_seconds = int(
        allowed_minutes * 60
    )


    # -----------------------------
    # Create session
    # -----------------------------
    session = ChatSession.objects.create(
        user=request.user,
        title="New Chat",
        active=True,
        allowed_seconds=allowed_seconds
    )


    return redirect(
        "chat_session",
        session_id=session.id
    )


@login_required
def chat_page(request, session_id=None):

    wallet = request.user.wallet
    pricing = PricingConfig.objects.first()

    if not pricing:
        return render(
            request,
            "assistant/error.html",
            {
                "message": "Pricing configuration not found."
            }
        )

    # User must have at least one minute worth of credit
    if wallet.balance < pricing.cost_per_minute:

        return render(
            request,
            "assistant/error.html",
            {
                "message": (
                    f"Insufficient balance. "
                    f"You need at least £{pricing.cost_per_minute}."
                )
            }
        )

    # ---------------------------------
    # OPEN SPECIFIC CONVERSATION
    # ---------------------------------

    if session_id:

        session = ChatSession.objects.filter(
            id=session_id,
            user=request.user
        ).first()

        if not session:

            return redirect(
                "/assistant/conversations/"
            )

    # ---------------------------------
    # NORMAL CHAT ENTRY
    # ---------------------------------

    else:

        session = ChatSession.objects.filter(
            user=request.user
        ).order_by(
            "-started_at"
        ).first()

    chat_messages = []

    if session:

        chat_messages = session.messages.order_by(
            "created_at"
        )

    persona, _ = AssistantPersona.objects.get_or_create(
        user=request.user,
        defaults=_random_persona_defaults(),
    )

    return render(
        request,
        "assistant/chat.html",
        {
            "chat_messages": chat_messages,
            "active_session": (
                session.active
                if session else False
            ),
            "session_id": (
                session.id
                if session else None
            ),
            "persona": persona,
        }
    )


@login_required
def chat(request):

    if request.method != "POST":

        return JsonResponse(
            {"error": "Invalid request"},
            status=400
        )

    message = request.POST.get("message")
    session_id = request.POST.get("session_id")

    result = process_message(
        request.user,
        message,
        session_id
    )

    if "reply" in result:

        persona, _ = AssistantPersona.objects.get_or_create(
            user=request.user,
            defaults=_random_persona_defaults(),
        )

        audio_url = generate_speech(
            result["reply"],
            voice=persona.voice_model,
        )

        result["audio_url"] = audio_url

    return JsonResponse(result)


@login_required
def end_session(request):

    if request.method != "POST":

        return JsonResponse(
            {"error": "Invalid request"},
            status=400
        )

    session = ChatSession.objects.filter(
        user=request.user,
        active=True
    ).first()

    if not session:

        return JsonResponse({
            "error": "No active session"
        })

    # -----------------------------
    # Discard empty sessions instead
    # of closing/billing them
    # -----------------------------
    was_deleted = close_or_discard_session(session)

    if was_deleted:

        return JsonResponse({
            "duration_seconds": 0,
            "amount": "0.00",
            "redirect":
                "/assistant/conversations/"
        })

    session.refresh_from_db()

    return JsonResponse({
        "duration_seconds":
            session.duration_seconds,
        "amount":
            str(session.amount_charged),
        "redirect":
            "/assistant/conversations/"
    })


@login_required
def session_status(request):

    session = ChatSession.objects.filter(
        user=request.user,
        active=True
    ).first()


    if not session:

        return JsonResponse({
            "active": False
        })


    # ----------------------------------
    # Auto-close inactive sessions
    # ----------------------------------

    inactive_for = (
        timezone.now()
        - session.last_activity
    )

    if inactive_for > timedelta(minutes=10):

        close_or_discard_session(session)

        return JsonResponse({
            "active": False
        })


    # ----------------------------------
    # Billing has NOT started yet
    # ----------------------------------

    if session.billing_started_at is None:

        return JsonResponse({
            "active": True,
            "billing_started": False,
            "remaining_seconds":
                session.allowed_seconds,
        })


    # ----------------------------------
    # Billing already running
    # ----------------------------------

    elapsed = int(
        (
            timezone.now()
            - session.billing_started_at
        ).total_seconds()
    )

    remaining = max(
        0,
        session.allowed_seconds
        - elapsed
    )


    # ----------------------------------
    # Auto-close expired sessions
    # ----------------------------------

    if remaining <= 0:

        close_or_discard_session(session)

        return JsonResponse({
            "active": False
        })


    # ----------------------------------
    # Normal active response
    # ----------------------------------

    return JsonResponse({
        "active": True,
        "billing_started": True,
        "remaining_seconds": remaining,
    })


@login_required
def conversations(request):

    return redirect("/dashboard")

@login_required
def stream_message(request):

    message = request.POST.get(
        "message",
        ""
    ).strip()

    session_id = request.POST.get(
        "session_id"
    )


    if not message:

        return StreamingHttpResponse(
            iter([""]),
            content_type="text/plain",
        )


    # -----------------------------
    # Load conversation
    # -----------------------------
    session = ChatSession.objects.filter(
        id=session_id,
        user=request.user,
    ).first()


    if not session:

        return StreamingHttpResponse(
            iter(["Conversation not found."]),
            content_type="text/plain",
            status=400
        )


    pricing = PricingConfig.objects.first()

    if not pricing:

        return StreamingHttpResponse(
            iter(["Pricing configuration not found."]),
            content_type="text/plain",
            status=400
        )


    wallet = request.user.wallet


    # -----------------------------
    # Reactivate old conversation
    # -----------------------------
    if not session.active:

        if wallet.balance < pricing.cost_per_minute:

            return StreamingHttpResponse(
                iter([
                    "Insufficient balance to continue this conversation."
                ]),
                content_type="text/plain",
                status=400
            )


        session.active = True

        session.billing_started_at = None

        session.allowed_seconds = int(
            (
                wallet.balance
                / pricing.cost_per_minute
            ) * 60
        )

        session.last_activity = (
            timezone.now()
        )

        session.save()


    # -----------------------------
    # Normal balance check
    # -----------------------------
    if wallet.balance < pricing.cost_per_minute:

        return StreamingHttpResponse(
            iter(["Insufficient balance."]),
            content_type="text/plain",
            status=400
        )


    # -----------------------------
    # Build conversation history for
    # context (existing messages only --
    # this request's message is passed
    # separately)
    # -----------------------------
    history_qs = session.messages.order_by(
        "-created_at"
    )[:HISTORY_LIMIT]

    history = [
        {
            "role": m.role,
            "message": m.message
        }
        for m in reversed(list(history_qs))
    ]

    persona, _ = AssistantPersona.objects.get_or_create(
        user=request.user,
        defaults=_random_persona_defaults(),
    )


    # -----------------------------
    # Stream AI response
    #
    # We deliberately do NOT save the
    # user message, set the title, or
    # start billing here. All of that
    # is deferred to the moment the
    # first token actually arrives
    # inside generate() below -- this
    # guarantees we never bill, or
    # leave an orphaned unanswered
    # message, for a request that
    # fails before producing anything.
    # -----------------------------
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

                # -----------------------------
                # First token confirmed --
                # NOW it's safe to persist the
                # user message, set the title,
                # and start the billing clock.
                # -----------------------------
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
                        or
                        session.title == "New Chat"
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

            logger.exception(
                "stream_ai failed for session %s",
                session.id
            )

            if not user_message_saved:

                # -----------------------------
                # Nothing was billed and nothing
                # was saved -- the request simply
                # never produced a single token.
                # Nothing further to clean up.
                # -----------------------------
                yield (
                    "\n\n⚠️ The assistant is "
                    "temporarily unavailable. "
                    "Please try again."
                )

                return

            # -----------------------------
            # A partial reply was already
            # streamed to the user and billing
            # has already started -- save what
            # we have rather than losing it.
            # -----------------------------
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

            session.last_activity = (
                timezone.now()
            )

            session.save(
                update_fields=["last_activity"]
            )


    response = StreamingHttpResponse(
        generate(),
        content_type="text/plain",
    )

    # Belt-and-suspenders alongside the Nginx config: this
    # header explicitly tells Nginx not to buffer this response,
    # regardless of the proxy's own buffering settings.
    response["X-Accel-Buffering"] = "no"
    response["Cache-Control"] = "no-cache"

    return response

@login_required
def speak_text(request):

    if request.method != "POST":

        return JsonResponse(
            {"error": "Invalid request"},
            status=400
        )

    text = request.POST.get(
        "text",
        ""
    ).strip()

    if not text:

        return JsonResponse(
            {"error": "No text provided"},
            status=400
        )

    try:

        persona, _ = AssistantPersona.objects.get_or_create(
            user=request.user,
            defaults=_random_persona_defaults(),
        )

        audio_url = generate_speech(
            text,
            voice=persona.voice_model,
        )

    except Exception:

        logger.exception(
            "generate_speech failed"
        )

        return JsonResponse({
            "audio_url": None,
            "error": "Voice generation failed."
        })

    return JsonResponse({
        "audio_url": audio_url
    })


@login_required
def rename_conversation(request, session_id):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid request"}, status=400)

    session = ChatSession.objects.filter(id=session_id, user=request.user).first()
    if not session:
        return JsonResponse({"error": "Conversation not found"}, status=404)

    title = request.POST.get("title", "").strip()
    if not title:
        return JsonResponse({"error": "Title cannot be empty."}, status=400)

    if len(title) > 100:
        title = title[:100]

    session.title = title
    session.save(update_fields=["title"])

    return JsonResponse({
        "success": True,
        "title": title
    })

@login_required
def delete_conversation(request, session_id):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid request"}, status=400)

    # Retrieve user's Session using session ID
    session = ChatSession.objects.filter(id=session_id, user=request.user).first()
    if not session:
        return JsonResponse({"error": "Conversation not found"}, status=404)

    # Prevent deleting active sessions
    if session.active:
        return JsonResponse({"error": "Please end the active session first."}, status=400)

    # Delete session
    session.delete()

    return JsonResponse({"success": True})

@login_required
def toggle_pin_conversation(request, session_id):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid request"}, status=400)

    session = ChatSession.objects.filter(id=session_id, user=request.user).first()
    if not session:
        return JsonResponse({"error": "Conversation not found"}, status=404)

    session.pinned = (not session.pinned)
    session.save(update_fields=["pinned"])

    return JsonResponse({"success": True, "pinned": session.pinned})

@login_required
def bulk_delete_conversations(request):
    if request.method != "POST":
        return JsonResponse({"error": "Invalid reques"}, status=400)

    try:
        data = json.loads(request.body)
        ids = data.get("ids", [])

    except Exception:
        return JsonResponse({"error": "Invalid JSON"}, status=400)

    ChatSession.objects.filter(user=request.user, id__in=ids).delete()

    return JsonResponse({"success": True})