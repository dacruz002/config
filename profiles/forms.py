# profiles/forms.py

from django import forms
from django.contrib.auth.models import User

from .models import UserProfile


INPUT_CLASSES = (
    "w-full rounded-2xl "
    "border border-zinc-600 "
    "bg-zinc-950 px-4 py-3 "
    "text-zinc-100 "
    "outline-none focus:border-blue-500"
)


class UserForm(forms.ModelForm):

    class Meta:
        model = User

        fields = [
            "first_name",
            "last_name",
        ]

        widgets = {
            "first_name": forms.TextInput(
                attrs={
                    "class": INPUT_CLASSES,
                    "placeholder": "First name",
                }
            ),
            "last_name": forms.TextInput(
                attrs={
                    "class": INPUT_CLASSES,
                    "placeholder": "Last name",
                }
            ),
        }


class ProfileForm(forms.ModelForm):

    class Meta:
        model = UserProfile

        fields = [
            "display_name",
            "photo",
        ]

        widgets = {
            "display_name": forms.TextInput(
                attrs={
                    "class": INPUT_CLASSES,
                    "placeholder": "Display name",
                }
            )
        }