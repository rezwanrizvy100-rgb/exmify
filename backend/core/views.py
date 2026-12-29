import io
import json
import re

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_http_methods
from django.views.static import serve
from PIL import Image, ImageOps
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import exam_service as service
from . import papers, scheduling
from .models import AnswerPhoto, Attempt, Battle, Exam, PaperPage, Student


GROUP_SUBJECTS = {
    'science': ('Physics', 'Chemistry', 'Biology', 'Higher Math'),
    'commerce': ('Accounting', 'Business Organisation', 'Finance', 'Production Management'),
    'arts': ('Civics', 'Logic', 'Sociology', 'Social Work', 'Islamic', 'History', 'Geography', 'Psychology'),
}


def hidden_for(student, subject):
    if student.is_staff or not student.group:
        return False
    return any(subject.startswith(names) for group, names in GROUP_SUBJECTS.items() if group != student.group)


def visible_exams(user):
    return Exam.objects.select_related('subject').filter(Q(created_by=None) | Q(created_by=user))


@api_view(['GET'])
def exam_list(request):
    service.finalize_expired(request.user)
    scheduling.make_due_exams()
    now = timezone.now()
    attempts = {a.exam_id: a for a in Attempt.objects.filter(student=request.user)}
    data = []

    for exam in Exam.objects.filter(is_published=True).select_related('subject'):
        if exam.created_by_id not in (None, request.user.id):
            continue
        if now < exam.opens_at:
            status = 'upcoming'
        elif now < exam.closes_at:
            status = 'live'
        else:
            status = 'previous'

        attempt = attempts.get(exam.id)
        graded = attempt and attempt.status == Attempt.Status.GRADED
        data.append({
            'id': exam.id,
            'title': exam.title,
            'subject': exam.subject.name,
            'opens': exam.opens_at,
            'closes': exam.closes_at,
            'minutes': exam.duration_minutes,
            'paper_type': exam.paper_type,
            'status': status,
            'attempted': attempt is not None,
            'in_progress': attempt is not None and attempt.status == Attempt.Status.IN_PROGRESS,
            'score': attempt.score if graded else None,
            'solution_ready': bool(attempt) and exam.pages.filter(is_answer=True).exists() and service.can_see_solution(attempt),
        })

    return Response(data)


# A plain Django view, so CSRF protection also applies before the user is logged in.
@ensure_csrf_cookie
@require_http_methods(['GET', 'POST'])
def login_view(request):
    if request.method == 'GET':
        return JsonResponse({})  # only sets the CSRF cookie

    try:
        data = json.loads(request.body)
        student_id = str(data['student_id']).strip()
        password = str(data['password'])
    except (ValueError, KeyError, TypeError):
        return JsonResponse({'error': 'Enter your Student ID and password.'}, status=400)

    # Slow down password guessing: per student from one address, and per student overall.
    keys = (f'login:{student_id.lower()}:{_client_ip(request)}'[:200], f'login:{student_id.lower()}'[:200])
    if cache.get(keys[0], 0) >= 10 or cache.get(keys[1], 0) >= 50:
        return JsonResponse({'error': 'Too many tries. Wait 15 minutes.'}, status=429)

    student = authenticate(request, username=student_id, password=password)
    if student is None:
        for key in keys:
            _count(key, 15 * 60)
        return JsonResponse({'error': 'Wrong Student ID or password.'}, status=400)
    cache.delete(keys[0])

    login(request, student)
    return JsonResponse({'name': student.full_name})


def error_response(error):
    return Response({'error': error.message}, status=error.status)


def landing(request):
    """Send signed-in students to their dashboard before serving the landing page."""
    if request.user.is_authenticated:
        return redirect('/dashboard.html')
    return serve(request, path='index.html', document_root=settings.BASE_DIR.parent)


