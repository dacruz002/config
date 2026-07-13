import re

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordResetForm,
    SetPasswordForm,
)
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError


INPUT_CLASSES = (
    "w-full rounded-2xl border border-zinc-700 bg-zinc-900 "
    "px-4 py-3.5 text-zinc-100 outline-none transition "
    "focus:border-blue-500 focus:ring-2 focus:ring-blue-500/50"
)


def generate_unique_username(email):
    """
    Users never see or choose a username -- they sign up
    with just email + password. This derives a technically
    required (Django's User model still needs one) but
    invisible username from the email's local part.
    """

    base = re.sub(
        r"[^a-zA-Z0-9_]",
        "",
        email.split("@")[0]
    ).lower() or "user"

    username = base
    counter = 1

    while User.objects.filter(username=username).exists():
        counter += 1
        username = f"{base}{counter}"

    return username


class EmailAuthenticationForm(AuthenticationForm):
    """
    Same mechanics as Django's AuthenticationForm (the field
    is still internally called "username"), but labeled and
    validated as an email address, and paired with
    accounts.backends.EmailBackend to actually authenticate
    by email.
    """

    username = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={
                "autofocus": True,
                "class": INPUT_CLASSES,
                "placeholder": "you@example.com",
            }
        ),
    )

    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": INPUT_CLASSES,
                "placeholder": "••••••••",
            }
        ),
    )

    def confirm_login_allowed(self, user):

        if not user.is_active:

            raise ValidationError(
                "Please verify your email before signing in. "
                "Check your inbox for the verification link, or "
                "request a new one below.",
                code="inactive",
            )


class SignUpForm(forms.Form):

    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={
                "class": INPUT_CLASSES,
                "placeholder": "you@example.com",
                "autofocus": True,
            }
        ),
    )

    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": INPUT_CLASSES,
                "placeholder": "••••••••",
            }
        ),
    )

    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": INPUT_CLASSES,
                "placeholder": "••••••••",
            }
        ),
    )

    def clean_email(self):

        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():

            raise ValidationError(
                "An account with this email already exists."
            )

        return email

    def clean(self):

        cleaned = super().clean()

        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")

        if password1 and password2 and password1 != password2:

            raise ValidationError(
                "Those passwords don't match."
            )

        if password1:

            try:
                validate_password(password1)

            except ValidationError as exc:

                self.add_error("password1", exc)

        return cleaned

    def save(self):

        email = self.cleaned_data["email"]
        password = self.cleaned_data["password1"]

        username = generate_unique_username(email)

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
        )

        return user


class StyledPasswordResetForm(PasswordResetForm):

    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(
            attrs={
                "class": INPUT_CLASSES,
                "placeholder": "you@example.com",
                "autofocus": True,
            }
        ),
    )


class StyledSetPasswordForm(SetPasswordForm):

    new_password1 = forms.CharField(
        label="New password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": INPUT_CLASSES,
                "placeholder": "••••••••",
                "autofocus": True,
            }
        ),
    )

    new_password2 = forms.CharField(
        label="Confirm new password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": INPUT_CLASSES,
                "placeholder": "••••••••",
            }
        ),
    )