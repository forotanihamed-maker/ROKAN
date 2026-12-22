import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('jobs', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='Operation',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, primary_key=True, serialize=False)),
                ('actor_id', models.UUIDField()),
                ('action', models.CharField(max_length=64)),
                ('key', models.UUIDField()),
                ('input_digest', models.CharField(max_length=64)),
                ('request_id', models.UUIDField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
        ),
        migrations.CreateModel(
            name='ProbeRequested',
            fields=[
                ('operation', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, primary_key=True, serialize=False, to='jobs.operation')),
                ('number', models.PositiveIntegerField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('delivered_at', models.DateTimeField(null=True)),
            ],
        ),
        migrations.CreateModel(
            name='WriteReceipt',
            fields=[
                ('operation', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, primary_key=True, serialize=False, to='jobs.operation')),
                ('status', models.PositiveSmallIntegerField()),
                ('data', models.JSONField()),
            ],
        ),
        migrations.AddConstraint(
            model_name='operation',
            constraint=models.UniqueConstraint(fields=('actor_id', 'action', 'key'), name='unique_actor_action_key'),
        ),
        migrations.AddConstraint(
            model_name='operation',
            constraint=models.CheckConstraint(condition=models.Q(('action', ''), _negated=True), name='operation_action_present'),
        ),
        migrations.AddIndex(
            model_name='proberequested',
            index=models.Index(condition=models.Q(('delivered_at__isnull', True)), fields=['created_at', 'operation'], name='pending_probe_events'),
        ),
        migrations.AddConstraint(
            model_name='proberequested',
            constraint=models.CheckConstraint(condition=models.Q(('number__range', (1, 1000000))), name='requested_number_range'),
        ),
        migrations.AddConstraint(
            model_name='writereceipt',
            constraint=models.CheckConstraint(condition=models.Q(('status__range', (200, 299))), name='receipt_success'),
        ),
    ]
