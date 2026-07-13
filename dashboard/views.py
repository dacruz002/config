from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from decimal import Decimal
from django.db.models import Sum, Avg, Count
from datetime import timedelta
from itertools import chain
from django.utils.timezone import now
from django.core.paginator import Paginator

from assistant.models import (ChatSession, BillingLog, AssistantPersona)
from assistant.services import _random_persona_defaults
from wallet.models import WalletTransaction


@login_required
def dashboard(request):
    wallet = request.user.wallet
    total_spent = (
            BillingLog.objects.filter(
                user=request.user
            )
            .aggregate(
                total=Sum("amount")
            )["total"]
            or Decimal("0.00")
    )

    active_session = ChatSession.objects.filter(
        user=request.user,
        active=True
    ).first()

    remaining_seconds = None

    if active_session:
        elapsed = int(
            (timezone.now() - active_session.started_at).total_seconds()
        )

        remaining_seconds = max(
            0, active_session.allowed_seconds - elapsed
        )

    billing_logs_qs = BillingLog.objects.filter(
        user=request.user
    ).order_by("-created_at")

    billing_page_number = request.GET.get(
        "billing_page", 1)

    billing_paginator = Paginator(
        billing_logs_qs,
        5
    )

    billing_logs = billing_paginator.get_page(
        billing_page_number
    )

    # ----------------------------------
    # Assistant persona (counsellor
    # identity assigned at signup)
    # ----------------------------------

    persona, _ = AssistantPersona.objects.get_or_create(
        user=request.user,
        defaults=_random_persona_defaults(),
    )

    # ----------------------------------
    # Analytics
    # ----------------------------------

    all_sessions = ChatSession.objects.filter(
        user=request.user
    )

    total_conversations = all_sessions.count()

    pinned_conversations = all_sessions.filter(
        pinned=True
    ).count()

    total_seconds_used = sum(
        s.duration_seconds or 0
        for s in all_sessions
    )

    total_hours_used = round(
        total_seconds_used / 3600,
        1
    )

    avg_duration = all_sessions.aggregate(
        avg=Avg("duration_seconds")
    )["avg"] or 0

    avg_duration_minutes = round(
        avg_duration / 60,
        1
    )

    most_active_conversation = all_sessions.order_by(
        "-duration_seconds"
    ).first()

    # ---------------------------
    # Monthly Analytics
    # ------------------------
    current_month = now().month
    current_year = now().year

    monthly_logs = BillingLog.objects.filter(
        user=request.user,
        created_at__year=current_year,
        created_at__month=current_month
    )
    sessions_this_month = monthly_logs.count()

    spent_this_month = (
            monthly_logs.aggregate(
                total=Sum("amount")
            )["total"]
            or Decimal("0.00")
    )

    avg_spend_per_session = Decimal("0.00")
    if sessions_this_month > 0:
        avg_spend_per_session = (
                spent_this_month
                / sessions_this_month
        ).quantize(
            Decimal("0.01")
        )

    # ----------------------------------
    # Conversation sorting + pagination
    # ----------------------------------

    sort = request.GET.get(
        "sort",
        "last_active"
    )

    sessions_query = ChatSession.objects.filter(
        user=request.user
    )

    if sort == "newest":

        sessions_query = sessions_query.order_by(
            "-pinned",
            "-started_at"
        )


    elif sort == "oldest":

        sessions_query = sessions_query.order_by(
            "-pinned",
            "started_at"
        )


    elif sort == "title":

        sessions_query = sessions_query.order_by(
            "-pinned",
            "title"
        )


    elif sort == "duration":

        sessions_query = sessions_query.order_by(
            "-pinned",
            "-duration_seconds"
        )


    elif sort == "cost":

        sessions_query = sessions_query.order_by(
            "-pinned",
            "-amount_charged"
        )


    else:

        sessions_query = sessions_query.order_by(
            "-pinned",
            "-last_activity"
        )

    # Pagination (10 conversations per page)

    paginator = Paginator(
        sessions_query,
        5
    )

    page_number = request.GET.get(
        "page"
    )

    sessions = paginator.get_page(
        page_number
    )

    # ------------------------------
    # Sessions per day (last 7 days)
    # ------------------------------
    chart_labels = []
    chart_values = []

    today = timezone.now().date()

    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        count = ChatSession.objects.filter(user=request.user, started_at__date=day).count()
        chart_labels.append(day.strftime("%a"))
        chart_values.append(count)

    context = {
        "wallet": wallet,
        "total_spent": f"{total_spent:.2f}",
        "active_session": active_session,
        "remaining_seconds": remaining_seconds,
        "billing_logs": billing_logs,
        "billing_paginator": billing_paginator,
        "sessions": sessions,
        "current_sort": sort,
        "total_session": paginator.count,
        "total_conversations": total_conversations,
        "pinned_conversations": pinned_conversations,
        "total_hours_used": total_hours_used,
        "avg_duration_minutes": avg_duration_minutes,
        "most_active_conversation": most_active_conversation,
        "sessions_this_month": sessions_this_month,
        "spent_this_month": f"{spent_this_month:.2f}",
        "avg_spend_per_session": avg_spend_per_session,
        "chart_labels": chart_labels,
        "chart_values": chart_values,
        "current_path": request.path,
        "persona": persona,
    }

    return render(
        request,
        "dashboard/dashboard.html",
        context
    )


@login_required
def account_statement(request):
    deposits = [
        {
            "date": tx.created_at,
            "type": "Top up",
            "description": "Stripe Deposit",
            "amount": tx.amount,
            "sign": "+"
        }
        for tx in WalletTransaction.objects.filter(
            user=request.user,
            status="completed"
        )
    ]

    charges = [
        {
            "date": bill.created_at,
            "type": "Session",
            "description": (
                f"{bill.minutes_used} min"
            ),
            "amount": bill.amount,
            "sign": "-"
        }
        for bill in BillingLog.objects.filter(
            user=request.user
        )
    ]

    transactions = sorted(
        chain(deposits, charges),
        key=lambda x: x["date"],
        reverse=True
    )

    return render(
        request,
        "dashboard/account_statement.html",
        {
            "transactions": transactions
        }
    )