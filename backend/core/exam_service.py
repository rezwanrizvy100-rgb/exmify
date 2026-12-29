"""Exam rules. The server decides the paper, the deadline and the score."""
import os
import random
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import F
from django.utils import timezone

from .models import Answer, Attempt, Battle, Exam, Question, Student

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


def start_attempt(student, exam, battle=None):
    """Create the student's randomized paper, or return the one already started."""
    if battle is not None and (
        battle.exam_id != exam.id or battle.status != Battle.Status.ACTIVE
        or student.id not in (battle.challenger_id, battle.opponent_id)
    ):
        raise ExamError('This battle is not available.', 404)

    existing = Attempt.objects.filter(student=student, exam=exam).first()
    if existing:
        if battle is not None and existing.battle_id != battle.id:
            raise ExamError('You already started this exam outside the battle.', 409)
        return existing

    now = timezone.now()
    if now < exam.opens_at:
        raise ExamError('This exam has not opened yet.', 403)
    if now >= exam.closes_at:
        raise ExamError('This exam has closed.', 403)

    if exam.paper_type == Exam.Paper.BANK:
        ids = list(mcq_pool(exam).filter(options__is_correct=True).values_list('id', flat=True))
        ready = bool(exam.question_count) and len(ids) >= exam.question_count
    else:  # an uploaded paper has no rows in the question bank
        ids = []
        ready = exam.pages.filter(is_answer=False).exists() and (
            bool(exam.answer_key) if exam.paper_type == Exam.Paper.MCQ_PAPER else exam.total_marks > 0)
    if not ready:
        raise ExamError('This exam is not ready yet. Please tell your teacher.', 409)

    paper_ids = (random.Random(f'battle:{battle.pk}').sample(ids, exam.question_count)
                 if battle is not None and ids else
                 random.sample(ids, exam.question_count) if ids else [])
    try:
        with transaction.atomic():
            attempt = Attempt.objects.create(
                student=student, exam=exam,
                battle=battle,
                # Nobody can work past the end of the exam window.
                deadline=min(now + timedelta(minutes=exam.duration_minutes), exam.closes_at),
            )
            Answer.objects.bulk_create([
                Answer(attempt=attempt, question_id=qid, position=position)
                for position, qid in enumerate(paper_ids, 1)
            ])
    except IntegrityError:  # two "start" requests at once
        attempt = Attempt.objects.get(student=student, exam=exam)
        if battle is not None and attempt.battle_id != battle.id:
            raise ExamError('You already started this exam outside the battle.', 409)
        return attempt
    return attempt


def save_answers(attempt, choices):
    """choices: {question_id: option_id or None}. The caller holds the row lock."""
    if not isinstance(choices, dict):
        raise ExamError('Invalid answers.')
    if attempt.exam.paper_type != Exam.Paper.BANK:
        return _save_sheet(attempt, choices)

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

    if attempt.exam.paper_type != Exam.Paper.BANK:
        return _finalize_paper(attempt)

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
    return _close(attempt, None if needs_marking else score)


def _close(attempt, score):
    """A score of None means a teacher still has to mark it."""
    attempt.status = Attempt.Status.SUBMITTED if score is None else Attempt.Status.GRADED
    attempt.score = score
    attempt.submitted_at = min(timezone.now(), attempt.deadline)
    attempt.xp_earned = _exam_xp(attempt, score)
    attempt.save(update_fields=['status', 'score', 'submitted_at', 'xp_earned'])
    Student.objects.filter(pk=attempt.student_id).update(xp=F('xp') + attempt.xp_earned)
    _finish_battle(attempt)
    if score is None and attempt.exam.paper_type == Exam.Paper.CQ_PAPER and os.getenv('AI_MARKING') == 'True':
        from . import ai_marking
        transaction.on_commit(lambda: ai_marking.queue(attempt.id))
    return attempt


def _exam_xp(attempt, score):
    """Every completed exam earns XP, with a small accuracy bonus when scored."""
    if score is None:
        return 10
    if attempt.exam.paper_type == Exam.Paper.BANK:
        total = sum(attempt.answers.select_related('question').values_list('question__marks', flat=True))
    elif attempt.exam.paper_type == Exam.Paper.MCQ_PAPER:
        total = len(attempt.exam.answer_key)
    else:
        total = attempt.exam.total_marks
    bonus = min(20, max(0, int(Decimal(score) * 20 / Decimal(total)))) if total else 0
    return 10 + bonus


