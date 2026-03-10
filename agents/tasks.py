from celery import shared_task

from agents.application.services import AgentRunService
from agents.models import AgentRun


@shared_task
def process_agent_run(run_id):
    run = AgentRun.objects.select_related("user").get(id=run_id)
    service = AgentRunService(user=run.user)
    service.process_run(run_id)
