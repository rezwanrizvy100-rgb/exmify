"""Exam rules. The server decides the paper, the deadline and the score."""
import random
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Answer, Attempt, Question

# Late requests that left the browser just before the deadline are still accepted.
GRACE = timedelta(seconds=5)


class ExamError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def mcq_pool(exam):
    return exam.question_pool.filter(kind=Question.Kind.MCQ)


def is_open(attempt):
    return attempt.status == Attempt.Status.IN_PROGRESS


def is_expired(attempt, now=None):
    return (now or timezone.now()) > attempt.deadline + GRACE


def remaining_seconds(attempt):
    return max(0, int((attempt.deadline - timezone.now()).total_seconds()))


def lock_attempt(student, attempt_id):
    """Row lock, so a save can never land while the same attempt is being graded."""
    try:
        return (Attempt.objects.select_for_update(of=('self',))
                .select_related('exam__subject')
                .get(pk=attempt_id, student=student))
    except Attempt.DoesNotExist:
        raise ExamError('Attempt not found.', 404)


def start_attempt(student, exam):
    """Create the student's randomized paper, or return the one already started."""
    existing = Attempt.objects.filter(student=student, exam=exam).first()
    if existing:
        return existing

    now = timezone.now()
    if now < exam.opens_at:
        raise ExamError('This exam has not opened yet.', 403)
    if now >= exam.closes_at:
        raise ExamError('This exam has closed.', 403)

    ids = list(mcq_pool(exam).filter(options__is_correct=True).values_list('id', flat=True))
    if not exam.question_count or len(ids) < exam.question_count:
        raise ExamError('This exam is not ready yet. Please tell your teacher.', 409)

    try:
        with transaction.atomic():
            attempt = Attempt.objects.create(
                student=student, exam=exam,
                # Nobody can work past the end of the exam window.
                deadline=min(now + timedelta(minutes=exam.duration_minutes), exam.closes_at),
            )
            Answer.objects.bulk_create([
                Answer(attempt=attempt, question_id=qid, position=position)
                for position, qid in enumerate(random.sample(ids, exam.question_count), 1)
            ])
    except IntegrityError:  # two "start" requests at once
        return Attempt.objects.get(student=student, exam=exam)
    return attempt


def save_answers(attempt, choices):
    """choices: {question_id: option_id or None}. The caller holds the row lock."""
    if not isinstance(choices, dict):
        raise ExamError('Invalid answers.')

    rows = {a.question_id: a for a in attempt.answers.prefetch_related('question__options')}
    changed = []
    for question_id, option_id in choices.items():
        try:
            row = rows[int(question_id)]
            option_id = None if option_id is None else int(option_id)
        except (KeyError, TypeError, ValueError):
            raise ExamError('That question is not on your paper.')
        if option_id is not None and option_id not in {o.id for o in row.question.options.all()}:
            raise ExamError('That option does not belong to the question.')
        row.selected_option_id = option_id
        row.saved_at = timezone.now()
        changed.append(row)

    Answer.objects.bulk_update(changed, ['selected_option', 'saved_at'])


def finalize(attempt):
    """Grade and close the attempt. Safe to call twice. The caller holds the row lock."""
    if not is_open(attempt):
        return attempt

    score = Decimal('0')
    needs_marking = False
    rows = list(attempt.answers.select_related('question', 'selected_option'))
    for row in rows:
        if row.question.kind != Question.Kind.MCQ:
            needs_marking = True
            continue
        correct = row.selected_option is not None and row.selected_option.is_correct
        row.marks_awarded = Decimal(row.question.marks if correct else 0)
        score += row.marks_awarded

    Answer.objects.bulk_update(rows, ['marks_awarded'])
    attempt.status = Attempt.Status.SUBMITTED if needs_marking else Attempt.Status.GRADED
    attempt.score = None if needs_marking else score
    attempt.submitted_at = min(timezone.now(), attempt.deadline)
    attempt.save(update_fields=['status', 'score', 'submitted_at'])
    return attempt


def finalize_expired(student):
    """There is no background job: overdue attempts are closed on the next request."""
    overdue = Attempt.objects.filter(
        student=student, status=Attempt.Status.IN_PROGRESS,
        deadline__lt=timezone.now() - GRACE)
    for attempt_id in list(overdue.values_list('id', flat=True)):
        with transaction.atomic():
            finalize(lock_attempt(student, attempt_id))


def attempt_payload(attempt):
    """What the browser may see. Never includes which option is correct."""
    exam = attempt.exam
    rows = list(attempt.answers.select_related('question').prefetch_related('question__options'))
    data = {
        'attempt_id': attempt.id,
        'exam_id': exam.id,
        'title': exam.title,
        'subject': exam.subject.name,
        'status': attempt.status,
        'count': len(rows),
        'answered': sum(1 for r in rows if r.selected_option_id),
        'total_marks': sum(r.question.marks for r in rows),
    }
    if not is_open(attempt):
        data['score'] = attempt.score
        return data

    questions = []
    for row in rows:
        options = sorted(row.question.options.all(), key=lambda o: o.id)
        # Shuffled per student, but the same order after every reload.
        random.Random(f'{attempt.id}:{row.question_id}').shuffle(options)
        questions.append({
            'id': row.question_id,
            'text': row.question.text,
            'marks': row.question.marks,
            'selected': row.selected_option_id,
            'options': [{'id': o.id, 'text': o.text} for o in options],
        })
    data['remaining_seconds'] = remaining_seconds(attempt)
    data['questions'] = questions
    return data
