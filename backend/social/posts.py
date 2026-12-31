"""Community feed: posts with photos, reactions, comments, AI buddies and the daily Quiz Drop."""
import io
import logging
from collections import Counter

from django.core.cache import cache
from django.db import transaction
from django.db.models import BooleanField, ExpressionWrapper, F, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from PIL import Image, ImageOps
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.models import Option, Student
from core.views import _jpeg

from . import ai
from .models import Challenge, ChallengeAnswer, Comment, Post, PostReaction

KINDS = ('like', 'love', 'haha', 'wow', 'proud')


def _fail(message, status=400):
    return Response({'error': message}, status=status)


def _field(request):
    return str(request.data.get('text', '')).strip() if isinstance(request.data, dict) else ''


def _too_fast(user):
    key = f'post:{user.pk}'
    cache.add(key, 0, 60 * 60)
    return cache.incr(key) > 30


def _item(row, user, can_delete=False):
    person = row.author
    is_ai = person.student_id in ai.BOTS and not person.has_usable_password()
    return {'id': row.id, 'text': row.text, 'created': row.created, 'name': person.full_name,
            'photo': ai.photo_of(person.student_id) if is_ai
            else f'/api/users/{person.pk}/photo/' if person.photo else None,
            'ai': is_ai, 'bot': person.student_id if is_ai else None,
            'can_delete': can_delete or user.is_staff or row.author_id == user.id}


def _quiz(challenge, user):
    answers = list(challenge.answers.all())
    mine = next((a.option_id for a in answers if a.student_id == user.pk), None)
    options = sorted(challenge.question.options.all(), key=lambda o: o.id)
    data = {'options': [{'id': o.id, 'text': o.text} for o in options], 'mine': mine, 'answers': len(answers)}
    if mine:  # the answer is only sent after this student has tried
        votes = Counter(a.option_id for a in answers)
        data['correct'] = next((o.id for o in options if o.is_correct), None)
        data['share'] = {o.id: round(100 * votes[o.id] / len(answers)) for o in options}
    return data


def _feed(user):
    rows = (Post.objects.filter(story=False).select_related('author', 'challenge__question')
            .prefetch_related('comments__author', 'likes', 'reactions',
                              'challenge__answers', 'challenge__question__options')
            .defer('image')
            .annotate(has_image=ExpressionWrapper(Q(image__isnull=False), output_field=BooleanField()))
            .order_by('-id')[:30])
    feed = []
    for post in rows:
        kinds = {r.user_id: r.kind for r in post.reactions.all()}
        people = [p.pk for p in post.likes.all()]
        challenge = getattr(post, 'challenge', None)
        item = _item(post, user)
        item.update({
            'reactions': dict(Counter(kinds.get(pk, 'like') for pk in people)),
            'mine': kinds.get(user.pk, 'like') if user.pk in people else None,
            'image': f'/api/posts/{post.id}/image/' if post.has_image else None,
            'thinking': cache.get(f'thinking:{post.id}'),
            'quiz': _quiz(challenge, user) if challenge else None,
        })
        item['comments'] = []
        for comment in sorted(post.comments.all(), key=lambda c: c.id):
            data = _item(comment, user)
            if data['ai'] and post.author_id == user.id:
                data['can_delete'] = True  # you may remove an AI reply on your own post
            item['comments'].append(data)
        feed.append(item)
    return Response(feed)


def _picture(file):
    """Shrink and re-save, which also drops location data. Returns None if it is not a photo."""
    try:
        image = Image.open(file)
        if image.width * image.height > 40_000_000:
            return None
        image = ImageOps.exif_transpose(image).convert('RGB')
        image.thumbnail((1280, 1280))
    except (OSError, ValueError, Image.DecompressionBombError):
        return None
    output = io.BytesIO()
    image.save(output, 'JPEG', quality=80)
    return output.getvalue()


@api_view(['GET', 'POST'])
def posts(request):
    if request.method == 'POST':
        text = _field(request)
        file = request.FILES.get('photo')
        if len(text) > 1000 or not (text or file):
            return _fail('Write something (up to 1000 characters) or add a photo.')
        if _too_fast(request.user):
            return _fail('You are posting too fast. Try again later.', 429)
        picture = None
        if file:
            if file.size > 8 * 1024 * 1024:
                return _fail('Choose a photo smaller than 8 MB.')
            picture = _picture(file)
            if picture is None:
                return _fail('That file is not a supported photo. Use JPG or PNG.')
        post = Post.objects.create(author=request.user, text=text, image=picture)
        ai.maybe_reply(post, request.user, text)
    else:
        try:
            ai.ensure_challenge()
        except Exception as error:
            logging.getLogger('django.request').error('Quiz Drop failed: %s', error)
        try:
            ai.live_round()
        except Exception as error:
            logging.getLogger('django.request').error('AI round failed: %s', error)
    return _feed(request.user)


