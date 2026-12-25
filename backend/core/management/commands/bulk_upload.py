"""python manage.py bulk_upload
Put pictures or PDFs in  backend/board_papers/<subject-code>/<chapter name>/"""
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand
from django.utils import timezone

from core import ai_questions, bulk, papers
from core.models import Exam, Question, Subject

TYPES = {'.pdf', '.jpg', '.jpeg', '.png'}


class Command(BaseCommand):
    help = 'Read every paper in board_papers, save the MCQs and publish an exam for each folder.'

    def add_arguments(self, parser):
        parser.add_argument('folder', nargs='?', default=str(settings.BASE_DIR / 'board_papers'))

    def handle(self, *args, folder, **options):
        root = Path(folder)
        root.mkdir(exist_ok=True)
        (root / '.gitignore').write_text('*\n')  # papers never go to GitHub
        for subject in Subject.objects.all():
            (root / subject.code).mkdir(exist_ok=True)
        folders = [d for d in sorted(root.glob('*/*')) if d.is_dir()]
        if not folders:
            self.stdout.write(f'Make a folder like {root}/<subject-code>/Dhaka Board 2025 and add pictures.')
        for directory in folders:
            subject = Subject.objects.filter(code__iexact=directory.parent.name).first()
            files = sorted(p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in TYPES)
            if not subject or not files:
                continue
            chapter = directory.name[:120]
            for path in files:
                self.stdout.write(f'Reading {chapter} / {path.name} ...')
                try:
                    with path.open('rb') as handle:
                        pages = papers.paper_pages([File(handle, name=path.name)])
                    found, added = bulk.read(pages, subject, chapter)
                except papers.BadFile as error:
                    self.stdout.write(f'  {error}')
                    continue
                except ai_questions.AIProblem as error:
                    self.stdout.write(f'  {error}\nStopped. Run the command again later.')
                    return
                self.stdout.write(f'  found {found}, added {added}')
                if found:
                    (directory / 'done').mkdir(exist_ok=True)
                    path.replace(directory / 'done' / path.name)
            self.publish(subject, chapter)

    def publish(self, subject, chapter):
        """One exam from this folder's questions, open now for a week."""
        ids = list(Question.objects.filter(subject=subject, chapter=chapter, kind=Question.Kind.MCQ,
                                           options__is_correct=True).values_list('id', flat=True))
        title = f'{chapter} - {subject.name}'[:160]
        if not ids or Exam.objects.filter(title=title).exists():
            return
        now = timezone.now()
        exam = Exam.objects.create(
            title=title, subject=subject, opens_at=now, closes_at=now + timedelta(days=7),
            duration_minutes=len(ids), question_count=len(ids), is_published=True)
        exam.question_pool.set(ids)
        self.stdout.write(f'  Exam published: {title} ({len(ids)} questions)')
