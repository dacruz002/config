from django.db import models
from django.contrib.auth.models import User

from .validators import validate_image_size


# Create your models here.
class UserProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="profile"
    )

    display_name = models.CharField(
        max_length=100,
        blank=True
    )

    photo = models.ImageField(
        upload_to="profile_photo/",
        blank=True,
        null=True,
        validators=[validate_image_size],
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return self.display_name or self.user.username