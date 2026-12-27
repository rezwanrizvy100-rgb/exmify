"""Practice exams that students make for themselves from the question bank."""
import csv
import io
import logging
import random
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from django.core.cache import cache
from django.db import connection, transaction
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import ai_questions
from .auto_questions import CQ_CHECK_SCHEMA, verified
from .cq_pages import svg_page
from .models import Exam, PaperPage, Question, Student, Subject
from .question_import import COLUMNS, import_questions
from .views import hidden_for

DAILY_LIMIT = 10
AI_DAILY_LIMIT = 3  # per student, so the free Gemini limit is not used up
AI_MAX_QUESTIONS = 30
log = logging.getLogger(__name__)
_queue = ThreadPoolExecutor(max_workers=1)


def available(subject):
    """MCQs a student may practise. Questions in a teacher's exam that has not closed stay hidden."""
    reserved = Exam.question_pool.through.objects.filter(
        exam__created_by=None, exam__closes_at__gt=timezone.now()).values('question_id')
    return list(Question.objects.filter(subject=subject, kind=Question.Kind.MCQ, options__is_correct=True)
                .exclude(id__in=reserved).values_list('id', flat=True))


def make_exam(user, subject, ids, minutes, title):
    now = timezone.now()
    exam = Exam.objects.create(
        created_by=user, subject=subject, title=title[:160], opens_at=now,
        closes_at=now + timedelta(days=1), duration_minutes=minutes,
        question_count=len(ids), is_published=True)
    exam.question_pool.set(ids)
    return exam


def write_questions(subject, chapter, count, language):
    """Ask Gemini, check the answers with a second call, save the good ones. Returns their ids."""
    draft = ai_questions.generate_csv(
        subject, chapter, min(count + 5, ai_questions.MAX_QUESTIONS), language,
        'NCTB HSC syllabus, board exam style, mixed difficulty, believable wrong options.')
    good = verified(list(csv.DictReader(io.StringIO(draft, newline=''))))
    if len(good) < 5:
        return []
    out = io.StringIO()
    writer = csv.DictWriter(out, COLUMNS, lineterminator='\n', extrasaction='ignore')
    writer.writeheader()
    writer.writerows(good)
    import_questions(out.getvalue().encode())
    texts = [row['question'].strip() for row in good]
    texts += [text + '$' for text in texts]  # the importer may close a missing $
    allowed = set(available(subject))
    ids = Question.objects.filter(subject=subject, text__in=texts).values_list('id', flat=True)
    return [i for i in ids if i in allowed][:count]


CQ_MAX_QUESTIONS = 7


def make_cq(user, subject, chapter, count, minutes, language):
    """AI writes creative questions, a second call checks them. Returns the exam, or None."""
    items = ai_questions.generate_cq(subject, chapter, min(count + 1, 11), language, 'NCTB HSC board style.')
    listing = '\\n\\n'.join(
        f'Question {n}\\n' + '\\n'.join(f'{k}: {v}' for k, v in q.items()) for n, q in enumerate(items, 1))
    checks = ai_questions._ask(
        'Check each creative question and its model answers. Solve the calculations yourself. Set ok '
        'to false if anything is wrong, unclear, missing data or needs a figure.\\n\\n' + listing,
        (), CQ_CHECK_SCHEMA)
    passed = {c['number'] for c in checks if c['ok']}
    good = [q for n, q in enumerate(items, 1) if n in passed][:count]
    if not good:
        return None
    a, b, c, d = ('a', 'b', 'c', 'd') if language == 'English' else ('\u0995', '\u0996', '\u0997', '\u0998')
    with transaction.atomic():
        now = timezone.now()
        exam = Exam.objects.create(
            created_by=user, subject=subject, title=f'My {subject.name} CQ practice'[:160],
            paper_type=Exam.Paper.CQ_PAPER, total_marks=10 * len(good), question_count=len(good),
            opens_at=now, closes_at=now + timedelta(days=1), duration_minutes=minutes, is_published=True)
        for n, q in enumerate(good, 1):
            paper = [f'{n}. {q["stem"]}', f'{a}) {q["ka"]}  [1]', f'{b}) {q["kha"]}  [2]',
                     f'{c}) {q["ga"]}  [3]', f'{d}) {q["gha"]}  [4]']
            answers = [f'{n}.', f'{a}) {q["answer_ka"]}', f'{b}) {q["answer_kha"]}',
                       f'{c}) {q["answer_ga"]}', f'{d}) {q["answer_gha"]}']
            PaperPage.objects.create(exam=exam, position=n, image=svg_page(paper))
            PaperPage.objects.create(exam=exam, position=n, image=svg_page(answers), is_answer=True)
    return exam


