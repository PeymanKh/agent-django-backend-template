from rest_framework import generics, permissions, status
from rest_framework.exceptions import APIException
from rest_framework.views import APIView

from agents.api.serializers import (
    AgentRunSerializer,
    ConversationDetailWithRunsSerializer,
    ConversationRunSerializer,
    ConversationSerializer,
    ConversationUpdateSerializer,
    RunCreateResponseSerializer,
    RunCreateSerializer,
    RunDetailResponseSerializer,
)
from agents.application.messages import serialize_message
from agents.application.services import AgentRunService
from agents.domain.exceptions import (
    ActiveRunConflictError,
    ProviderConfigurationError,
    UserConcurrencyLimitError,
)
from agents.models import Conversation
from agents.tasks import process_agent_run
from common.responses import success_response


class ConflictAPIException(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"
    default_detail = "A conflicting resource already exists."


class TooManyRequestsAPIException(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = "too_many_requests"
    default_detail = "Too many active runs."


class RunListCreateView(generics.GenericAPIView):
    serializer_class = RunCreateSerializer
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        service = AgentRunService(user=request.user)
        try:
            run = service.create_run(**serializer.validated_data)
        except ProviderConfigurationError as exc:
            raise APIException(str(exc)) from exc
        except ActiveRunConflictError as exc:
            raise ConflictAPIException(str(exc)) from exc
        except UserConcurrencyLimitError as exc:
            raise TooManyRequestsAPIException(str(exc)) from exc

        process_agent_run.delay(run.id)
        return success_response(
            RunCreateResponseSerializer({"run": run}).data,
            status_code=status.HTTP_202_ACCEPTED,
        )


class RunDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        service = AgentRunService(user=request.user)
        run = service.get_run(pk)

        return success_response(
            RunDetailResponseSerializer({"run": run}).data
        )


class ConversationDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk, *args, **kwargs):
        service = AgentRunService(user=request.user)
        conversation = service.get_conversation(pk)
        messages = [
            serialize_message(message)
            for message in service.get_conversation_messages(conversation)
        ]
        runs = ConversationRunSerializer(
            service.get_conversation_runs(conversation), many=True
        ).data

        return success_response(
            ConversationDetailWithRunsSerializer(
                {
                    "conversation": ConversationSerializer(conversation).data,
                    "messages": messages,
                    "runs": runs,
                }
            ).data
        )

    def patch(self, request, pk, *args, **kwargs):
        service = AgentRunService(user=request.user)
        conversation = service.get_conversation(pk)
        serializer = ConversationUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        conversation.title = serializer.validated_data["title"]
        conversation.save(update_fields=["title", "updated_at"])

        return success_response(
            ConversationSerializer(conversation).data,
            status_code=status.HTTP_200_OK,
        )

    def delete(self, request, pk, *args, **kwargs):
        service = AgentRunService(user=request.user)
        conversation = service.get_conversation(pk)
        try:
            service.delete_conversation(conversation)
        except ActiveRunConflictError as exc:
            raise ConflictAPIException(str(exc)) from exc
        return success_response(
            None,
            meta={"deleted": True},
            status_code=status.HTTP_200_OK,
        )


class ConversationListView(generics.ListAPIView):
    serializer_class = ConversationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Conversation.objects.filter(user=self.request.user).order_by("-updated_at")