@api_view(['POST'])
def react(request, post_id):
    post = get_object_or_404(Post.objects.defer('image'), pk=post_id)
    kind = request.data.get('kind') if isinstance(request.data, dict) else None
    if kind is not None and kind not in KINDS:
        return _fail('Unknown reaction.')
    mine = PostReaction.objects.filter(post=post, user=request.user).first()
    reacted = post.likes.filter(pk=request.user.pk).exists()
    current = (mine.kind if mine else 'like') if reacted else None
    if kind is None or kind == current:  # tapping again takes it back
        if reacted and kind in (None, current):
            post.likes.remove(request.user)
            PostReaction.objects.filter(post=post, user=request.user).delete()
        elif not reacted:
            post.likes.add(request.user)
    else:
        post.likes.add(request.user)
        PostReaction.objects.update_or_create(post=post, user=request.user, defaults={'kind': kind})
    return _feed(request.user)


@api_view(['POST'])
def answer(request, post_id):
    challenge = get_object_or_404(Challenge, post_id=post_id)
    option = request.data.get('option') if isinstance(request.data, dict) else None
    if not isinstance(option, int):
        return _fail('Choose an answer.')
    chosen = get_object_or_404(Option, pk=option, question_id=challenge.question_id)
    with transaction.atomic():
        _, first = ChallengeAnswer.objects.get_or_create(
            challenge=challenge, student=request.user, defaults={'option': chosen})
        if first and chosen.is_correct:
            Student.objects.filter(pk=request.user.pk).update(xp=F('xp') + 2)
    return _feed(request.user)


@api_view(['GET'])
def post_image(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if not post.image:
        raise Http404
    return _jpeg(post.image)


@api_view(['GET'])
def user_photo(request, user_id):
    person = get_object_or_404(Student, pk=user_id)
    if not person.photo:
        raise Http404
    return _jpeg(person.photo)


@api_view(['POST'])
def add_comment(request, post_id):
    post = get_object_or_404(Post.objects.defer('image'), pk=post_id)
    text = _field(request)
    if not 1 <= len(text) <= 500:
        return _fail('Write 1 to 500 characters.')
    if _too_fast(request.user):
        return _fail('You are posting too fast. Try again later.', 429)
    Comment.objects.create(post=post, author=request.user, text=text)
    ai.maybe_reply(post, request.user, text, is_comment=True)
    return _feed(request.user)


@api_view(['POST'])
def delete_post(request, post_id):
    owner = {} if request.user.is_staff else {'author': request.user}
    get_object_or_404(Post, pk=post_id, **owner).delete()
    return _feed(request.user)


@api_view(['POST'])
def delete_comment(request, comment_id):
    comment = get_object_or_404(Comment.objects.select_related('author', 'post'), pk=comment_id)
    mine = comment.author_id == request.user.pk
    ai_on_my_post = comment.author.student_id in ai.BOTS and comment.post.author_id == request.user.pk
    if not (request.user.is_staff or mine or ai_on_my_post):
        raise Http404
    comment.delete()
    return _feed(request.user)


@api_view(['GET'])
def buddy_profile(request, student_id):
    """The public profile of an AI buddy. Students have no page like this."""
    if student_id not in ai.BOTS:
        raise Http404
    account = ai.bot(student_id)
    rows = (Post.objects.filter(author=account).defer('image')
            .annotate(has_image=ExpressionWrapper(Q(image__isnull=False), output_field=BooleanField()))
            .order_by('-id'))
    return Response({
        'id': student_id, 'name': account.full_name, 'about': ai.ABOUT[student_id],
        'photo': ai.photo_of(student_id), 'posts': rows.count(),
        'comments': Comment.objects.filter(author=account).count(),
        'recent': [{'text': p.text, 'created': p.created,
                    'image': f'/api/posts/{p.id}/image/' if p.has_image else None} for p in rows[:10]],
    })