def run_job(key, user_id, subject_id, chapter, count, minutes, language, kind='mcq'):
    try:
        subject = Subject.objects.get(pk=subject_id)
        ids = [] if kind == 'cq' else write_questions(subject, chapter, count, language)
        if kind == 'cq':
            exam = make_cq(Student.objects.get(pk=user_id), subject, chapter, count, minutes, language)
            result = ({'state': 'done', 'id': exam.id} if exam else
                      {'state': 'error', 'error': 'The AI questions did not pass the check. Try again.'})
        elif len(ids) < 5:
            result = {'state': 'error', 'error': 'The AI could not write enough correct questions. Try again.'}
        else:
            user = Student.objects.get(pk=user_id)
            exam = make_exam(user, subject, ids, minutes, f'My {subject.name} AI practice')
            result = {'state': 'done', 'id': exam.id}
    except ai_questions.AIProblem as error:
        log.warning('AI practice exam failed: %s', error)
        message = str(error) if str(error).startswith('Free limit') else 'The AI is not working right now. Try later.'
        result = {'state': 'error', 'error': message}
    except Exception:
        log.exception('AI practice exam failed')
        result = {'state': 'error', 'error': 'Something went wrong. Try again.'}
    finally:
        cache.delete(f'aibusy:{user_id}')
    cache.set(key, result, 30 * 60)
    connection.close()


@api_view(['GET', 'POST'])
def custom_exam(request):
    user = request.user
    if request.method == 'GET':
        job = request.GET.get('job')
        if job:
            result = cache.get(f'aijob:{user.pk}:{job}')
            return Response(result or {'state': 'error', 'error': 'That request was lost. Please try again.'})
        return Response([{'id': s.id, 'name': s.name, 'available': len(available(s))}
                         for s in Subject.objects.order_by('name') if not hidden_for(user, s.name)])

    try:
        subject = Subject.objects.get(pk=int(request.data['subject']))
        count = int(request.data['count'])
        minutes = int(request.data['minutes'])
    except (KeyError, TypeError, ValueError, Subject.DoesNotExist):
        return Response({'error': 'Fill in all the fields.'}, status=400)
    if hidden_for(user, subject.name):
        return Response({'error': 'That subject is not in your group.'}, status=400)
    cq = request.data.get('kind') == 'cq'
    if cq and (not 1 <= count <= CQ_MAX_QUESTIONS or not 5 <= minutes <= 180):
        return Response({'error': 'For CQ, choose 1 to 7 questions and 5 to 180 minutes.'}, status=400)
    if not cq and (not 5 <= count <= 50 or not 5 <= minutes <= 120):
        return Response({'error': 'Choose 5 to 50 questions and 5 to 120 minutes.'}, status=400)

    with transaction.atomic():
        Student.objects.select_for_update().get(pk=user.pk)  # one request at a time
        if Exam.objects.filter(created_by=user,
                               opens_at__gt=timezone.now() - timedelta(days=1)).count() >= DAILY_LIMIT:
            return Response({'error': f'You can create {DAILY_LIMIT} exams a day.'}, status=429)
        if not cq and not request.data.get('ai'):
            ids = available(subject)
            if len(ids) < count:
                return Response({'error': f'Only {len(ids)} questions are available for this subject.'}, status=400)
            exam = make_exam(user, subject, random.sample(ids, count), minutes, f'My {subject.name} practice')
            return Response({'id': exam.id}, status=201)

    if count > AI_MAX_QUESTIONS:
        return Response({'error': f'AI exams can have up to {AI_MAX_QUESTIONS} questions.'}, status=400)
    chapter = ' '.join(str(request.data.get('chapter', '')).split())[:120]
    language = 'English' if request.data.get('language') == 'English' else 'Bangla'
    if not cache.add(f'aibusy:{user.pk}', 1, 15 * 60):
        return Response({'error': 'Your last AI exam is still being written.'}, status=429)
    used_key = f'aiused:{user.pk}:{timezone.localdate()}'
    cache.add(used_key, 0, 2 * 24 * 60 * 60)
    if cache.get(used_key, 0) >= AI_DAILY_LIMIT:
        cache.delete(f'aibusy:{user.pk}')
        return Response({'error': f'You can make {AI_DAILY_LIMIT} AI exams a day.'}, status=429)
    cache.incr(used_key)
    job = uuid.uuid4().hex
    key = f'aijob:{user.pk}:{job}'
    cache.set(key, {'state': 'working'}, 30 * 60)
    _queue.submit(run_job, key, user.pk, subject.pk, chapter, count, minutes, language, 'cq' if cq else 'mcq')
    return Response({'job': job}, status=202)
