from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Attempt, Exam, Option, Question, Student, Subject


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


@admin.register(Exam)
class ExamAdmin(admin.ModelAdmin):
    list_display = ['title', 'subject', 'opens_at', 'closes_at', 'is_published']
    list_filter = ['subject', 'is_published']
    filter_horizontal = ['question_pool']


@admin.register(Attempt)
class AttemptAdmin(admin.ModelAdmin):
    list_display = ['student', 'exam', 'status', 'score', 'started_at']
    list_filter = ['status', 'exam']


admin.site.register(Subject)