@api_view(['GET'])
def exam_detail(request, exam_id):
    """Everything the "Start Exam?" screen needs. Starts nothing."""
    exam = get_object_or_404(visible_exams(request.user), pk=exam_id, is_published=True)
    service.finalize_expired(request.user)
    attempt = Attempt.objects.filter(student=request.user, exam=exam).first()
    now = timezone.now()
    return Response({
        'id': exam.id,
        'title': exam.title,
        'subject': exam.subject.name,
        'minutes': exam.duration_minutes,
        'question_count': exam.question_count,
        'paper_type': exam.paper_type,
        'opens': exam.opens_at,
        'closes': exam.closes_at,
        'status': 'upcoming' if now < exam.opens_at else 'live' if now < exam.closes_at else 'previous',
        'opens_in_seconds': max(0, int((exam.opens_at - now).total_seconds())),
        'closes_in_seconds': max(0, int((exam.closes_at - now).total_seconds())),
        'attempt': None if attempt is None else {'id': attempt.id, 'status': attempt.status},
    })


@api_view(['POST'])
def exam_start(request, exam_id):
    exam = get_object_or_404(visible_exams(request.user), pk=exam_id, is_published=True)
    try:
        battle = None
        battle_id = request.data.get('battle_id') if isinstance(request.data, dict) else None
        if battle_id is not None:
            try:
                battle_id = int(battle_id)
            except (TypeError, ValueError):
                return Response({'error': 'This battle is not available.'}, status=404)
            battle = Battle.objects.filter(pk=battle_id).first()
            if battle is None or exam.id != battle.exam_id or request.user.id not in (
                battle.challenger_id, battle.opponent_id,
            ):
                return Response({'error': 'This battle is not available.'}, status=404)
            if battle.status != Battle.Status.ACTIVE:
                return Response({'error': 'Wait for the battle to be accepted before starting.'}, status=409)
        attempt = service.start_attempt(request.user, exam, battle=battle)
        with transaction.atomic():
            attempt = service.lock_attempt(request.user, attempt.id)
            if service.is_expired(attempt):
                service.finalize(attempt)
            return Response(service.attempt_payload(attempt))
    except service.ExamError as error:
        return error_response(error)


@api_view(['GET'])
def attempt_detail(request, attempt_id):
    try:
        with transaction.atomic():
            attempt = service.lock_attempt(request.user, attempt_id)
            if service.is_expired(attempt):
                service.finalize(attempt)
            return Response(service.attempt_payload(attempt))
    except service.ExamError as error:
        return error_response(error)


@api_view(['POST'])
def attempt_answers(request, attempt_id):
    """Autosave."""
    try:
        with transaction.atomic():
            attempt = service.lock_attempt(request.user, attempt_id)
            if service.is_expired(attempt):
                service.finalize(attempt)
            if not service.is_open(attempt):
                return Response(service.attempt_payload(attempt), status=409)
            service.save_answers(attempt, _answers_from(request))
            return Response({'remaining_seconds': service.remaining_seconds(attempt)})
    except service.ExamError as error:
        return error_response(error)


@api_view(['POST'])
def attempt_submit(request, attempt_id):
    """Submit once. Repeating the request returns the same result."""
    try:
        with transaction.atomic():
            attempt = service.lock_attempt(request.user, attempt_id)
            if service.is_open(attempt):
                # Answers that arrive after the deadline are ignored.
                if not service.is_expired(attempt):
                    service.save_answers(attempt, _answers_from(request))
                service.finalize(attempt)
            return Response(service.attempt_payload(attempt))
    except service.ExamError as error:
        return error_response(error)


def _answers_from(request):
    if not isinstance(request.data, dict):
        raise service.ExamError('Invalid answers.')
    return request.data.get('answers', {})


