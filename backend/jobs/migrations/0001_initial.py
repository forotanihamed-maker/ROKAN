import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='ProbeJob',
            fields=[
                ('id', models.UUIDField(primary_key=True, serialize=False)),
                ('number', models.PositiveIntegerField()),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('completed_at', models.DateTimeField(null=True)),
            ],
        ),
        migrations.CreateModel(
            name='ProbeReceipt',
            fields=[
                ('job', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, primary_key=True, related_name='receipt', serialize=False, to='jobs.probejob')),
                ('result', models.PositiveBigIntegerField()),
            ],
        ),
        migrations.AddIndex(
            model_name='probejob',
            index=models.Index(condition=models.Q(('completed_at__isnull', True)), fields=['created_at', 'id'], name='pending_probes'),
        ),
        migrations.AddConstraint(
            model_name='probejob',
            constraint=models.CheckConstraint(condition=models.Q(('number__range', (1, 1000000))), name='probe_number_range'),
        ),
    ]
