import uuid

from django.db import migrations, models


def populate_thread_ids(apps, schema_editor):
    Conversation = apps.get_model("agents", "Conversation")

    for conversation in Conversation.objects.filter(thread_id__isnull=True):
        conversation.thread_id = uuid.uuid4()
        conversation.save(update_fields=["thread_id"])


class Migration(migrations.Migration):
    dependencies = [
        ("agents", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="conversation",
            name="thread_id",
            field=models.UUIDField(editable=False, null=True),
        ),
        migrations.RunPython(populate_thread_ids, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="conversation",
            name="thread_id",
            field=models.UUIDField(default=uuid.uuid4, editable=False, unique=True),
        ),
        migrations.DeleteModel(
            name="Message",
        ),
    ]
