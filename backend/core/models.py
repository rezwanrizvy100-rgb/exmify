from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import F, Q


class StudentManager(BaseUserManager):
    def create_user(self, student_id, password=None, **extra):
        if not student_id:
            raise ValueError('Student ID is required')
        user = self.model(student_id=student_id, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, student_id, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True)
        return self.create_user(student_id, password, **extra)


class Student(AbstractUser):
    """Every account. Staff accounts have is_staff=True."""
    username = first_name = last_name = None
    student_id = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=120)
    batch = models.PositiveSmallIntegerField(default=2028)

    class Group(models.TextChoices):
        SCIENCE = 'science', 'Science'
        ARTS = 'arts', 'Arts'
        COMMERCE = 'commerce', 'Commerce'

    group = models.CharField(max_length=10, choices=Group.choices, blank=True)
    gender = models.CharField(max_length=10, blank=True, choices=[
        ('male', 'Male'), ('female', 'Female'), ('private', 'Prefer not to say')])
    college = models.CharField(max_length=120, blank=True)
    bio = models.CharField(max_length=200, blank=True)
    xp = models.PositiveIntegerField(default=0)
    photo = models.BinaryField(null=True, blank=True)  # small JPEG profile picture

    USERNAME_FIELD = 'student_id'
    REQUIRED_FIELDS = ['full_name']
    objects = StudentManager()

    def __str__(self):
        return f'{self.student_id} - {self.full_name}'


class Subject(models.Model):
    code = models.SlugField(unique=True)  # e.g. physics-1
    name = models.CharField(max_length=80)

    def __str__(self):
        return self.name


class Question(models.Model):
    class Kind(models.TextChoices):
        MCQ = 'mcq', 'MCQ'
        WRITTEN = 'written', 'Written'

    subject = models.ForeignKey(Subject, on_delete=models.PROTECT)
    chapter = models.CharField(max_length=120, blank=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.MCQ)
    text = models.TextField()
    marks = models.PositiveSmallIntegerField(default=1)

    def __str__(self):
        return self.text[:70]


class Option(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='options')
    text = models.CharField(max_length=500)
    is_correct = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=['question'], condition=Q(is_correct=True), name='one_correct_option')]

    def __str__(self):
        return self.text


class Exam(models.Model):
    class Paper(models.TextChoices):
        BANK = 'bank', 'Random MCQs from the question bank'
        MCQ_PAPER = 'mcq_paper', 'Uploaded paper: MCQ'
        CQ_PAPER = 'cq_paper', 'Uploaded paper: CQ (written)'

    paper_type = models.CharField(max_length=10, choices=Paper.choices, default=Paper.BANK)
    answer_key = models.CharField(max_length=200, blank=True)  # e.g. ABDCA, MCQ paper only
    total_marks = models.PositiveSmallIntegerField(default=0, blank=True)  # CQ paper only
    title = models.CharField(max_length=160)
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT)
    opens_at = models.DateTimeField()
    closes_at = models.DateTimeField()
    duration_minutes = models.PositiveSmallIntegerField()
    question_count = models.PositiveSmallIntegerField()
    question_pool = models.ManyToManyField(Question, blank=True)
    is_published = models.BooleanField(default=False)
    # Empty for teacher exams. Set when a student makes a practice exam.
    created_by = models.ForeignKey(Student, on_delete=models.CASCADE, null=True, blank=True)

    class Meta:
        ordering = ['opens_at']
        constraints = [
            models.CheckConstraint(condition=Q(closes_at__gt=F('opens_at')), name='exam_window_valid'),
            models.CheckConstraint(condition=Q(duration_minutes__gt=0), name='exam_duration_positive'),
        ]

    def __str__(self):
        return self.title


class Battle(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACTIVE = 'active', 'Active'
        COMPLETED = 'completed', 'Completed'
        DECLINED = 'declined', 'Declined'

    challenger = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='battles_started')
    opponent = models.ForeignKey(Student, on_delete=models.CASCADE, related_name='battles_received')
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='battles')
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    winner = models.ForeignKey(Student, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='battles_won')
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.challenger} vs {self.opponent} — {self.exam}'


class Attempt(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = 'in_progress'
        SUBMITTED = 'submitted'
        GRADED = 'graded'

    student = models.ForeignKey(Student, on_delete=models.PROTECT)
    exam = models.ForeignKey(Exam, on_delete=models.PROTECT)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.IN_PROGRESS)
    started_at = models.DateTimeField(auto_now_add=True)
    deadline = models.DateTimeField()  # set by the server, never by the browser
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    xp_earned = models.PositiveSmallIntegerField(default=0)
    battle = models.ForeignKey(Battle, on_delete=models.SET_NULL, null=True, blank=True,
                               related_name='attempts')
    sheet = models.JSONField(default=dict, blank=True)  # MCQ paper answers: {"1": 0..3}

    class Meta:
        constraints = [models.UniqueConstraint(fields=['student', 'exam'], name='one_attempt_per_exam')]


class Answer(models.Model):
    """One row per question on a student's randomized paper, created at start."""
    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name='answers')
    question = models.ForeignKey(Question, on_delete=models.PROTECT)
    position = models.PositiveSmallIntegerField()
    selected_option = models.ForeignKey(Option, on_delete=models.PROTECT, null=True, blank=True)
    written_text = models.TextField(blank=True)
    marks_awarded = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    saved_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['position']
        constraints = [
            models.UniqueConstraint(fields=['attempt', 'question'], name='question_once_per_paper'),
            models.UniqueConstraint(fields=['attempt', 'position'], name='position_once_per_paper'),
        ]


class PaperPage(models.Model):
    """One page of an uploaded question paper. Kept in the database because free hosts delete files."""
    exam = models.ForeignKey(Exam, on_delete=models.CASCADE, related_name='pages')
    position = models.PositiveSmallIntegerField()
    image = models.BinaryField()
    is_answer = models.BooleanField(default=False)  # model answers, hidden until the exam closes

    class Meta:
        ordering = ['position']


class AnswerPhoto(models.Model):
    """A photo of a student's handwritten CQ answer."""
    attempt = models.ForeignKey(Attempt, on_delete=models.CASCADE, related_name='photos')
    image = models.BinaryField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['id']


class ExamSchedule(models.Model):
    """A repeating MCQ test. Exams are made from it when a student or teacher opens the site."""
    title = models.CharField(max_length=140)
    kind = models.CharField(max_length=3, choices=[('mcq', 'MCQ'), ('cq', 'CQ (written)')], default='mcq')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE)
    chapter = models.CharField(max_length=120, blank=True)
    days = models.CharField(max_length=20)  # weekday numbers, Monday is 0, e.g. "4,6"
    opens_time = models.TimeField()
    open_hours = models.PositiveSmallIntegerField(default=24)
    duration_minutes = models.PositiveSmallIntegerField()
    question_count = models.PositiveSmallIntegerField()
    is_active = models.BooleanField(default=True)
    last_opens = models.DateTimeField(null=True, blank=True, editable=False)

    def __str__(self):
        return self.title


class PushSubscription(models.Model):
    """One device that asked for recall notifications."""
    user = models.ForeignKey(Student, on_delete=models.CASCADE)
    endpoint = models.CharField(max_length=700, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=100)
    dates = models.JSONField(default=list)  # next review day of each topic
    last_sent = models.DateField(null=True, blank=True)
