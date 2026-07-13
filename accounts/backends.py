from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend

User = get_user_model()


class EmailBackend(ModelBackend):
    """
    Authenticates using email + password instead of
    username + password. The login form's field is still
    internally called "username" (that's just how Django's
    AuthenticationForm/LoginView are wired) -- but here we
    treat whatever value it holds as an email address.
    """

    def authenticate(self, request, username=None, password=None, **kwargs):

        if username is None or password is None:
            return None

        try:
            user = User.objects.get(email__iexact=username)

        except User.DoesNotExist:
            return None

        except User.MultipleObjectsReturned:
            # Shouldn't happen (SignUpForm enforces unique
            # emails), but fail closed rather than guessing.
            return None

        if (
            user.check_password(password)
            and self.user_can_authenticate(user)
        ):
            return user

        return None