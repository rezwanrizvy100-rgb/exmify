from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [('core', '0002_uploaded_papers')]

    operations = [
        migrations.AddField(
            model_name='paperpage', name='is_answer',
            field=models.BooleanField(default=False),
        ),
    ]
