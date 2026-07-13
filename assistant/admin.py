from django.contrib import admin
from .models import PricingConfig, ChatSession, BillingLog, ChatMessage

admin.site.register(PricingConfig)
admin.site.register(ChatSession)
admin.site.register(BillingLog)
admin.site.register(ChatMessage)