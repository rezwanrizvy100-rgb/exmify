from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Attempt, Battle, Exam, Student


@api_view(['GET'])
def leaderboard(request):
    students = (Student.objects.filter(is_staff=False, is_active=True)
                .order_by('-xp', 'full_name', 'pk')[:25])
    return Response({
        'entries': [
            {
                'rank': rank,
                'name': student.full_name,
                'xp': student.xp,
                'is_me': student.pk == request.user.pk,
            }
            for rank, student in enumerate(students, 1)
        ],
    })


def _battle_data(battle, student):
    other = battle.opponent if battle.challenger_id == student.pk else battle.challenger
    attempts = {attempt.student_id: attempt for attempt in battle.attempts.all()}
    mine = attempts.get(student.pk)
    theirs = attempts.get(other.pk)
    result = None
    if battle.status == Battle.Status.COMPLETED:
        result = ('draw' if battle.winner_id is None else
                  'win' if battle.winner_id == student.pk else 'loss')
    return {
        'id': battle.pk,
        'exam_id': battle.exam_id,
        'exam_title': battle.exam.title,
        'subject': battle.exam.subject.name,
        'opponent_name': other.full_name,
        'status': battle.status,
        'incoming': battle.opponent_id == student.pk,
        'my_status': mine.status if mine else None,
        'my_score': mine.score if mine else None,
        'opponent_score': theirs.score if theirs else None,
        'result': result,
        'created_at': battle.created_at,
    }


@api_view(['GET', 'POST'])
def battles(request):
    if request.method == 'GET':
        rows = (Battle.objects.filter(Q(challenger=request.user) | Q(opponent=request.user))
                .select_related('challenger', 'opponent', 'exam__subject')
                .prefetch_related('attempts')[:40])
        return Response([_battle_data(battle, request.user) for battle in rows])

    data = request.data if isinstance(request.data, dict) else {}
    opponent_id = str(data.get('opponent_id', '')).strip()
    try:
        exam_id = int(data.get('exam_id'))
    except (TypeError, ValueError):
        return Response({'error': 'Choose a live MCQ exam.'}, status=400)
    opponent = Student.objects.filter(student_id__iexact=opponent_id, is_staff=False).first()
    if opponent is None:
        return Response({'error': 'We could not find that student ID.'}, status=404)
    if opponent.pk == request.user.pk:
        return Response({'error': 'Choose another student for your battle.'}, status=400)

    exam = (Exam.objects.filter(pk=exam_id, is_published=True)
            .filter(Q(created_by=None) | Q(created_by=request.user))
            .select_related('subject').first())
    if exam is None:
        return Response({'error': 'That exam is not available.'}, status=404)
    if exam.paper_type not in (Exam.Paper.BANK, Exam.Paper.MCQ_PAPER) or (
        exam.paper_type == Exam.Paper.MCQ_PAPER and not exam.answer_key
    ):
        return Response({'error': 'Battles are available for scored MCQ exams.'}, status=400)
    now = timezone.now()
    if not exam.opens_at <= now < exam.closes_at:
        return Response({'error': 'Choose an exam that is open right now.'}, status=400)

    players = [request.user.pk, opponent.pk]
    if Attempt.objects.filter(exam=exam, student_id__in=players).exists():
        return Response({'error': 'Both students need to start this exam through the battle.'}, status=409)
    if Battle.objects.filter(
        exam=exam, status__in=[Battle.Status.PENDING, Battle.Status.ACTIVE],
    ).filter(Q(challenger_id__in=players) | Q(opponent_id__in=players)).exists():
        return Response({'error': 'One of these students already has a battle for this exam.'}, status=409)

    battle = Battle.objects.create(challenger=request.user, opponent=opponent, exam=exam)
    battle = (Battle.objects.select_related('challenger', 'opponent', 'exam__subject')
              .prefetch_related('attempts').get(pk=battle.pk))
    return Response(_battle_data(battle, request.user), status=201)


@api_view(['POST'])
def accept_battle(request, battle_id):
    with transaction.atomic():
        battle = get_object_or_404(
            Battle.objects.select_for_update().select_related('exam'),
            pk=battle_id, opponent=request.user,
        )
        if battle.status != Battle.Status.PENDING:
            return Response({'error': 'This battle is no longer waiting for a response.'}, status=409)
        if timezone.now() >= battle.exam.closes_at:
            return Response({'error': 'This exam has already closed.'}, status=409)
        if Attempt.objects.filter(
            exam=battle.exam, student_id__in=[battle.challenger_id, battle.opponent_id],
        ).exists():
            return Response({'error': 'The battle cannot start because one student already attempted this exam.'}, status=409)
        battle.status = Battle.Status.ACTIVE
        battle.save(update_fields=['status'])
    return Response({'accepted': True})


@api_view(['POST'])
def decline_battle(request, battle_id):
    with transaction.atomic():
        battle = get_object_or_404(
            Battle.objects.select_for_update(), pk=battle_id, opponent=request.user,
        )
        if battle.status != Battle.Status.PENDING:
            return Response({'error': 'This battle is no longer waiting for a response.'}, status=409)
        battle.status = Battle.Status.DECLINED
        battle.save(update_fields=['status'])
    return Response({'declined': True})
