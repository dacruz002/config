import requests

from django.conf import settings


def _get_api_base():

    if settings.PAYPAL_MODE == "live":
        return "https://api-m.paypal.com"

    return "https://api-m.sandbox.paypal.com"


def get_access_token():

    response = requests.post(
        f"{_get_api_base()}/v1/oauth2/token",
        auth=(
            settings.PAYPAL_CLIENT_ID,
            settings.PAYPAL_CLIENT_SECRET,
        ),
        data={"grant_type": "client_credentials"},
        timeout=15,
    )

    response.raise_for_status()

    return response.json()["access_token"]


def create_order(amount, return_url, cancel_url):

    token = get_access_token()

    response = requests.post(
        f"{_get_api_base()}/v2/checkout/orders",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json={
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "amount": {
                        "currency_code": "GBP",
                        "value": f"{amount:.2f}",
                    },
                    "description": "Wallet Top-Up",
                }
            ],
            "application_context": {
                "return_url": return_url,
                "cancel_url": cancel_url,
                "user_action": "PAY_NOW",
                "brand_name": "ELSADEB SERVICES LTD",
            },
        },
        timeout=15,
    )

    response.raise_for_status()

    return response.json()


def get_approval_url(order):

    for link in order.get("links", []):

        if link.get("rel") == "approve":
            return link.get("href")

    return None


def capture_order(order_id):

    token = get_access_token()

    response = requests.post(
        f"{_get_api_base()}/v2/checkout/orders/{order_id}/capture",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        timeout=15,
    )

    response.raise_for_status()

    return response.json()


def verify_webhook_signature(headers, body, webhook_id):
    """
    Confirms a webhook actually came from PayPal, not an
    attacker POSTing a fake "payment completed" event. This is
    the equivalent of Stripe's construct_event() signature check.
    """

    token = get_access_token()

    payload = {
        "auth_algo": headers.get("Paypal-Auth-Algo"),
        "cert_url": headers.get("Paypal-Cert-Url"),
        "transmission_id": headers.get("Paypal-Transmission-Id"),
        "transmission_sig": headers.get("Paypal-Transmission-Sig"),
        "transmission_time": headers.get("Paypal-Transmission-Time"),
        "webhook_id": webhook_id,
        "webhook_event": body,
    }

    response = requests.post(
        f"{_get_api_base()}/v1/notifications/verify-webhook-signature",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json=payload,
        timeout=15,
    )

    response.raise_for_status()

    return response.json().get("verification_status") == "SUCCESS"