import random

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User

from .models import AssistantPersona
from .personas import ASSISTANT_PERSONAS


@receiver(post_save, sender=User)
def assign_assistant_persona(sender, instance, created, **kwargs):

    if not created:
        return

    if hasattr(instance, "assistant_persona"):
        return

    choice = random.choice(ASSISTANT_PERSONAS)

    AssistantPersona.objects.create(
        user=instance,
        name=choice["name"],
        voice_model=choice["voice_model"],
    )