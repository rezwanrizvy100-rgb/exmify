"""Bulk MCQ upload from a CSV file. All rows are saved, or none."""
import csv
import io

from django.db import transaction

from .models import Option, Question, Subject

COLUMNS = ['subject', 'chapter', 'question', 'option_a', 'option_b',
           'option_c', 'option_d', 'correct', 'marks']


class ImportProblem(Exception):
    def __init__(self, errors):
        super().__init__(errors)
        self.errors = errors


def import_questions(data):
    """data is the file's bytes. Returns (added, skipped_duplicates)."""
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        raise ImportProblem(['Save the file as "CSV UTF-8" and upload it again.'])

    reader = csv.DictReader(io.StringIO(text, newline=''))
    reader.fieldnames = [(name or '').strip().lower() for name in reader.fieldnames or []]
    missing = [c for c in COLUMNS if c not in reader.fieldnames]
    if missing:
        raise ImportProblem([f'Missing columns: {", ".join(missing)}'])

    subjects = {s.code.lower(): s for s in Subject.objects.all()}
    rows, errors = [], []
    try:
        for raw in reader:
            line = reader.line_num
            row = {c: (raw[c] or '').strip() for c in COLUMNS}
            if not any(row.values()):
                continue
            options = [row[f'option_{x}'] for x in 'abcd']
            correct = row['correct'].upper()
            marks = row['marks'] or '1'
            problems = []
            if row['subject'].lower() not in subjects:
                problems.append(f'unknown subject code "{row["subject"]}"')
            if not row['question']:
                problems.append('question is empty')
            if not all(options):
                problems.append('all four options are needed')
            elif len(set(options)) < 4:
                problems.append('two options are the same')
            if any(len(o) > 500 for o in options):
                problems.append('an option is longer than 500 characters')
            if len(row['chapter']) > 120:
                problems.append('chapter is longer than 120 characters')
            if correct not in ('A', 'B', 'C', 'D'):
                problems.append('correct must be A, B, C or D')
            if marks not in [str(n) for n in range(1, 101)]:
                problems.append('marks must be a whole number from 1 to 100')
            if problems:
                errors.append(f'Line {line}: {"; ".join(problems)}')
            else:
                rows.append((row, options, 'ABCD'.index(correct), int(marks)))
    except csv.Error as error:
        errors.append(f'The file could not be read: {error}')

    if errors:
        raise ImportProblem(errors[:20])
    if not rows:
        raise ImportProblem(['The file has no questions.'])

    added = skipped = 0
    with transaction.atomic():
        for row, options, correct, marks in rows:
            subject = subjects[row['subject'].lower()]
            if Question.objects.filter(subject=subject, text=row['question']).exists():
                skipped += 1
                continue
            question = Question.objects.create(
                subject=subject, chapter=row['chapter'], text=row['question'], marks=marks)
            Option.objects.bulk_create(
                Option(question=question, text=value, is_correct=i == correct)
                for i, value in enumerate(options))
            added += 1
    return added, skipped
