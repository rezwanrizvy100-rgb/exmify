from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.urls import path
from django.utils.html import format_html, format_html_join

from . import ai_marking, papers, question_admin, scheduling
from .models import Attempt, Exam, ExamSchedule, Option, PaperPage, Question, Student, Subject


@admin.register(Student)
class StudentAdmin(UserAdmin):
    list_display = ['student_id', 'full_name', 'batch', 'is_staff']
    search_fields = ['student_id', 'full_name']
    ordering = ['student_id']
    fieldsets = [
        (None, {'fields': ['student_id', 'password']}),
        ('Profile', {'fields': ['full_name', 'email', 'batch']}),
        ('Access', {'fields': ['is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions']}),
    ]
    add_fieldsets = [(None, {'fields': ['student_id', 'full_name', 'password1', 'password2']})]


class OptionInline(admin.TabularInline):
    model = Option
    extra = 4


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'subject', 'chapter', 'kind', 'marks']
    list_filter = ['subject', 'kind']
    search_fields = ['text']
    inlines = [OptionInline]

    def get_urls(self):
        def view(func):
            return self.admin_site.admin_view(lambda request: func(self, request))
        return [
            path('import/', view(question_admin.csv_upload), name='core_question_import'),
            path('generate/', view(question_admin.generate), name='core_question_generate'),
        ] + super().get_urls()


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault('widget', MultipleFileInput(attrs={'accept': '.pdf,image/*'}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        return [single(d, initial) for d in data if d] if isinstance(data, (list, tuple)) else []


# Answer keys may be typed in English or Bangla letters.
KEY_LETTERS = str.maketrans({'ক': 'A', 'খ': 'B', 'গ': 'C', 'ঘ': 'D'})


class ExamForm(forms.ModelForm):
    paper_upload = MultipleFileField(
        required=False, label='Question paper (PDF or images)',
        help_text='For uploaded papers. Choose one PDF, or several images in page order. '
                  'Uploading again replaces the old paper.')
    answer_upload = MultipleFileField(
        required=False, label='Answer sheet (PDF or images)',
        help_text='Optional. Students who handed in answers see it after the exam closes. '
                  'Uploading again replaces the old one.')

    class Meta:
        model = Exam
        fields = '__all__'
        help_texts = {
            'answer_key': 'MCQ paper only. One letter per question in order, e.g. ABDCA or কখঘগক.',
            'total_marks': 'CQ paper only.',
            'question_count': 'For an MCQ paper this is filled in from the answer key.',
            'duration_minutes': 'For CQ, include time for students to photograph and upload their pages.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['question_count'].required = False
        self.pages = []
        self.answer_pages = []

    def clean(self):
        data = super().clean()
        kind = data.get('paper_type')
        key = ''.join(c for c in (data.get('answer_key') or '').translate(KEY_LETTERS).upper()
                      if c not in ' ,.-\n\r\t')
        data['answer_key'] = key
        if kind == Exam.Paper.MCQ_PAPER:
            if not key or set(key) - set('ABCD'):
                self.add_error('answer_key', 'Enter only A, B, C or D, one for each question.')
            data['question_count'] = len(key)
        elif not data.get('question_count'):
            self.add_error('question_count', 'Enter the number of questions.')
        data['total_marks'] = data.get('total_marks') or 0
        if kind == Exam.Paper.CQ_PAPER and not data['total_marks']:
            self.add_error('total_marks', 'Enter the total marks of the paper.')

        if kind and kind != Exam.Paper.BANK:
            files = data.get('paper_upload')
            if files:
                try:
                    self.pages = papers.paper_pages(files)
                except papers.BadFile as error:
                    self.add_error('paper_upload', str(error))
            elif not (self.instance.pk and self.instance.pages.filter(is_answer=False).exists()):
                self.add_error('paper_upload', 'Upload the question paper.')
        if data.get('answer_upload'):
            try:
                self.answer_pages = papers.paper_pages(data['answer_upload'])
            except papers.BadFile as error:
                self.add_error('answer_upload', str(error))
        return data


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    form = ExamForm
    list_display = ['title', 'subject', 'paper_type', 'opens_at', 'closes_at', 'is_published']
    list_filter = ['subject', 'paper_type', 'is_published']
    filter_horizontal = ['question_pool']
    readonly_fields = ['current_paper', 'current_answers']
    fields = ['title', 'subject', 'paper_type', 'paper_upload', 'current_paper', 'answer_upload', 'current_answers', 'answer_key', 'total_marks',
              'question_count', 'question_pool', 'opens_at', 'closes_at', 'duration_minutes', 'is_published']

    @admin.display(description='Current pages')
    def current_paper(self, exam):
        return self._thumbnails(exam, False, 'No paper uploaded')

    @admin.display(description='Current answer sheet')
    def current_answers(self, exam):
        return self._thumbnails(exam, True, 'No answer sheet uploaded')

    def _thumbnails(self, exam, is_answer, empty):
        ids = exam.pages.filter(is_answer=is_answer).values_list('id', flat=True) if exam.pk else []
        return format_html_join(
            ' ', '<a href="/api/pages/{0}/" target="_blank"><img src="/api/pages/{0}/" width="110" alt="page"></a>',
            ((pk,) for pk in ids)) or empty

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        for images, is_answer in ((form.pages, False), (form.answer_pages, True)):
            if images:
                obj.pages.filter(is_answer=is_answer).delete()
                PaperPage.objects.bulk_create(
                    [PaperPage(exam=obj, position=n, image=image, is_answer=is_answer)
                     for n, image in enumerate(images, 1)])


class AttemptForm(forms.ModelForm):
    class Meta:
        model = Attempt
        fields = ['score']

    def clean_score(self):
        score = self.cleaned_data['score']
        if score is not None and self.instance.exam.paper_type == Exam.Paper.CQ_PAPER:
            if self.instance.status == Attempt.Status.IN_PROGRESS:
                raise forms.ValidationError('The student has not submitted yet.')
            if not 0 <= score <= self.instance.exam.total_marks:
                raise forms.ValidationError(f'Give a mark from 0 to {self.instance.exam.total_marks}.')
        return score


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    """To mark a CQ exam: open the attempt, read the pages, type the score, save."""
    form = AttemptForm
    list_display = ['student', 'exam', 'status', 'score', 'started_at']
    list_filter = ['status', 'exam']
    fields = ['student', 'exam', 'status', 'started_at', 'submitted_at', 'answer_pages', 'ai_notes', 'score']
    actions = ['mark_with_ai']
    readonly_fields = ['student', 'exam', 'status', 'started_at', 'submitted_at', 'answer_pages', 'ai_notes']

    @admin.display(description='AI marking notes')
    def ai_notes(self, attempt):
        return format_html('<div style="white-space:pre-wrap">{}</div>', attempt.sheet.get('ai') or 'None')

    @admin.action(description='Mark with AI (CQ waiting for marks)', permissions=['change'])
    def mark_with_ai(self, request, queryset):
        ids = list(queryset.filter(status=Attempt.Status.SUBMITTED, exam__paper_type=Exam.Paper.CQ_PAPER)
                   .values_list('id', flat=True))
        for attempt_id in ids:
            ai_marking.queue(attempt_id)
        self.message_user(request, f'Marking {len(ids)} attempts. Refresh in a minute or two.')

    @admin.display(description='Uploaded answer pages (click to enlarge)')
    def answer_pages(self, attempt):
        return format_html_join(
            ' ', '<a href="/api/photos/{0}/" target="_blank"><img src="/api/photos/{0}/" width="220" alt="answer page"></a>',
            ((pk,) for pk in attempt.photos.values_list('id', flat=True))) or 'None'

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        if obj.score is not None and obj.status == Attempt.Status.SUBMITTED:
            obj.status = Attempt.Status.GRADED
        obj.save(update_fields=['score', 'status'])


admin.site.register(Subject)


WEEKDAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']


class ScheduleForm(forms.ModelForm):
    days = forms.MultipleChoiceField(
        choices=[(str(n), name) for n, name in enumerate(WEEKDAYS)], widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = ExamSchedule
        fields = '__all__'
        help_texts = {
            'chapter': 'Leave blank to use the whole subject. Otherwise type it exactly as on the questions.',
            'opens_time': 'Bangladesh time.',
            'open_hours': 'How long students can start the exam.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial['days'] = self.instance.days.split(',')

    def clean_days(self):
        return ','.join(self.cleaned_data['days'])

    def clean(self):
        data = super().clean()
        for name in ('open_hours', 'duration_minutes', 'question_count'):
            if data.get(name) == 0:
                self.add_error(name, 'Must be more than 0.')
        return data


@admin.register(ExamSchedule)
class ExamScheduleAdmin(admin.ModelAdmin):
    form = ScheduleForm
    list_display = ['title', 'kind', 'subject', 'chapter', 'opens_time', 'question_count', 'is_active']

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if obj.is_active and obj.kind == 'cq':
            scheduling.make_due_exams()
        elif obj.is_active:
            if not scheduling.pick_questions(obj):
                self.message_user(request, 'Not enough questions yet. With AUTO_QUESTIONS=True the AI '
                                           'is writing them now; otherwise add more.', level='warning')
            scheduling.make_due_exams()
