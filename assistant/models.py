from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


class PricingConfig(models.Model):
    cost_per_minute = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=10.00
    )

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"£{self.cost_per_minute}/minute"


class AssistantPersona(models.Model):
    """
    The counsellor identity (name + voice) assigned to a
    user when their account is created. Stays with them for
    as long as the account exists.
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="assistant_persona"
    )

    name = models.CharField(max_length=50)

    voice_model = models.CharField(max_length=100)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Counsellor {self.name} ({self.user.username})"


class ChatSession(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=255, blank=True, default="")
    started_at = models.DateTimeField(auto_now_add=True)
    billing_started_at = models.DateTimeField(null=True, blank=True)
    pinned = models.BooleanField(default=False)
    ended_at = models.DateTimeField(null=True, blank=True)

    duration_seconds = models.IntegerField(default=0)
    minutes_billed = models.IntegerField(default=0)
    charged_seconds = models.IntegerField(default=0)
    allowed_seconds = models.IntegerField(default=0)

    last_activity = models.DateTimeField(auto_now=True)
    last_opened_at = models.DateTimeField(null=True, blank=True)

    amount_charged = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    active = models.BooleanField(default=True)

    @property
    def last_activity_display(self):

        if not self.last_activity:
            return "Never"

        delta = timezone.now() - self.last_activity

        seconds = int(delta.total_seconds())

        if seconds < 60:
            return "Just now"

        if seconds < 3600:
            minutes = seconds // 60
            return f"{minutes} min ago"

        if seconds < 86400:
            hours = seconds // 3600
            return f"{hours} hr ago"

        days = seconds // 86400
        return f"{days} day{'s' if days != 1 else ''} ago"

    @property
    def amount_display(self):

        return f"£{self.amount_charged:.2f}"

    @property
    def status_display(self):

        return "🟢 Active" if self.active else "⚪ Closed"

    @property
    def duration_display(self):
        seconds = self.duration_seconds or 0

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60

        if hours:
            return f"{hours}h {minutes}m"

        return f"{minutes}m"

    def __str__(self):
        return (
            f"ChatSession for "
            f"{self.user.username}"
        )


class BillingLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE)
    minutes_used = models.DecimalField(max_digits=10, decimal_places=2)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)


class ChatMessage(models.Model):
    ROLE_CHOICES = [
        ('user', 'User'),
        ('assistant', 'Assistant'),
    ]

    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name="messages"
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES
    )
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return (
            f"{self.role}: {self.message[:30]}"
        )