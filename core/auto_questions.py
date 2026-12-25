"""Top up the question bank for a schedule: one AI call writes, a second one checks blind."""
import csv
import io
import logging
import os
from concurrent.futures import ThreadPoolExecutor

from django.core.cache import cache
from django.db import connection, transaction
from django.utils import timezone

from . import ai_questions, scheduling
from .cq_pages import svg_page
from .models import Exam, ExamSchedule, PaperPage
from .question_import import COLUMNS, import_questions

log = logging.getLogger(__name__)
_queue = ThreadPoolExecutor(max_workers=1)

CHECK_SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['questions'],
    'properties': {'questions': {'type': 'array', 'items': {
        'type': 'object', 'additionalProperties': False, 'required': ['number', 'answer'],
        'properties': {'number': {'type': 'integer'},
                       'answer': {'type': 'string', 'enum': ['A', 'B', 'C', 'D', 'NONE']}},
    }}},
}


def queue(schedule_id):
    # At most one try per schedule every 15 minutes, to stay inside the free limit.
    if cache.add(f'topup:{schedule_id}', 1, 15 * 60):
        _queue.submit(_run, schedule_id)


def _run(schedule_id):
    try:
        if ExamSchedule.objects.get(pk=schedule_id).kind == 'cq':
            make_cq_exam(schedule_id)
        else:
            top_up(schedule_id)
            scheduling.make_due_exams()
    except Exception:
        log.exception('Automatic questions failed for schedule %s', schedule_id)
    finally:
        connection.close()


def top_up(schedule_id):
    schedule = ExamSchedule.objects.select_related('subject').get(pk=schedule_id)
    count = min(schedule.question_count + 5, ai_questions.MAX_QUESTIONS)
    draft = ai_questions.generate_csv(
        schedule.subject, schedule.chapter.strip(), count, os.getenv('AUTO_LANGUAGE') or 'Bangla',
        'NCTB HSC syllabus, board exam style, mixed difficulty, believable wrong options.')
    good = verified(list(csv.DictReader(io.StringIO(draft, newline=''))))
    if not good:
        log.warning('No generated question passed the check for "%s"', schedule)
        return 0
    out = io.StringIO()
    writer = csv.DictWriter(out, COLUMNS, lineterminator='\n', extrasaction='ignore')
    writer.writeheader()
    writer.writerows(good)
    added, _ = import_questions(out.getvalue().encode())
    log.info('Added %s of %s generated questions for "%s"', added, count, schedule)
    return added


def verified(rows):
    """Keep only questions where an independent solve gives the same answer."""
    blind = '\n\n'.join(
        f'{n}. {r["question"]}\nA) {r["option_a"]}\nB) {r["option_b"]}\nC) {r["option_c"]}\nD) {r["option_d"]}'
        for n, r in enumerate(rows, 1))
    answers = ai_questions._ask(
        'Solve each multiple-choice question carefully and independently. Answer NONE if the question '
        'is unclear, is factually wrong, needs a figure, or has no option or more than one option '
        f'that is correct.\n\n{blind}', (), CHECK_SCHEMA)
    solved = {a['number']: a['answer'] for a in answers}
    return [r for n, r in enumerate(rows, 1) if solved.get(n) == r['correct']]


CQ_CHECK_SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['questions'],
    'properties': {'questions': {'type': 'array', 'items': {
        'type': 'object', 'additionalProperties': False, 'required': ['number', 'ok'],
        'properties': {'number': {'type': 'integer'}, 'ok': {'type': 'boolean'}},
    }}},
}


def make_cq_exam(schedule_id):
    schedule = ExamSchedule.objects.select_related('subject').get(pk=schedule_id)
    window = scheduling.next_window(schedule, timezone.now())
    if not window or (schedule.last_opens and window[0] <= schedule.last_opens):
        return
    count = schedule.question_count
    items = ai_questions.generate_cq(
        schedule.subject, schedule.chapter.strip(), min(count + 1, 11),
        os.getenv('AUTO_LANGUAGE') or 'Bangla', 'NCTB HSC board style.')
    listing = '\n\n'.join(
        f'Question {n}\n' + '\n'.join(f'{k}: {v}' for k, v in q.items()) for n, q in enumerate(items, 1))
    checks = ai_questions._ask(
        'Check each creative question and its model answers. Solve the calculations yourself. Set ok '
        'to false if anything is wrong, unclear, missing data or needs a figure.\n\n' + listing,
        (), CQ_CHECK_SCHEMA)
    passed = {c['number'] for c in checks if c['ok']}
    good = [q for n, q in enumerate(items, 1) if n in passed][:count]
    if len(good) < count:
        log.warning('Not enough CQs passed the check for "%s"', schedule)
        return
    with transaction.atomic():
        schedule = ExamSchedule.objects.select_for_update().get(pk=schedule_id)
        opens, closes = window
        if schedule.last_opens and opens <= schedule.last_opens:
            return
        exam = Exam.objects.create(
            title=f'{schedule.title} - {timezone.localtime(opens):%d %b}', subject_id=schedule.subject_id,
            paper_type=Exam.Paper.CQ_PAPER, total_marks=10 * count, question_count=count,
            opens_at=opens, closes_at=closes, duration_minutes=schedule.duration_minutes,
            is_published=True)
        for n, q in enumerate(good, 1):
            paper = [f'{n}. {q["stem"]}', f'ক) {q["ka"]}  [1]', f'খ) {q["kha"]}  [2]',
                     f'গ) {q["ga"]}  [3]', f'ঘ) {q["gha"]}  [4]']
            answers = [f'{n}.', f'ক) {q["answer_ka"]}', f'খ) {q["answer_kha"]}',
                       f'গ) {q["answer_ga"]}', f'ঘ) {q["answer_gha"]}']
            PaperPage.objects.create(exam=exam, position=n, image=svg_page(paper))
            PaperPage.objects.create(exam=exam, position=n, image=svg_page(answers), is_answer=True)
        schedule.last_opens = opens
        schedule.save(update_fields=['last_opens'])
