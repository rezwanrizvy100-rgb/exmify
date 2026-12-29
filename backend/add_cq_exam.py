"""Adds CQ (written) to "Create exam". Put in E:\\EXMIFY\\backend and run: python add_cq_exam.py"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
SITE = BACKEND.parent
PATHS = {'custom': BACKEND / 'core/custom.py', 'service': BACKEND / 'core/exam_service.py',
         'page': SITE / 'dashboard.html', 'create': SITE / 'js/create.js', 'app': SITE / 'js/app.js'}

CQ_CODE = '''CQ_MAX_QUESTIONS = 7


def make_cq(user, subject, chapter, count, minutes, language):
    """AI writes creative questions, a second call checks them. Returns the exam, or None."""
    items = ai_questions.generate_cq(subject, chapter, min(count + 1, 11), language, 'NCTB HSC board style.')
    listing = '\\\\n\\\\n'.join(
        f'Question {n}\\\\n' + '\\\\n'.join(f'{k}: {v}' for k, v in q.items()) for n, q in enumerate(items, 1))
    checks = ai_questions._ask(
        'Check each creative question and its model answers. Solve the calculations yourself. Set ok '
        'to false if anything is wrong, unclear, missing data or needs a figure.\\\\n\\\\n' + listing,
        (), CQ_CHECK_SCHEMA)
    passed = {c['number'] for c in checks if c['ok']}
    good = [q for n, q in enumerate(items, 1) if n in passed][:count]
    if not good:
        return None
    a, b, c, d = ('a', 'b', 'c', 'd') if language == 'English' else ('\\u0995', '\\u0996', '\\u0997', '\\u0998')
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


def run_job('''

TYPE = '''
    <p><label for="createKind">Type</label><br>
      <select id="createKind" name="kind" style="width:100%;padding:8px">
        <option value="mcq">MCQ</option><option value="cq">CQ (written)</option></select></p>'''

code = {name: path.read_text(encoding='utf-8') for name, path in PATHS.items()}
if 'def make_cq' in code['custom']:
    sys.exit('Already added. Nothing changed.')
problems = []


def edit(name, old, new):
    if code[name].count(old) != 1:
        problems.append(f'{name}: could not find {old!r}')
    code[name] = code[name].replace(old, new, 1)


edit('custom', 'from .auto_questions import verified\n',
     'from .auto_questions import CQ_CHECK_SCHEMA, verified\nfrom .cq_pages import svg_page\n')
edit('custom', 'from .models import Exam, Question, Student, Subject\n',
     'from .models import Exam, PaperPage, Question, Student, Subject\n')
edit('custom', 'def run_job(', CQ_CODE)
edit('custom', 'count, minutes, language):\n    try:\n', "count, minutes, language, kind='mcq'):\n    try:\n")
edit('custom', '        ids = write_questions(subject, chapter, count, language)\n        if len(ids) < 5:\n',
     """        ids = [] if kind == 'cq' else write_questions(subject, chapter, count, language)
        if kind == 'cq':
            exam = make_cq(Student.objects.get(pk=user_id), subject, chapter, count, minutes, language)
            result = ({'state': 'done', 'id': exam.id} if exam else
                      {'state': 'error', 'error': 'The AI questions did not pass the check. Try again.'})
        elif len(ids) < 5:
""")
edit('custom', '    if not 5 <= count <= 50 or not 5 <= minutes <= 120:\n',
     """    cq = request.data.get('kind') == 'cq'
    if cq and (not 1 <= count <= CQ_MAX_QUESTIONS or not 5 <= minutes <= 180):
        return Response({'error': 'For CQ, choose 1 to 7 questions and 5 to 180 minutes.'}, status=400)
    if not cq and (not 5 <= count <= 50 or not 5 <= minutes <= 120):
""")
edit('custom', "        if not request.data.get('ai'):\n", "        if not cq and not request.data.get('ai'):\n")
edit('custom', 'chapter, count, minutes, language)\n    return',
     "chapter, count, minutes, language, 'cq' if cq else 'mcq')\n    return")

# Your own practice exam: model answers open as soon as you submit.
edit('service', 'and timezone.now() >= attempt.exam.closes_at + GRACE',
     'and (attempt.exam.created_by_id is not None or timezone.now() >= attempt.exam.closes_at + GRACE)')
edit('app', "return exam.score !== null ? `Score ${escapeHtml(exam.score)}` : 'Submitted';",
     "return (exam.score !== null ? `Score ${escapeHtml(exam.score)}` : 'Submitted') + answersLink(exam);")

edit('page', '<form id="createForm">', '<form id="createForm">' + TYPE)

edit('create', "  const ai = $('createAI').checked;\n",
     "  const cq = $('createKind').value === 'cq';\n  if (cq) $('createAI').checked = true;\n"
     "  $('createAI').disabled = cq; // written questions are always new\n"
     "  const ai = $('createAI').checked;\n")
edit('create', "$('createAI').addEventListener('change', fill);\n",
     """$('createAI').addEventListener('change', fill);

$('createKind').addEventListener('change', () => {
  const cq = $('createKind').value === 'cq';
  const set = (id, text, min, max, value) => {
    document.querySelector(`label[for="${id}"]`).textContent = `${text} (${min} to ${max})`;
    Object.assign($(id), { min, max, value });
  };
  set('createCount', 'Questions', cq ? 1 : 5, cq ? 7 : 50, cq ? 3 : 25);
  set('createMinutes', 'Minutes', 5, cq ? 180 : 120, cq ? 60 : 25);
  if (!cq) $('createAI').checked = false;
  fill();
});
""")

if problems:
    print('Nothing was changed. Send these lines to Claude:')
    sys.exit('\n'.join(problems))
for name, path in PATHS.items():
    path.write_text(code[name], encoding='utf-8')
print('Done.')
