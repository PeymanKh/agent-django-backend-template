from contextlib import contextmanager
from urllib.parse import quote_plus

from django.conf import settings
from django.db import connections


@contextmanager
def checkpoint_saver():
    from langgraph.checkpoint.postgres import PostgresSaver

    with PostgresSaver.from_conn_string(_checkpoint_connection_string()) as saver:
        saver.setup()
        yield saver


def _checkpoint_connection_string():
    configured_url = getattr(settings, "LANGGRAPH_CHECKPOINT_DATABASE_URL", "")
    if configured_url:
        return configured_url

    db_settings = connections["default"].settings_dict
    user = quote_plus(str(db_settings.get("USER", "")))
    password = quote_plus(str(db_settings.get("PASSWORD", "")))
    host = db_settings.get("HOST", "localhost") or "localhost"
    port = db_settings.get("PORT", "5432") or "5432"
    name = db_settings["NAME"]

    auth = ""
    if user:
        auth = user
        if password:
            auth = f"{auth}:{password}"
        auth = f"{auth}@"

    return f"postgresql://{auth}{host}:{port}/{name}"
