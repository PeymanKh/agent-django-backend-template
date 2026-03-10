import logging

from django.db import IntegrityError, transaction
from django.utils import timezone
from langchain_core.messages import HumanMessage
from rest_framework.exceptions import NotFound

from agents.application.messages import last_assistant_message
from agents.domain.exceptions import (
    ActiveRunConflictError,
    ProviderConfigurationError,
    UserConcurrencyLimitError,
)
from agents.graphs.agent_run import build_agent_run_graph
from agents.memory.checkpoints import checkpoint_saver
from agents.models import AgentRun, Conversation

logger = logging.getLogger("app.agents")

ACTIVE_RUN_STATUSES = [AgentRun.Status.QUEUED, AgentRun.Status.RUNNING]
MAX_ACTIVE_RUNS_PER_USER = 5


class AgentRunService:
    def __init__(self, user):
        self.user = user

    def create_run(self, message, conversation_id=None):
        with transaction.atomic():
            if self._active_run_count() >= MAX_ACTIVE_RUNS_PER_USER:
                raise UserConcurrencyLimitError("You already have 5 active runs.")

            conversation = self._get_or_create_conversation(
                message,
                conversation_id,
                lock_existing=True,
            )

            if self._conversation_has_active_run(conversation):
                raise ActiveRunConflictError("This conversation already has an active run.")

            try:
                run = AgentRun.objects.create(
                    user=self.user,
                    conversation=conversation,
                    user_message=message,
                )
            except IntegrityError as exc:
                raise ActiveRunConflictError(
                    "This conversation already has an active run."
                ) from exc

        logger.info(
            "agent_run_queued",
            extra={
                "run_id": run.id,
                "conversation_id": conversation.id,
                "thread_id": str(conversation.thread_id),
                "user_id": self.user.id,
            },
        )
        return run

    def process_run(self, run_id):
        run = AgentRun.objects.select_related("conversation", "user").get(id=run_id)
        if run.status != AgentRun.Status.QUEUED:
            return run

        run.status = AgentRun.Status.RUNNING
        run.started_at = timezone.now()
        run.error_message = ""
        run.save(update_fields=["status", "started_at", "error_message", "updated_at"])

        logger.info(
            "agent_run_started",
            extra={
                "run_id": run.id,
                "conversation_id": run.conversation_id,
                "thread_id": str(run.conversation.thread_id),
                "user_id": run.user_id,
            },
        )

        config = {"configurable": {"thread_id": str(run.conversation.thread_id)}}
        try:
            with checkpoint_saver() as saver:
                graph = build_agent_run_graph(checkpointer=saver)
                state = graph.invoke(
                    {"messages": [HumanMessage(content=run.user_message)]},
                    config=config,
                )

            reply = last_assistant_message(state["messages"])
            run.status = AgentRun.Status.COMPLETED
            run.reply = (
                reply.content if isinstance(reply.content, str) else str(reply.content)
            )
            run.completed_at = timezone.now()
            run.error_message = ""
            run.save(
                update_fields=[
                    "status",
                    "reply",
                    "completed_at",
                    "error_message",
                    "updated_at",
                ]
            )
            run.conversation.save(update_fields=["updated_at"])
            logger.info(
                "agent_run_completed",
                extra={
                    "run_id": run.id,
                    "conversation_id": run.conversation_id,
                    "thread_id": str(run.conversation.thread_id),
                    "user_id": run.user_id,
                },
            )
        except ProviderConfigurationError:
            run.status = AgentRun.Status.FAILED
            run.error_message = "Provider configuration is invalid."
            run.completed_at = timezone.now()
            run.save(
                update_fields=["status", "error_message", "completed_at", "updated_at"]
            )
            raise
        except Exception as exc:
            run.status = AgentRun.Status.FAILED
            run.error_message = str(exc)
            run.completed_at = timezone.now()
            run.save(
                update_fields=["status", "error_message", "completed_at", "updated_at"]
            )
            logger.exception(
                "agent_run_failed",
                extra={
                    "run_id": run.id,
                    "conversation_id": run.conversation_id,
                    "thread_id": str(run.conversation.thread_id),
                    "user_id": run.user_id,
                },
            )
        return run

    def get_run(self, run_id):
        try:
            return AgentRun.objects.select_related("conversation").get(
                id=run_id,
                user=self.user,
            )
        except AgentRun.DoesNotExist as exc:
            raise NotFound("Run not found.") from exc

    def get_conversation_messages(self, conversation):
        config = {"configurable": {"thread_id": str(conversation.thread_id)}}

        with checkpoint_saver() as saver:
            graph = build_agent_run_graph(checkpointer=saver)
            snapshot = graph.get_state(config)

        return snapshot.values.get("messages", [])

    def get_conversation(self, conversation_id):
        try:
            return Conversation.objects.get(id=conversation_id, user=self.user)
        except Conversation.DoesNotExist as exc:
            raise NotFound("Conversation not found.") from exc

    def get_conversation_runs(self, conversation):
        return conversation.runs.order_by("-created_at")

    def delete_conversation(self, conversation):
        active_run_exists = conversation.runs.filter(
            status__in=ACTIVE_RUN_STATUSES
        ).exists()
        if active_run_exists:
            raise ActiveRunConflictError("Cannot delete a conversation with an active run.")

        with checkpoint_saver() as saver:
            saver.delete_thread(str(conversation.thread_id))
        logger.info(
            "conversation_deleted",
            extra={
                "conversation_id": conversation.id,
                "thread_id": str(conversation.thread_id),
                "user_id": self.user.id,
            },
        )
        conversation.delete()

    def _active_run_count(self):
        return AgentRun.objects.filter(
            user=self.user,
            status__in=ACTIVE_RUN_STATUSES,
        ).count()

    def _conversation_has_active_run(self, conversation):
        return conversation.runs.filter(status__in=ACTIVE_RUN_STATUSES).exists()

    def _get_or_create_conversation(self, message, conversation_id, *, lock_existing):
        if conversation_id is None:
            return Conversation.objects.create(
                user=self.user,
                title=message[:60],
            )

        queryset = Conversation.objects
        if lock_existing:
            queryset = queryset.select_for_update()

        try:
            return queryset.get(id=conversation_id, user=self.user)
        except Conversation.DoesNotExist as exc:
            raise NotFound("Conversation not found.") from exc