# Open sign-up. A plain view, like login, so CSRF protection applies.
@require_http_methods(['POST'])
def register_view(request):
    def fail(message):
        return JsonResponse({'error': message}, status=400)

    try:
        data = json.loads(request.body)
        full_name = ' '.join(str(data['full_name']).split())
        student_id = str(data['student_id']).strip()
        password = str(data['password'])
    except (ValueError, KeyError, TypeError):
        return fail('Fill in all the fields.')

    if not 2 <= len(full_name) <= 120:
        return fail('Enter your full name.')
    if not re.fullmatch(r'[A-Za-z0-9_-]{3,20}', student_id):
        return fail('Student ID must be 3 to 20 letters, numbers, - or _.')
    if Student.objects.filter(student_id__iexact=student_id).exists():
        return fail('That Student ID is already taken.')
    try:
        validate_password(password, Student(student_id=student_id, full_name=full_name))
    except ValidationError as error:
        return fail(' '.join(error.messages))

    # Many students can share one mobile network address, so this is generous.
    key = f'register:{_client_ip(request)}'[:200]
    if cache.get(key, 0) >= 20:
        return JsonResponse({'error': 'Too many new accounts from this network. Try later.'}, status=429)

    try:
        with transaction.atomic():
            student = Student.objects.create_user(student_id, password, full_name=full_name)
    except IntegrityError:
        return fail('That Student ID is already taken.')

    _count(key, 60 * 60)
    login(request, student)
    return JsonResponse({'name': student.full_name}, status=201)


def _client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    return forwarded.split(',')[0].strip() or request.META.get('REMOTE_ADDR', '')


def _count(key, seconds):
    cache.add(key, 0, seconds)
    cache.incr(key)


# ---------- uploaded papers and CQ photos ----------

MAX_PHOTOS = 30


