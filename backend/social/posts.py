"""Community posts and comments."""
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Comment, Post


def _text(request, limit):
    """Returns (text, None) or (None, error response)."""
    value = str(request.data.get('text', '')).strip() if isinstance(request.data, dict) else ''
    if not 1 <= len(value) <= limit:
        return None, Response({'error': f'Write 1 to {limit} characters.'}, status=400)
    key = f'post:{request.user.pk}'
    cache.add(key, 0, 60 * 60)
    if cache.incr(key) > 30:
        return None, Response({'error': 'You are posting too fast. Try again later.'}, status=429)
    return value, None


def _item(row, user):
    return {'id': row.id, 'name': row.author.full_name, 'text': row.text, 'created': row.created,
            'can_delete': user.is_staff or row.author_id == user.id}


def _feed(user):
    rows = Post.objects.select_related('author').prefetch_related('comments__author').order_by('-id')[:50]
    return Response([{**_item(p, user), 'comments': [
        _item(c, user) for c in sorted(p.comments.all(), key=lambda c: c.id)]} for p in rows])


@api_view(['GET', 'POST'])
def posts(request):
    if request.method == 'POST':
        text, problem = _text(request, 1000)
        if problem:
            return problem
        Post.objects.create(author=request.user, text=text)
    return _feed(request.user)


@api_view(['POST'])
def add_comment(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    text, problem = _text(request, 500)
    if problem:
        return problem
    Comment.objects.create(post=post, author=request.user, text=text)
    return _feed(request.user)


def _delete(model, request, pk):
    owner = {} if request.user.is_staff else {'author': request.user}
    get_object_or_404(model, pk=pk, **owner).delete()
    return _feed(request.user)


@api_view(['POST'])
def delete_post(request, post_id):
    return _delete(Post, request, post_id)


@api_view(['POST'])
def delete_comment(request, comment_id):
    return _delete(Comment, request, comment_id)