def _finish_battle(attempt):
    """Resolve a battle once both students have submitted their scored papers."""
    if not attempt.battle_id:
        return
    battle = Battle.objects.select_for_update().filter(pk=attempt.battle_id).first()
    if battle is None or battle.status != Battle.Status.ACTIVE:
        return
    attempts = list(Attempt.objects.filter(battle=battle).order_by('student_id'))
    if len(attempts) != 2 or any(a.status == Attempt.Status.IN_PROGRESS or a.score is None for a in attempts):
        return

    first, second = attempts
    if first.score > second.score:
        battle.winner_id = first.student_id
        Student.objects.filter(pk=first.student_id).update(xp=F('xp') + 25)
    elif second.score > first.score:
        battle.winner_id = second.student_id
        Student.objects.filter(pk=second.student_id).update(xp=F('xp') + 25)
    else:
        Student.objects.filter(pk__in=[first.student_id, second.student_id]).update(xp=F('xp') + 10)
    battle.status = Battle.Status.COMPLETED
    battle.completed_at = timezone.now()
    battle.save(update_fields=['winner', 'status', 'completed_at'])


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
    if exam.paper_type != Exam.Paper.BANK:
        return _paper_payload(attempt)
    rows = list(attempt.answers.select_related('question').prefetch_related('question__options'))
    data = {
        'attempt_id': attempt.id,
        'exam_id': exam.id,
        'kind': exam.paper_type,
        'title': exam.title,
        'subject': exam.subject.name,
        'status': attempt.status,
        'count': len(rows),
        'answered': sum(1 for r in rows if r.selected_option_id),
        'total_marks': sum(r.question.marks for r in rows),
        'xp_earned': attempt.xp_earned,
    }
    if not is_open(attempt):
        data['score'] = attempt.score
        data['solution'] = solution_info(attempt)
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


# ---------- uploaded papers ----------

LETTERS = 'ABCD'


def _save_sheet(attempt, choices):
    if not choices:
        return
    if attempt.exam.paper_type != Exam.Paper.MCQ_PAPER:
        raise ExamError('This exam has no answer sheet.')
    sheet = dict(attempt.sheet)
    for number, choice in choices.items():
        try:
            number = int(number)
            valid = 1 <= number <= len(attempt.exam.answer_key) and (choice is None or choice in (0, 1, 2, 3))
        except (TypeError, ValueError):
            valid = False
        if not valid:
            raise ExamError('That answer is not on your answer sheet.')
        sheet[str(number)] = choice
    attempt.sheet = sheet
    attempt.save(update_fields=['sheet'])


def _finalize_paper(attempt):
    if attempt.exam.paper_type == Exam.Paper.CQ_PAPER:
        # Nothing uploaded means nothing to mark.
        return _close(attempt, None if attempt.photos.exists() else Decimal('0'))
    score = sum(
        1 for number, letter in enumerate(attempt.exam.answer_key, 1)
        if attempt.sheet.get(str(number)) == LETTERS.index(letter))
    return _close(attempt, Decimal(score))


def _paper_payload(attempt):
    exam = attempt.exam
    mcq = exam.paper_type == Exam.Paper.MCQ_PAPER
    photos = list(attempt.photos.values_list('id', flat=True))
    count = len(exam.answer_key) if mcq else exam.question_count
    data = {
        'attempt_id': attempt.id,
        'exam_id': exam.id,
        'kind': exam.paper_type,
        'title': exam.title,
        'subject': exam.subject.name,
        'status': attempt.status,
        'count': count,
        'answered': sum(1 for v in attempt.sheet.values() if v is not None) if mcq else len(photos),
        'total_marks': count if mcq else exam.total_marks,
        'xp_earned': attempt.xp_earned,
    }
    if not is_open(attempt):
        data['score'] = attempt.score
        data['solution'] = solution_info(attempt)
        return data
    data['remaining_seconds'] = remaining_seconds(attempt)
    data['pages'] = [f'/api/pages/{pk}/' for pk in exam.pages.filter(is_answer=False).values_list('id', flat=True)]
    data['photos'] = [{'id': pk, 'url': f'/api/photos/{pk}/'} for pk in photos]
    data['questions'] = [{
        'id': n, 'selected': attempt.sheet.get(str(n)),
        'options': [{'id': i, 'text': letter} for i, letter in enumerate(LETTERS)],
    } for n in range(1, count + 1)] if mcq else []
    return data


# ---------- answer sheet ----------

def took_part(attempt):
    """Did the student hand something in?"""
    if attempt.exam.paper_type == Exam.Paper.CQ_PAPER:
        return attempt.photos.exists()
    if attempt.exam.paper_type == Exam.Paper.MCQ_PAPER:
        return any(v is not None for v in attempt.sheet.values())
    return attempt.answers.filter(selected_option__isnull=False).exists()


def can_see_solution(attempt):
    # Only after the window closes, so nobody can pass answers to someone still writing.
    return (not is_open(attempt) and (attempt.exam.created_by_id is not None or timezone.now() >= attempt.exam.closes_at + GRACE)
            and took_part(attempt))


def solution_info(attempt):
    ids = list(attempt.exam.pages.filter(is_answer=True).values_list('id', flat=True))
    released = bool(ids) and can_see_solution(attempt)
    return {
        'exists': bool(ids),
        'took_part': took_part(attempt),
        'opens': attempt.exam.closes_at,
        'pages': [f'/api/pages/{pk}/' for pk in ids] if released else [],
    }
