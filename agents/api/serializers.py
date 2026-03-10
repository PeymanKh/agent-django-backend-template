from rest_framework import serializers

from agents.models import AgentRun, Conversation


class RunCreateSerializer(serializers.Serializer):
    conversation_id = serializers.IntegerField(required=False)
    message = serializers.CharField()


class ConversationUpdateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255, allow_blank=True)


class MessageSerializer(serializers.Serializer):
    id = serializers.CharField(allow_null=True, required=False)
    role = serializers.CharField()
    content = serializers.CharField()


class ConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Conversation
        fields = ("id", "thread_id", "title", "created_at", "updated_at")


class AgentRunSerializer(serializers.ModelSerializer):
    conversation = ConversationSerializer()
    reply = serializers.SerializerMethodField()

    class Meta:
        model = AgentRun
        fields = (
            "id",
            "status",
            "conversation",
            "user_message",
            "reply",
            "error_message",
            "started_at",
            "completed_at",
            "created_at",
            "updated_at",
        )

    def get_reply(self, obj):
        if not obj.reply:
            return None
        return {
            "id": None,
            "role": "assistant",
            "content": obj.reply,
        }


class RunCreateResponseSerializer(serializers.Serializer):
    run = AgentRunSerializer()


class RunDetailResponseSerializer(serializers.Serializer):
    run = AgentRunSerializer()


class ConversationRunSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentRun
        fields = ("id", "status", "created_at", "updated_at")


class ConversationDetailWithRunsSerializer(serializers.Serializer):
    conversation = ConversationSerializer()
    messages = MessageSerializer(many=True)
    runs = ConversationRunSerializer(many=True)
