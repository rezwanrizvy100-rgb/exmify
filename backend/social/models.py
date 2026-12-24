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
