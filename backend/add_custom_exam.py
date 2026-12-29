"""Adds "Create exam" to EXMIFY. Put this file in E:\\EXMIFY\\backend and run: python add_custom_exam.py"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
SITE = BACKEND.parent

CUSTOM_PY = '''"""Practice exams that students make for themselves from the question bank."""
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
'''

CREATE_JS = '''import { api } from './api.js';
import { openExam } from './navigation.js';

const $ = (id) => document.getElementById(id);
const fail = (error) => {
  if (error.signedOut) return location.replace('login.html');
  $('createMessage').textContent = error.message;
};

$('createBtn').addEventListener('click', async () => {
  $('createMessage').textContent = '';
  $('createSubmit').disabled = true;
  $('createDialog').showModal();
  try {
    const subjects = await api('/api/custom-exam/');
    $('createSubject').replaceChildren(...subjects.map(
      (s) => new Option(`${s.name} (${s.available} questions)`, s.id)));
    $('createSubmit').disabled = subjects.length === 0;
    if (!subjects.length) $('createMessage').textContent = 'No subject has enough questions yet.';
  } catch (error) {
    fail(error);
  }
});

$('createCancel').addEventListener('click', () => $('createDialog').close());

$('createForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  $('createSubmit').disabled = true;
  try {
    const exam = await api('/api/custom-exam/', Object.fromEntries(new FormData(event.target)));
    try { sessionStorage.setItem('exmify:start', exam.id); } catch { /* exam page asks */ }
    openExam(exam.id);
  } catch (error) {
    fail(error);
    $('createSubmit').disabled = false;
  }
});
'''

DIALOG = '''<dialog id="createDialog" aria-labelledby="createTitle">
  <h2 id="createTitle">Create your exam</h2>
  <form id="createForm">
    <p><label for="createSubject">Subject</label><br>
      <select id="createSubject" name="subject" required style="width:100%;padding:8px"></select></p>
    <p><label for="createCount">Questions (5 to 50)</label><br>
      <input id="createCount" name="count" type="number" min="5" max="50" value="25" required style="width:100%;padding:8px"></p>
    <p><label for="createMinutes">Minutes (5 to 120)</label><br>
      <input id="createMinutes" name="minutes" type="number" min="5" max="120" value="25" required style="width:100%;padding:8px"></p>
    <p id="createMessage" role="status"></p>
    <div class="actions">
      <button class="btn" type="button" id="createCancel">Cancel</button>
      <button class="btn btn-primary" type="submit" id="createSubmit">Start exam</button>
    </div>
  </form>
</dialog>
<script type="module" src="js/app.js"></script>
<script type="module" src="js/create.js"></script>'''

OWN = '''def visible_exams(user):
    return Exam.objects.select_related('subject').filter(Q(created_by=None) | Q(created_by=user))


'''


def main():
    paths = {name: BACKEND / name for name in ('core/models.py', 'core/views.py', 'core/scheduling.py', 'config/urls.py')}
    paths['dashboard'] = SITE / 'dashboard.html'
    code = {name: path.read_text(encoding='utf-8') for name, path in paths.items()}
    if 'created_by' in code['core/models.py']:
        sys.exit('Already added. Nothing changed.')
    problems = []

    def edit(name, old, new, times=1):
        found = code[name].count(old)
        if found != times:
            problems.append(f'{name}: expected {times} of {old!r}, found {found}')
        code[name] = code[name].replace(old, new)

    edit('core/models.py', "    is_published = models.BooleanField(default=False)\n",
         "    is_published = models.BooleanField(default=False)\n"
         "    # Empty for teacher exams. Set when a student makes a practice exam.\n"
         "    created_by = models.ForeignKey(Student, on_delete=models.CASCADE, null=True, blank=True)\n")

    edit('core/views.py', "from django.db import IntegrityError, transaction\n",
         "from django.db import IntegrityError, transaction\nfrom django.db.models import Q\n")
    edit('core/views.py', "Exam.objects.select_related('subject'), pk=exam_id",
         "visible_exams(request.user), pk=exam_id", times=2)
    edit('core/views.py', "@api_view(['GET'])\ndef exam_list", OWN + "@api_view(['GET'])\ndef exam_list")
    loop = "    for exam in Exam.objects.filter(is_published=True).select_related('subject'):\n"
    edit('core/views.py', loop,
         loop + "        if exam.created_by_id not in (None, request.user.id):\n            continue\n")

    # Practice exams must not count as "used" questions for the weekly schedules.
    edit('core/scheduling.py', "return _bank(schedule).filter(exam__isnull=True).count()",
         "used = Exam.question_pool.through.objects.filter(exam__created_by=None).values('question_id')\n"
         "    return _bank(schedule).exclude(id__in=used).count()")
    edit('core/scheduling.py', "filter(question_id__in=ids)", "filter(question_id__in=ids, exam__created_by=None)")

    edit('config/urls.py', "from core import views\n", "from core import custom, views\n")
    edit('config/urls.py', "    path('api/exams/', views.exam_list),\n",
         "    path('api/exams/', views.exam_list),\n    path('api/custom-exam/', custom.custom_exam),\n")

    lead = '<p class="lead">Times are in Bangladesh time.</p>'
    edit('dashboard', lead, lead + '\n  <p><button class="btn btn-primary" type="button" id="createBtn">Create exam</button></p>')
    edit('dashboard', '<script type="module" src="js/app.js"></script>', DIALOG)

    if problems:
        print('Nothing was changed. Send these lines to Claude:')
        sys.exit('\n'.join(problems))
    for name, path in paths.items():
        path.write_text(code[name], encoding='utf-8')
    (BACKEND / 'core/custom.py').write_text(CUSTOM_PY, encoding='utf-8')
    (SITE / 'js/create.js').write_text(CREATE_JS, encoding='utf-8')
    print('Done. Now run the makemigrations command.')


main()
