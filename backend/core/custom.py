"""Practice exams that students make for themselves from the question bank."""
import random
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Exam, Question, Student, Subject
from .views import hidden_for

DAILY_LIMIT = 10


def available(subject):
    """MCQs a student may practise. Questions in a teacher's exam that has not closed stay hidden."""
    reserved = Exam.question_pool.through.objects.filter(
        exam__created_by=None, exam__closes_at__gt=timezone.now()).values('question_id')
    return list(Question.objects.filter(subject=subject, kind=Question.Kind.MCQ, options__is_correct=True)
                .exclude(id__in=reserved).values_list('id', flat=True))


@api_view(['GET', 'POST'])
def custom_exam(request):
    if request.method == 'GET':
        subjects = []
        for subject in Subject.objects.order_by('name'):
            if hidden_for(request.user, subject.name):
                continue
            count = len(available(subject))
            if count >= 5:
                subjects.append({'id': subject.id, 'name': subject.name, 'available': count})
        return Response(subjects)

    try:
        subject = Subject.objects.get(pk=int(request.data['subject']))
        count = int(request.data['count'])
        minutes = int(request.data['minutes'])
    except (KeyError, TypeError, ValueError, Subject.DoesNotExist):
        return Response({'error': 'Fill in all the fields.'}, status=400)
    if hidden_for(request.user, subject.name):
        return Response({'error': 'That subject is not in your group.'}, status=400)
    if not 5 <= count <= 50 or not 5 <= minutes <= 120:
        return Response({'error': 'Choose 5 to 50 questions and 5 to 120 minutes.'}, status=400)

    with transaction.atomic():
        Student.objects.select_for_update().get(pk=request.user.pk)  # one request at a time
        now = timezone.now()
        if Exam.objects.filter(created_by=request.user,
                               opens_at__gt=now - timedelta(days=1)).count() >= DAILY_LIMIT:
            return Response({'error': f'You can create {DAILY_LIMIT} exams a day.'}, status=429)
        ids = available(subject)
        if len(ids) < count:
            return Response({'error': f'Only {len(ids)} questions are available for this subject.'}, status=400)
        exam = Exam.objects.create(
            created_by=request.user, subject=subject, title=f'My {subject.name} practice',
            opens_at=now, closes_at=now + timedelta(days=1), duration_minutes=minutes,
            question_count=count, is_published=True)
        exam.question_pool.set(random.sample(ids, count))
    return Response({'id': exam.id}, status=201)
