from datetime import datetime, timedelta, timezone
from core.models import Exam, Subject, Question

dhaka = timezone(timedelta(hours=6))
routine = [
    ("Physics 1st Paper", 3), ("Physics 2nd Paper", 5),
    ("Chemistry 1st Paper", 7), ("Chemistry 2nd Paper", 9),
    ("Biology 1st Paper", 11), ("Biology 2nd Paper", 13),
]

for name, day in routine:
    subject = Subject.objects.get(name=name)
    opens = datetime(2027, 1, day, 10, 0, tzinfo=dhaka)
    have = Question.objects.filter(subject=subject, kind="mcq").count()
    Exam.objects.update_or_create(
        title=name + " MCQ Test", subject=subject,
        defaults={
            "paper_type": "bank",
            "opens_at": opens,
            "closes_at": opens + timedelta(hours=12),
            "duration_minutes": 25,
            "question_count": 25,
            "is_published": have >= 25,
        },
    )
    print(name, "| MCQs in bank:", have, "| published:", have >= 25)
