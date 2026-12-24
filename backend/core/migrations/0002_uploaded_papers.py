import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [('core', '0001_initial')]

    operations = [
        migrations.AddField(
            model_name='exam', name='paper_type',
            field=models.CharField(choices=[('bank', 'Random MCQs from the question bank'), ('mcq_paper', 'Uploaded paper: MCQ'), ('cq_paper', 'Uploaded paper: CQ (written)')], default='bank', max_length=10),
        ),
        migrations.AddField(
            model_name='exam', name='answer_key',
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AddField(
            model_name='exam', name='total_marks',
            field=models.PositiveSmallIntegerField(blank=True, default=0),
        ),
        migrations.AddField(
            model_name='attempt', name='sheet',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.CreateModel(
            name='PaperPage',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('position', models.PositiveSmallIntegerField()),
                ('image', models.BinaryField()),
                ('exam', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='pages', to='core.exam')),
            ],
            options={'ordering': ['position']},
        ),
        migrations.CreateModel(
            name='AnswerPhoto',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('image', models.BinaryField()),
                ('uploaded_at', models.DateTimeField(auto_now_add=True)),
                ('attempt', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='photos', to='core.attempt')),
            ],
            options={'ordering': ['id']},
        ),
    ]
