import json
from decimal import Decimal

from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from django.shortcuts import redirect, render
from django.http import HttpResponse, HttpResponseRedirect
from django.contrib.auth.decorators import login_required

from .models import WalletTransaction
from . import paypal


@login_required
def create_order(request):

    if request.method != "POST":
        return HttpResponse(
            "Invalid request",
            status=400
        )

    amount = request.POST.get("amount")

    try:
        amount = Decimal(amount)

        if amount <= 0:
            raise ValueError()

    except Exception:
        return HttpResponse(
            "Invalid amount",
            status=400
        )

    return_url = (
        request.build_absolute_uri("/")
        .rstrip("/")
        + "/wallet/payment-success/"
    )

    cancel_url = (
        request.build_absolute_uri("/")
        .rstrip("/")
        + "/wallet/payment-cancel/"
    )

    try:
        order = paypal.create_order(
            amount,
            return_url,
            cancel_url,
        )

    except Exception:

        return HttpResponse(
            "Unable to reach PayPal right now. "
            "Please try again shortly.",
            status=502
        )

    approval_url = paypal.get_approval_url(order)

    if not approval_url:

        return HttpResponse(
            "PayPal did not return a checkout link.",
            status=502
        )

    WalletTransaction.objects.create(
        user=request.user,
        amount=amount,
        paypal_order_id=order["id"],
        status="pending"
    )

    return redirect(approval_url)


@login_required
def payment_success(request):

    # PayPal returns to this URL with ?token=<ORDER_ID>&PayerID=...
    order_id = request.GET.get("token")

    transaction = WalletTransaction.objects.filter(
        paypal_order_id=order_id,
        user=request.user
    ).first()

    if not transaction:
        return HttpResponse(
            "Transaction not found."
        )

    if transaction.status == "completed":
        return redirect("/dashboard/")

    # Capture immediately for a responsive UX. The webhook
    # (paypal_webhook, below) is the authoritative fallback in
    # case this request never completes -- browser closed,
    # network drop, etc.
    try:
        result = paypal.capture_order(order_id)

    except Exception:

        return render(
            request,
            "wallet/payment_pending.html"
        )

    if (
        result.get("status") == "COMPLETED"
        and transaction.status != "completed"
    ):

        wallet = request.user.wallet
        wallet.credit(transaction.amount)

        transaction.status = "completed"
        transaction.save()

        return redirect("/dashboard/")

    return render(
        request,
        "wallet/payment_pending.html"
    )


@login_required
def payment_cancel(request):

    return HttpResponse(
        "Payment cancelled."
    )


@csrf_exempt
def paypal_webhook(request):

    if request.method != "POST":
        return HttpResponse(status=405)

    try:
        body = json.loads(request.body)

    except ValueError:
        return HttpResponse(status=400)

    try:
        verified = paypal.verify_webhook_signature(
            request.headers,
            body,
            settings.PAYPAL_WEBHOOK_ID,
        )

    except Exception:
        return HttpResponse(status=400)

    if not verified:
        return HttpResponse(status=400)

    event_type = body.get("event_type")

    if event_type == "PAYMENT.CAPTURE.COMPLETED":

        resource = body.get("resource", {})

        # The order ID isn't directly on the capture resource --
        # it's nested under supplementary_data.related_ids.
        order_id = (
            resource
            .get("supplementary_data", {})
            .get("related_ids", {})
            .get("order_id")
        )

        transaction = WalletTransaction.objects.filter(
            paypal_order_id=order_id
        ).first()

        if transaction and transaction.status != "completed":

            wallet = transaction.user.wallet
            wallet.credit(transaction.amount)

            transaction.status = "completed"
            transaction.save()

    return HttpResponse(status=200)

from django.http import HttpResponse


def mobile_payment_success(request):
    """
    PayPal return endpoint for the ElsaDeb mobile app.

    PayPal sends the PayPal order ID as ?token=<ORDER_ID>.
    """

    order_id = request.GET.get("token")

    if not order_id:
        return HttpResponse(
            "Missing PayPal order ID.",
            status=400,
        )

    transaction = (
        WalletTransaction.objects
        .select_related("user", "user__wallet")
        .filter(
            paypal_order_id=order_id,
        )
        .first()
    )

    if not transaction:
        return HttpResponse(
            "Wallet transaction not found.",
            status=404,
        )

    # If the webhook has already completed the payment,
    # do not capture or credit the wallet again.
    if transaction.status == "completed":

        response = HttpResponse(status=302)

        response["Location"] = (
            f"elsadeb://payment-complete"
            f"?order_id={order_id}"
            f"&status=completed"
        )

        return response

    try:
        result = paypal.capture_order(order_id)

    except Exception:

        response = HttpResponse(status=302)

        response["Location"] = (
            f"elsadeb://payment-complete"
            f"?order_id={order_id}"
            f"&status=pending"
        )

        return response

    if result.get("status") == "COMPLETED":

        if transaction.status != "completed":

            wallet = transaction.user.wallet

            wallet.credit(transaction.amount)

            transaction.status = "completed"

            transaction.save(
                update_fields=["status"]
            )

        response = HttpResponse(status=302)

        response["Location"] = (
            f"elsadeb://payment-complete"
            f"?order_id={order_id}"
            f"&status=completed"
        )

        return response

    response = HttpResponse(status=302)

    response["Location"] = (
        f"elsadeb://payment-complete"
        f"?order_id={order_id}"
        f"&status=pending"
    )

    return response


def mobile_payment_cancel(request):
    """
    PayPal cancellation endpoint for the ElsaDeb mobile app.
    """

    response = HttpResponse(status=302)

    response["Location"] = (
        "elsadeb://payment-complete"
        "?status=cancelled"
    )

    return response