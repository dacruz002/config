from decimal import Decimal
from wallet.models import Wallet
from .llm import ask_ai
from .models import ChatMessage


MESSAGE_COST = Decimal("1.00")  # ₦1 per message (change later)


def process_message(user, message: str):

    wallet = user.wallet

    # 1. Check funds
    if not wallet.has_funds(MESSAGE_COST):
        return {
            "error": "Insufficient wallet balance"
        }

    # 2. Save user message
    ChatMessage.objects.create(
        user=user,
        role="user",
        message=message
    )

    # 3. Get AI response
    reply = ask_ai(message)

    # 4. Deduct wallet
    wallet.debit(MESSAGE_COST)

    # 5. Save AI response
    ChatMessage.objects.create(
        user=user,
        role="assistant",
        message=reply
    )

    return {
        "reply": reply,
        "balance": wallet.balance
    }