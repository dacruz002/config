from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.conf import settings
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .forms import SignUpForm


def send_verification_email(request, user):

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)

    verify_url = request.build_absolute_uri(
        reverse(
            "verify_email",
            kwargs={"uidb64": uid, "token": token},
        )
    )

    message = render_to_string(
        "accounts/verification_email.html",
        {
            "user": user,
            "verify_url": verify_url,
        },
    )

    send_mail(
        subject="Verify your AI Assistant account",
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def signup_view(request):

    if request.user.is_authenticated:
        return redirect("/assistant/chat/")

    if request.method == "POST":

        form = SignUpForm(request.POST)

        if form.is_valid():

            user = form.save()

            # Account stays inactive (and therefore can't log in --
            # see EmailBackend/user_can_authenticate) until the
            # verification link is clicked.
            user.is_active = False
            user.save(update_fields=["is_active"])

            send_verification_email(request, user)

            return redirect("verify_email_sent")

    else:

        form = SignUpForm()

    return render(
        request,
        "accounts/signup.html",
        {"form": form},
    )


def verify_email_sent_view(request):

    return render(
        request,
        "accounts/verify_email_sent.html",
    )


def verify_email_view(request, uidb64, token):

    user = None

    try:
        uid = urlsafe_base64_decode(uidb64).decode()
        user = User.objects.get(pk=uid)

    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):

        user.is_active = True
        user.save(update_fields=["is_active"])

        login(
            request,
            user,
            backend="accounts.backends.EmailBackend",
        )

        messages.success(
            request,
            "Your email has been verified. Welcome aboard!",
        )

        return redirect("/assistant/chat/")

    return render(
        request,
        "accounts/verify_email_invalid.html",
        status=400,
    )


def resend_verification_view(request):

    sent = False

    if request.method == "POST":

        email = request.POST.get("email", "").strip().lower()

        user = User.objects.filter(
            email__iexact=email,
            is_active=False,
        ).first()

        if user:
            send_verification_email(request, user)

        # Always show the same confirmation regardless of whether
        # the email matched a real account -- avoids leaking which
        # addresses are registered.
        sent = True

    return render(
        request,
        "accounts/resend_verification.html",
        {"sent": sent},
    )