import os
from functools import lru_cache

from langchain_core.messages import SystemMessage
from langchain_openai import ChatOpenAI

from agents.domain.exceptions import ProviderConfigurationError
from agents.prompts.agent import SYSTEM_PROMPT


@lru_cache(maxsize=1)
def get_agent_model():
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ProviderConfigurationError("OPENAI_API_KEY is not configured.")

    return ChatOpenAI(
        model=os.getenv("OPENAI_AGENT_MODEL", os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1-mini")),
        api_key=api_key,
        temperature=0.3,
    )


def generate_agent_reply(history):
    model = get_agent_model()
    messages = [SystemMessage(content=SYSTEM_PROMPT), *history]
    return model.invoke(messages)
