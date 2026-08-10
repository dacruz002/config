from django.urls import path
from . import views

urlpatterns = [

    # Auth
    path("auth/signup/", views.api_signup, name="api_signup"),
    path("auth/verify-email/", views.api_verify_email, name="api_verify_email"),
    path("auth/login/", views.api_login, name="api_login"),
    path("auth/logout/", views.api_logout, name="api_logout"),

    # Persona
    path("persona/", views.api_persona, name="api_persona"),

    # Chat
    path("chat/new/", views.api_new_chat, name="api_new_chat"),
    path("chat/<int:session_id>/messages/", views.api_chat_messages, name="api_chat_messages"),
    path("chat/<int:session_id>/stream/", views.api_stream_message, name="api_stream_message"),
    path("chat/end-session/", views.api_end_session, name="api_end_session"),
    path("chat/session-status/", views.api_session_status, name="api_session_status"),
    path("chat/speak/", views.api_speak, name="api_speak"),

    # Wallet
    path("wallet/", views.api_wallet, name="api_wallet"),
    path("wallet/transactions/", views.api_wallet_transactions, name="api_wallet_transactions"),
    path("wallet/create-order/", views.api_create_order, name="api_create_order"),
    path("wallet/payment-capture/<str:order_id>/", views.api_capture_payment, name="api-payment-capture"),
    path("wallet/payment-status/<str:order_id>/", views.api_payment_status, name="api_payment_status"),

    # Profile
    path("profile/", views.api_profile, name="api_profile"),
    path("profile/photo/", views.api_remove_photo, name="api_remove_photo"),

    # Dashboard
    path("dashboard/", views.api_dashboard_summary, name="api_dashboard_summary"),
]