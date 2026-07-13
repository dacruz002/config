import logging
import random

from django.utils import timezone
from decimal import Decimal
from .llm import ask_ai, HISTORY_LIMIT
from .models import BillingLog, ChatSession, PricingConfig, ChatMessage, AssistantPersona
from .personas import ASSISTANT_PERSONAS

logger = logging.getLogger(__name__)


def _random_persona_defaults():
    """
    Fallback used only if a user somehow has no persona yet
    (e.g. the signal didn't fire for an account created before
    this feature existed). New users get theirs via the
    post_save signal in signals.py instead.
    """

    choice = random.choice(ASSISTANT_PERSONAS)

    return {
        "name": choice["name"],
        "voice_model": choice["voice_model"],
    }


def close_session(session):
    """
    Close a session and bill it.
    Safe to call from anywhere.
    """

    if not session.active:
        return

    pricing = PricingConfig.objects.first()

    if not pricing:
        return

    now = timezone.now()

    # ----------------------------------
    # Session never actually started
    # billing yet.
    # ----------------------------------

    if session.billing_started_at:

        actual_duration = int(
            (
                    now
                    - session.billing_started_at
            ).total_seconds()
        )

        duration_seconds = min(
            actual_duration,
            session.allowed_seconds
        )

    else:

        duration_seconds = 0

    # ----------------------------------
    # Calculate charge
    # ----------------------------------

    amount = (
                     Decimal(duration_seconds)
                     / Decimal("60")
             ) * pricing.cost_per_minute

    amount = amount.quantize(
        Decimal("0.01")
    )

    # ----------------------------------
    # Charge wallet
    # ----------------------------------

    wallet = session.user.wallet

    if amount > 0:

        if wallet.balance >= amount:

            wallet.debit(amount)

        else:

            amount = wallet.balance

            if amount > 0:
                wallet.debit(amount)

    # ----------------------------------
    # Close session
    # ----------------------------------

    session.active = False
    session.ended_at = now
    session.duration_seconds = duration_seconds
    session.amount_charged = amount

    session.save()

    # ----------------------------------
    # Billing log
    # ----------------------------------

    BillingLog.objects.create(
        user=session.user,
        session=session,
        minutes_used=(
                Decimal(duration_seconds)
                / Decimal("60")
        ),
        amount=amount
    )


def close_or_discard_session(session):
    """
    If the session never received a single message,
    it was never a real conversation -- discard it
    outright instead of closing/billing it.

    Otherwise, close and bill as normal.

    Returns True if the session was deleted,
    False if it was closed normally.
    """

    if not session.messages.exists():
        session.delete()

        return True

    close_session(session)

    return False


def process_message(user, message: str, session_id=None
                    ):
    pricing = PricingConfig.objects.first()

    if not pricing:
        return {
            "error": (
                "Pricing configuration not found."
            )
        }

    wallet = user.wallet

    # ----------------------------------
    # Get selected conversation
    # ----------------------------------

    session = None

    if session_id:
        session = ChatSession.objects.filter(
            id=session_id,
            user=user
        ).first()

    if not session:
        return {
            "error":
                "Conversation not found."
        }

    # ----------------------------------
    # Check wallet balance
    # ----------------------------------

    if wallet.balance < pricing.cost_per_minute:
        return {
            "error": (
                f"Insufficient balance. "
                f"You need at least "
                f"£{pricing.cost_per_minute}"
            )
        }

    # ----------------------------------
    # Initialize allowed time
    # ----------------------------------

    if session.allowed_seconds == 0:
        session.allowed_seconds = int(
            (
                    wallet.balance
                    / pricing.cost_per_minute
            ) * 60
        )

        session.save()

    # ----------------------------------
    # Session already billing
    # ----------------------------------

    if session.billing_started_at:

        elapsed = int(
            (
                    timezone.now()
                    - session.billing_started_at
            ).total_seconds()
        )

        if elapsed >= session.allowed_seconds:
            close_session(session)

            return {
                "error":
                    "Your session has expired."
            }

    # ----------------------------------
    # Generate AI response FIRST.
    #
    # Nothing is saved and nothing is
    # billed until we know the AI
    # actually responded. This prevents
    # orphaned "unanswered" messages and
    # protects the user from being
    # charged for a failed request.
    # ----------------------------------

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
        user=user,
        defaults=_random_persona_defaults(),
    )

    try:

        reply = ask_ai(
            message,
            history=history,
            persona_name=persona.name,
        )

    except Exception:

        logger.exception(
            "ask_ai failed for session %s",
            session.id
        )

        return {
            "error": (
                "The assistant is temporarily "
                "unavailable. Please try again."
            )
        }

    if not reply or not reply.strip():
        return {
            "error": (
                "The assistant did not return "
                "a response. Please try again."
            )
        }

    # ----------------------------------
    # Set title from first messasge
    # ----------------------------------
    if (not session.title or session.title == "New Chat"):

        title = message.strip()

        if len(title) > 50:
            title = title[:47] + "..."

        session.title = message[:50]
        session.save()

    # ----------------------------------
    # Save user message
    # ----------------------------------

    ChatMessage.objects.create(
        session=session,
        role="user",
        message=message
    )

    # ----------------------------------
    # Start billing after first response
    # ----------------------------------

    if session.billing_started_at is None:
        session.billing_started_at = (
            timezone.now()
        )

    # ----------------------------------
    # Save AI message
    # ----------------------------------

    ChatMessage.objects.create(
        session=session,
        role="assistant",
        message=reply
    )

    session.last_activity = timezone.now()
    session.save()

    # ----------------------------------
    # Remaining time
    # ----------------------------------

    elapsed_seconds = 0

    if session.billing_started_at:
        elapsed_seconds = int(
            (
                    timezone.now()
                    - session.billing_started_at
            ).total_seconds()
        )

    remaining_seconds = max(
        0,
        session.allowed_seconds
        - elapsed_seconds
    )

    return {
        "reply": reply,
        "balance": str(wallet.balance),
        "remaining_seconds": remaining_seconds
    }