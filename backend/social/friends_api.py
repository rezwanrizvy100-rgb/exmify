from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Friendship, StudentGroup

Student = get_user_model()


def error(message, code=400):
    return Response({'error': message}, status=code)


def field(request, name):
    return str(request.data.get(name, '')).strip() if isinstance(request.data, dict) else ''


def overview(me):
    rows = list(Friendship.objects.filter(Q(sender=me) | Q(receiver=me))
                .select_related('sender', 'receiver'))
    others = {r.id: r.receiver if r.sender_id == me.id else r.sender for r in rows}
    groups = {g.student_id: g.group for g in StudentGroup.objects.filter(
        student__in=[me, *others.values()])}
    data = {'group': groups.get(me.id, ''), 'friends': [], 'incoming': [], 'outgoing': []}

    for row in rows:
        other = others[row.id]
        key = 'friends' if row.accepted else 'outgoing' if row.sender_id == me.id else 'incoming'
        data[key].append({'id': row.id, 'name': other.full_name, 'student_id': other.student_id,
                          'group': groups.get(other.id, '')})
    return Response(data)


@api_view(['GET'])
def social(request):
    return overview(request.user)


@api_view(['POST'])
def set_group(request):
    group = field(request, 'group')
    if group not in StudentGroup.Group.values:
        return error('Choose Science, Arts or Commerce.')
    StudentGroup.objects.update_or_create(student=request.user, defaults={'group': group})
    return overview(request.user)


@api_view(['POST'])
def add_friend(request):
    me = request.user
    # Limits guessing of other students' IDs.
    key = f'friend:{me.pk}'
    cache.add(key, 0, 60 * 60)
    if cache.incr(key) > 30:
        return error('Too many requests. Try again in an hour.', 429)

    other = Student.objects.filter(student_id__iexact=field(request, 'student_id'),
                                   is_staff=False, is_active=True).first()
    if other is None:
        return error('No student has that ID.', 404)
    if other == me:
        return error('That is your own ID.')

    pair = Q(sender=me, receiver=other) | Q(sender=other, receiver=me)
    row = Friendship.objects.filter(pair).first()
    if row is None:
        try:
            with transaction.atomic():
                Friendship.objects.create(sender=me, receiver=other)
        except IntegrityError:
            return error('A request already exists. Refresh the page.')
    elif row.accepted:
        return error('You are already friends.')
    elif row.sender_id == me.id:
        return error('Request already sent.')
    else:  # they had already asked you
        row.accepted = True
        row.save(update_fields=['accepted'])
    return overview(me)


@api_view(['POST'])
def accept_friend(request):
    updated = Friendship.objects.filter(
        pk=field(request, 'id') or None, receiver=request.user).update(accepted=True)
    return overview(request.user) if updated else error('Request not found.', 404)


@api_view(['POST'])
def remove_friend(request):
    """Unfriend, decline a request, or cancel one you sent."""
    mine = Q(sender=request.user) | Q(receiver=request.user)
    Friendship.objects.filter(mine, pk=field(request, 'id') or None).delete()
    return overview(request.user)
