from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def fk(to, name='+'):
    return models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name=name, to=to)


def pk():
    return models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')


class Migration(migrations.Migration):
    dependencies = [('social', '0002_post_image_post_likes_alter_post_text'), ('core', '0010_pushsubscription')]
    operations = [
        migrations.CreateModel(name='PostReaction', fields=[
            ('id', pk()), ('kind', models.CharField(max_length=10)),
            ('post', fk('social.post', 'reactions')), ('user', fk(settings.AUTH_USER_MODEL))],
            options={'constraints': [models.UniqueConstraint(fields=('post', 'user'), name='one_reaction_per_post')]}),
        migrations.CreateModel(name='Challenge', fields=[
            ('id', pk()), ('day', models.DateField(unique=True)),
            ('post', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='challenge', to='social.post')),
            ('question', fk('core.question'))]),
        migrations.CreateModel(name='ChallengeAnswer', fields=[
            ('id', pk()), ('challenge', fk('social.challenge', 'answers')),
            ('student', fk(settings.AUTH_USER_MODEL)), ('option', fk('core.option'))],
            options={'constraints': [models.UniqueConstraint(fields=('challenge', 'student'), name='one_quiz_answer')]}),
    ]
