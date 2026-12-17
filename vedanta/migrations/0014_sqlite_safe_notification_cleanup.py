"""Equivalent final state to 0014, without rebuilding a doomed constrained table.

Existing installations that applied the original 0014 automatically treat this
replacement as applied. See MIGRATION_REPAIR.md before deploying.
"""
from django.db import migrations


class Migration(migrations.Migration):
    replaces = [('vedanta', '0014_remove_adminnotificationreceipt_user_and_more')]
    dependencies = [('vedanta', '0013_delete_systemnotification')]
    operations = [
        migrations.RemoveField(model_name='platformsettings', name='feedback_alerts'),
        migrations.RemoveField(model_name='platformsettings', name='new_user_alerts'),
        migrations.DeleteModel(name='AdminNotificationReadState'),
        migrations.DeleteModel(name='AdminNotificationReceipt'),
    ]
