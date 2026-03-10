from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from langchain_core.messages import AIMessage
from rest_framework.test import APITestCase

from agents.models import AgentRun, Conversation


class AgentRunViewTests(APITestCase):
    def setUp(self):
        self.settings_override = override_settings(
            CELERY_TASK_ALWAYS_EAGER=True,
        )
        self.settings_override.enable()

        self.user = get_user_model().objects.create_user(
            email="agent@example.com",
            password="StrongPass123",
        )
        response = self.client.post(
            "/api/auth/sign-in/",
            {"email": "agent@example.com", "password": "StrongPass123"},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {response.json()['data']['access']}"
        )

    def tearDown(self):
        self.settings_override.disable()

    @patch(
        "agents.graphs.agent_run.generate_agent_reply",
        side_effect=lambda _history: AIMessage(content="Hello from the bot."),
    )
    def test_run_creates_conversation_and_completes(self, _mock_chat):
        response = self.client.post(
            "/api/agent/runs/",
            {"message": "Hello agent"},
            format="json",
        )

        self.assertEqual(response.status_code, 202)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(AgentRun.objects.count(), 1)
        run = AgentRun.objects.get()
        self.assertEqual(run.status, AgentRun.Status.COMPLETED)
        self.assertEqual(run.reply, "Hello from the bot.")
        self.assertEqual(response.json()["data"]["run"]["status"], AgentRun.Status.QUEUED)

    @patch(
        "agents.graphs.agent_run.generate_agent_reply",
        side_effect=lambda _history: AIMessage(content="Second reply."),
    )
    def test_run_reuses_existing_conversation_and_loads_history(self, _mock_chat):
        first = self.client.post(
            "/api/agent/runs/",
            {"message": "First message"},
            format="json",
        ).json()["data"]

        second = self.client.post(
            "/api/agent/runs/",
            {
                "conversation_id": first["run"]["conversation"]["id"],
                "message": "Continue",
            },
            format="json",
        )
        detail = self.client.get(
            f"/api/agent/conversations/{first['run']['conversation']['id']}/"
        )

        self.assertEqual(second.status_code, 202)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(len(detail.json()["data"]["messages"]), 4)
        self.assertEqual(len(detail.json()["data"]["runs"]), 2)

    def test_run_detail_returns_standard_error_shape_for_missing_run(self):
        response = self.client.get("/api/agent/runs/9999/")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["error"]["code"], "not_found")
        self.assertIn("request_id", response.json()["error"])

    def test_conversation_list_returns_user_conversations(self):
        Conversation.objects.create(user=self.user, title="First")
        Conversation.objects.create(user=self.user, title="Second")

        response = self.client.get("/api/agent/conversations/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["data"]), 2)
        self.assertEqual(response.json()["meta"]["count"], 2)

    def test_conversation_patch_updates_title(self):
        conversation = Conversation.objects.create(user=self.user, title="Old title")

        response = self.client.patch(
            f"/api/agent/conversations/{conversation.id}/",
            {"title": "New title"},
            format="json",
        )

        conversation.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(conversation.title, "New title")
        self.assertEqual(response.json()["data"]["title"], "New title")

    def test_conversation_delete_removes_conversation(self):
        conversation = Conversation.objects.create(user=self.user, title="Delete me")

        response = self.client.delete(f"/api/agent/conversations/{conversation.id}/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["meta"]["deleted"])
        self.assertFalse(Conversation.objects.filter(id=conversation.id).exists())

    def test_conversation_delete_rejects_active_run(self):
        conversation = Conversation.objects.create(user=self.user, title="Busy")
        AgentRun.objects.create(
            user=self.user,
            conversation=conversation,
            user_message="Still processing",
            status=AgentRun.Status.QUEUED,
        )

        response = self.client.delete(f"/api/agent/conversations/{conversation.id}/")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "conflict")

    def test_run_create_rejects_active_run_for_conversation(self):
        conversation = Conversation.objects.create(user=self.user, title="Busy")
        AgentRun.objects.create(
            user=self.user,
            conversation=conversation,
            user_message="Still processing",
            status=AgentRun.Status.RUNNING,
        )

        response = self.client.post(
            "/api/agent/runs/",
            {"conversation_id": conversation.id, "message": "Another one"},
            format="json",
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["error"]["code"], "conflict")

    def test_run_create_rejects_when_user_has_five_active_runs(self):
        for idx in range(5):
            conversation = Conversation.objects.create(user=self.user, title=f"Conv {idx}")
            AgentRun.objects.create(
                user=self.user,
                conversation=conversation,
                user_message=f"Message {idx}",
                status=AgentRun.Status.QUEUED,
            )

        response = self.client.post(
            "/api/agent/runs/",
            {"message": "Limit hit"},
            format="json",
        )

        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "too_many_requests")
