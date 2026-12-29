from datetime import time
from django.conf import settings
from core.models import ExamSchedule, Subject

# Monday is 0
routine = {
    "Physics 1st Paper": "6", "Physics 2nd Paper": "1",
    "Chemistry 1st Paper": "3", "Chemistry 2nd Paper": "5",
    "Biology 1st Paper": "0", "Biology 2nd Paper": "2",
}

for name, day in routine.items():
    ExamSchedule.objects.update_or_create(
        title=name + " Weekly MCQ",
        subject=Subject.objects.get(name=name),
        defaults={"kind": "mcq", "days": day, "opens_time": time(10, 0),
                  "open_hours": 12, "duration_minutes": 25,
                  "question_count": 25, "is_active": True},
    )
    print("Scheduled:", name)
print("Time zone:", settings.TIME_ZONE)
