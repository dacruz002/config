from django.urls import path
from django.contrib.auth import views as auth_views

from . import views
from .forms import (
    EmailAuthenticationForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)

urlpatterns = [

    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name="accounts/login.html",
            authentication_form=EmailAuthenticationForm,
        ),
        name="login",
    ),

    path(
        'logout/',
        auth_views.LogoutView.as_view(),
        name="logout",
    ),

    path(
        'signup/',
        views.signup_view,
        name="signup",
    ),

    path(
        'verify-email-sent/',
        views.verify_email_sent_view,
        name="verify_email_sent",
    ),

    path(
        'verify/<uidb64>/<token>/',
        views.verify_email_view,
        name="verify_email",
    ),

    path(
        'resend-verification/',
        views.resend_verification_view,
        name="resend_verification",
    ),

    path(
        'password-reset/',
        auth_views.PasswordResetView.as_view(
            template_name="accounts/password_reset.html",
            email_template_name="accounts/password_reset_email.html",
            subject_template_name="accounts/password_reset_subject.txt",
            form_class=StyledPasswordResetForm,
            success_url="/accounts/password-reset/done/",
        ),
        name="password_reset",
    ),

    path(
        'password-reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name="accounts/password_reset_done.html",
        ),
        name="password_reset_done",
    ),

    path(
        'reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/password_reset_confirm.html",
            form_class=StyledSetPasswordForm,
            success_url="/accounts/reset/done/",
        ),
        name="password_reset_confirm",
    ),

    path(
        'reset/done/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name="accounts/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),

]