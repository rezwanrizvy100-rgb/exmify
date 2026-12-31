from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Greatest, Least


class StudentGroup(models.Model):
    class Group(models.TextChoices):
        SCIENCE = 'science', 'Science'
        ARTS = 'arts', 'Arts'
        COMMERCE = 'commerce', 'Commerce'

    student = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                   related_name='study_group')
    group = models.CharField(max_length=10, choices=Group.choices)


class Friendship(models.Model):
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    receiver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    accepted = models.BooleanField(default=False)

    class Meta:
        constraints = [
            # Only one row for any two students, whoever asked first.
            models.UniqueConstraint(Least('sender', 'receiver'), Greatest('sender', 'receiver'),
                                    name='one_friendship_per_pair'),
            models.CheckConstraint(condition=~Q(sender=F('receiver')), name='no_self_friendship'),
        ]


class Post(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    text = models.CharField(max_length=1000, blank=True)
    image = models.BinaryField(null=True, blank=True)
    likes = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name='+')
    created = models.DateTimeField(auto_now_add=True)
    story = models.BooleanField(default=False)  # disappears after a day

    def __str__(self):
        return self.text[:60]


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    text = models.CharField(max_length=500)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.text[:60]


class PostReaction(models.Model):
    """Which reaction someone chose. A like without a row here is a plain Like."""
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='reactions')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    kind = models.CharField(max_length=10)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['post', 'user'], name='one_reaction_per_post')]


class Challenge(models.Model):
    """The daily Quiz Drop."""
    post = models.OneToOneField(Post, on_delete=models.CASCADE, related_name='challenge')
    question = models.ForeignKey('core.Question', on_delete=models.CASCADE, related_name='+')
    day = models.DateField(unique=True)


class ChallengeAnswer(models.Model):
    challenge = models.ForeignKey(Challenge, on_delete=models.CASCADE, related_name='answers')
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    option = models.ForeignKey('core.Option', on_delete=models.CASCADE, related_name='+')

    class Meta:
        constraints = [models.UniqueConstraint(fields=['challenge', 'student'], name='one_quiz_answer')]