def _jpeg(data):
    kind = 'image/svg+xml' if bytes(data).startswith(b'<svg') else 'image/jpeg'
    response = HttpResponse(bytes(data), content_type=kind)
    response['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'"
    response['Cache-Control'] = 'private, max-age=3600'
    return response


@api_view(['GET'])
def paper_page(request, page_id):
    """A paper stays hidden until the student has started that exam."""
    page = get_object_or_404(PaperPage, pk=page_id)
    if not request.user.is_staff:
        attempt = get_object_or_404(Attempt, exam_id=page.exam_id, student=request.user)
        if page.is_answer and not service.can_see_solution(attempt):
            raise Http404
    return _jpeg(page.image)


@api_view(['GET'])
def photo_detail(request, photo_id):
    owner = {} if request.user.is_staff else {'attempt__student': request.user}
    return _jpeg(get_object_or_404(AnswerPhoto, pk=photo_id, **owner).image)


def _open_cq_attempt(request, attempt_id):
    """Lock the attempt. Returns it, plus a response if it can no longer change."""
    attempt = service.lock_attempt(request.user, attempt_id)
    if service.is_expired(attempt):
        service.finalize(attempt)
    if not service.is_open(attempt):
        return attempt, Response(service.attempt_payload(attempt), status=409)
    if attempt.exam.paper_type != Exam.Paper.CQ_PAPER:
        raise service.ExamError('This exam does not take photos.')
    return attempt, None


@api_view(['POST'])
def photo_upload(request, attempt_id):
    file = request.FILES.get('photo')
    if file is None or file.size > 8 * 1024 * 1024:
        return Response({'error': 'Choose a photo smaller than 8 MB.'}, status=400)
    try:
        with transaction.atomic():
            attempt, closed = _open_cq_attempt(request, attempt_id)
            if closed:
                return closed
            if attempt.photos.count() >= MAX_PHOTOS:
                raise service.ExamError(f'You can upload at most {MAX_PHOTOS} pages.')
            photo = AnswerPhoto.objects.create(attempt=attempt, image=papers.image_to_jpeg(file.read()))
            return Response({'id': photo.id, 'url': f'/api/photos/{photo.id}/'}, status=201)
    except papers.BadFile as error:
        return Response({'error': str(error)}, status=400)
    except service.ExamError as error:
        return error_response(error)


@api_view(['POST'])
def photo_delete(request, attempt_id, photo_id):
    try:
        with transaction.atomic():
            attempt, closed = _open_cq_attempt(request, attempt_id)
            if closed:
                return closed
            attempt.photos.filter(pk=photo_id).delete()
            return Response({'deleted': photo_id})
    except service.ExamError as error:
        return error_response(error)


# ---------- profile ----------

def _profile(student):
    return {
        'full_name': student.full_name,
        'student_id': student.student_id,
        'xp': student.xp,
        'batch': student.batch,
        'group': student.group,
        'gender': student.gender,
        'college': student.college,
        'bio': student.bio,
        'has_photo': bool(student.photo),
        'joined': student.date_joined,
        'exams_taken': Attempt.objects.filter(student=student)
                       .exclude(status=Attempt.Status.IN_PROGRESS).count(),
    }


@api_view(['GET', 'POST'])
def profile(request):
    """Students may change their name and group. The Student ID and batch are fixed."""
    service.finalize_expired(request.user)
    if request.method == 'POST':
        name = request.data.get('full_name') if isinstance(request.data, dict) else None
        name = ' '.join(str(name or '').split())
        if not 2 <= len(name) <= 120:
            return Response({'error': 'Enter your full name.'}, status=400)
        group = request.data.get('group', request.user.group)
        if group not in ['', *Student.Group.values]:
            return Response({'error': 'Choose Science, Arts or Commerce.'}, status=400)
        gender = str(request.data.get('gender', request.user.gender))
        if gender not in ['', 'male', 'female', 'private']:
            return Response({'error': 'Choose a gender from the list.'}, status=400)
        college = ' '.join(str(request.data.get('college', request.user.college)).split())
        bio = str(request.data.get('bio', request.user.bio)).strip()
        if len(college) > 120 or len(bio) > 200:
            return Response({'error': 'College or bio is too long.'}, status=400)
        request.user.gender, request.user.college, request.user.bio = gender, college, bio
        request.user.full_name = name
        request.user.group = group
        request.user.save(update_fields=['full_name', 'group', 'gender', 'college', 'bio'])
    return Response(_profile(request.user))


@api_view(['POST'])
def change_password(request):
    data = request.data if isinstance(request.data, dict) else {}
    current, new = str(data.get('current', '')), str(data.get('new', ''))
    key = f'password:{request.user.pk}'
    if cache.get(key, 0) >= 10:
        return Response({'error': 'Too many tries. Wait 15 minutes.'}, status=429)
    if not request.user.check_password(current):
        _count(key, 15 * 60)
        return Response({'error': 'Your current password is wrong.'}, status=400)
    try:
        validate_password(new, request.user)
    except ValidationError as error:
        return Response({'error': ' '.join(error.messages)}, status=400)
    request.user.set_password(new)
    request.user.save(update_fields=['password'])
    update_session_auth_hash(request._request, request.user)  # stay logged in here
    cache.delete(key)
    return Response({'changed': True})


@api_view(['POST'])
def logout_view(request):
    logout(request._request)
    return Response({'logged_out': True})


@api_view(['GET', 'POST'])
def profile_photo(request):
    """A student's own picture. It is cropped square and stripped of location data."""
    student = request.user
    if request.method == 'GET':
        if not student.photo:
            raise Http404
        response = _jpeg(student.photo)
        response['Cache-Control'] = 'private, no-cache'
        return response

    file = request.FILES.get('photo')
    if file is None or file.size > 8 * 1024 * 1024:
        return Response({'error': 'Choose a photo smaller than 8 MB.'}, status=400)
    try:
        image = Image.open(file)
        if image.width * image.height > 40_000_000:
            raise ValueError('too large')
        image = ImageOps.fit(ImageOps.exif_transpose(image).convert('RGB'), (256, 256))
    except (OSError, ValueError, Image.DecompressionBombError):
        return Response({'error': 'That file is not a supported photo. Use JPG or PNG.'}, status=400)
    output = io.BytesIO()
    image.save(output, 'JPEG', quality=85)
    student.photo = output.getvalue()
    student.save(update_fields=['photo'])
    return Response(_profile(student))


@api_view(['POST'])
def profile_photo_delete(request):
    request.user.photo = None
    request.user.save(update_fields=['photo'])
    return Response(_profile(request.user))
