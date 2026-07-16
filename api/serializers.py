from rest_framework import serializers

from assistant.models import ChatMessage, AssistantPersona
from profiles.models import UserProfile
from wallet.models import Wallet, WalletTransaction


class PersonaSerializer(serializers.ModelSerializer):

    class Meta:
        model = AssistantPersona
        fields = ["name", "voice_model"]


class ChatMessageSerializer(serializers.ModelSerializer):

    class Meta:
        model = ChatMessage
        fields = ["id", "role", "message", "created_at"]


class ProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = UserProfile
        fields = ["display_name", "photo"]


class WalletSerializer(serializers.ModelSerializer):

    class Meta:
        model = Wallet
        fields = ["balance"]


class WalletTransactionSerializer(serializers.ModelSerializer):

    class Meta:
        model = WalletTransaction
        fields = ["id", "amount", "status", "created_at"]