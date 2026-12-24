"""Admin pages: upload a CSV, or generate questions with AI, review, then save."""
import csv
import io
from datetime import timedelta

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.utils import timezone

from . import ai_questions, papers
from .models import Exam, Question, Subject
from .question_import import ImportProblem, import_questions


class CSVForm(forms.Form):
    file = forms.FileField(label='CSV file')


class GenerateForm(forms.Form):
    subject = forms.ModelChoiceField(Subject.objects.all())
    kind = forms.ChoiceField(choices=[('mcq', 'MCQ'), ('cq', 'CQ (creative)')], initial='mcq',
                             label='Type')
    chapter = forms.CharField(max_length=120, required=False)
    count = forms.IntegerField(min_value=1, max_value=ai_questions.MAX_QUESTIONS, initial=10)
    language = forms.ChoiceField(choices=[('Bangla', 'Bangla'), ('English', 'English')])
    material = forms.FileField(required=False, label='Source PDF or image',
                               help_text='Optional. Up to 20 pages.')
    source = forms.CharField(widget=forms.Textarea, required=False, label='Or paste text')
    instructions = forms.CharField(required=False, help_text='e.g. mostly hard, numerical problems')


def _page(model_admin, request, template, **context):
    return TemplateResponse(request, f'admin/core/question/{template}', {
        **model_admin.admin_site.each_context(request), 'opts': Question._meta, **context})


def csv_upload(model_admin, request):
    if not model_admin.has_add_permission(request):
        raise PermissionDenied
    form = CSVForm(request.POST or None, request.FILES or None)
    errors = []
    if form.is_valid():
        try:
            added, skipped = import_questions(form.cleaned_data['file'].read())
        except ImportProblem as problem:
            errors = problem.errors
        else:
            messages.success(request, f'Added {added} questions, skipped {skipped} duplicates.')
            return redirect('admin:core_question_changelist')
    return _page(model_admin, request, 'import.html', title='Upload CSV', form=form, errors=errors)


def generate(model_admin, request):
    if not model_admin.has_add_permission(request):
        raise PermissionDenied
    saving = 'csv' in request.POST
    form = GenerateForm() if request.method == 'GET' or saving else GenerateForm(request.POST, request.FILES)
    draft, errors = request.POST.get('csv', ''), []

    if saving:
        try:
            with transaction.atomic():
                added, skipped = import_questions(draft.encode())
                if request.POST.get('make_exam'):
                    _draft_exam(request, draft)
        except ImportProblem as problem:
            errors = problem.errors
        else:
            messages.success(request, f'Added {added} questions, skipped {skipped} duplicates.')
            return redirect('admin:core_question_changelist')
    elif form.is_valid():
        data = form.cleaned_data
        try:
            pages = papers.paper_pages([data['material']]) if data['material'] else []
            args = (data['subject'], data['chapter'], data['count'], data['language'],
                    data['instructions'], data['source'], pages)
            if data['kind'] == 'cq':
                return TemplateResponse(request, 'admin/core/question/cq_paper.html', {
                    'questions': ai_questions.generate_cq(*args), 'subject': data['subject']})
            draft = ai_questions.generate_csv(*args)
        except (papers.BadFile, ai_questions.AIProblem) as error:
            errors = [str(error)]

    return _page(model_admin, request, 'generate.html', title='Generate questions with AI',
                 form=form, draft=draft, errors=errors)


def _draft_exam(request, draft):
    """An unpublished exam from the reviewed questions; the teacher sets the time and publishes."""
    if not request.user.has_perm('core.add_exam'):
        raise ImportProblem(['You do not have permission to create exams. Untick that box.'])
    pool = []
    for row in csv.DictReader(io.StringIO(draft, newline='')):
        row = {(k or '').strip().lower(): (v or '').strip() for k, v in row.items() if k}
        if row.get('question'):
            pool += Question.objects.filter(subject__code__iexact=row['subject'], text=row['question'])[:1]
    subjects = {q.subject_id for q in pool}
    if len(subjects) != 1:
        raise ImportProblem(['An exam can only use one subject.'])
    opens = timezone.now() + timedelta(days=1)
    exam = Exam.objects.create(
        title=(request.POST.get('exam_title') or f'{pool[0].subject.name} practice')[:160],
        subject_id=subjects.pop(), opens_at=opens, closes_at=opens + timedelta(days=1),
        duration_minutes=len(pool), question_count=len(set(pool)))
    exam.question_pool.set(pool)
