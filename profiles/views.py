from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect

from .forms import ProfileForm, UserForm
from .models import UserProfile


# Create your views here.

@login_required
def profile_settings(request):
    profile, _ = UserProfile.objects.get_or_create(user=request.user)

    if request.method == "POST":

        # Remove photo
        if "remove_photo" in request.POST:

            if profile.photo:
                profile.photo.delete(save=False)

            profile.photo = None
            profile.save()

            messages.success(
                request,
                "Profile photo removed successfully."
            )

            return redirect("profile_settings")

        # Normal update
        user_form = UserForm(
            request.POST,
            instance=request.user,
        )

        form = ProfileForm(
            request.POST,
            request.FILES,
            instance=profile,
        )

        if user_form.is_valid() and form.is_valid():
            user_form.save()
            form.save()

            messages.success(
                request,
                "Profile updated successfully."
            )

            return redirect("profile_settings")

    else:

        user_form = UserForm(
            instance=request.user
        )

        form = ProfileForm(
            instance=profile
        )

    return render(
        request,
        "profiles/profile.html",
        {
            "form": form,
            "user_form": user_form,
            "profile": profile,
            "current_path": request.path,
        },
    )