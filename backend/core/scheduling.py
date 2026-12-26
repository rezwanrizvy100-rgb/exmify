"""Create the next exam of every active schedule, using questions already in the bank."""
import logging
import os
import random
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from .models import Exam, ExamSchedule, Question

log = logging.getLogger(__name__)


def next_window(schedule, now):
    """The first opening time whose exam has not closed yet."""
    today = timezone.localtime(now).date()
    days = {int(d) for d in schedule.days.split(',') if d}
    for offset in range(-7, 9):
        date = today + timedelta(days=offset)
        if date.weekday() not in days:
            continue
        opens = timezone.make_aware(datetime.combine(date, schedule.opens_time))
        closes = opens + timedelta(hours=schedule.open_hours)
        if closes > now:
            return opens, closes
    return None


def _bank(schedule):
    bank = Question.objects.filter(subject=schedule.subject, kind=Question.Kind.MCQ,
                                   options__is_correct=True)
    if schedule.chapter:
        bank = bank.filter(chapter__iexact=schedule.chapter.strip())
    return bank


def unused_count(schedule):
    used = Exam.question_pool.through.objects.filter(exam__created_by=None).values('question_id')
    return _bank(schedule).exclude(id__in=used).count()


def pick_questions(schedule):
    """Random questions, preferring ones no earlier exam has used."""
    bank = _bank(schedule)
    ids = list(bank.values_list('id', flat=True))
    if len(ids) < schedule.question_count:
        return []
    used = set(Exam.question_pool.through.objects.filter(question_id__in=ids, exam__created_by=None)
               .values_list('question_id', flat=True))
    random.shuffle(ids)
    ids.sort(key=lambda i: i in used)  # stable: unused first, each group still shuffled
    return ids[:schedule.question_count]


def make_due_exams():
    """Safe to call on every request. A problem here must never break the dashboard."""
    try:
        for pk in ExamSchedule.objects.filter(is_active=True).values_list('id', flat=True):
            with transaction.atomic():
                _make(ExamSchedule.objects.select_for_update().get(pk=pk))
    except Exception:
        log.exception('Scheduled exams could not be created')


def _make(schedule):
    window = next_window(schedule, timezone.now())
    if not window or (schedule.last_opens and window[0] <= schedule.last_opens):
        return
    if schedule.kind == 'cq':  # written fresh by the AI each time
        if os.getenv('AUTO_QUESTIONS') == 'True':
            from . import auto_questions
            cq_pk = schedule.pk
            transaction.on_commit(lambda: auto_questions.queue(cq_pk))
        return
    if os.getenv('AUTO_QUESTIONS') == 'True' and unused_count(schedule) < schedule.question_count:
        from . import auto_questions
        pk = schedule.pk
        transaction.on_commit(lambda: auto_questions.queue(pk))
        if window[0] - timezone.now() > timedelta(hours=2):
            return  # wait for fresh questions; close to opening time, reuse old ones
    ids = pick_questions(schedule)
    if not ids:
        log.warning('Schedule "%s" needs more questions in the bank', schedule)
        return
    opens, closes = window
    exam = Exam.objects.create(
        title=f'{schedule.title} - {timezone.localtime(opens):%d %b}', subject=schedule.subject,
        opens_at=opens, closes_at=closes, duration_minutes=schedule.duration_minutes,
        question_count=schedule.question_count, is_published=True)
    exam.question_pool.set(ids)
    schedule.last_opens = opens
    schedule.save(update_fields=['last_opens'])
