from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [('social', '0003_reactions_quiz')]

    operations = [
        migrations.AddField(model_name='post', name='story', field=models.BooleanField(default=False)),
    ]
