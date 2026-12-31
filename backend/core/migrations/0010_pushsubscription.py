from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [('core', '0009_student_xp_battles')]
    operations = [migrations.CreateModel(name='PushSubscription', fields=[
        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
        ('endpoint', models.CharField(max_length=700, unique=True)),
        ('p256dh', models.CharField(max_length=200)),
        ('auth', models.CharField(max_length=100)),
        ('dates', models.JSONField(default=list)),
        ('last_sent', models.DateField(blank=True, null=True)),
        ('user', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
    ])]
