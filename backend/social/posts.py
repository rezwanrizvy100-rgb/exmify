"""Community feed: posts with photos, likes and comments."""
import io

from django.core.cache import cache
from django.db.models import BooleanField, Count, Exists, ExpressionWrapper, OuterRef, Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from PIL import Image, ImageOps
from rest_framework.decorators import api_view
from rest_framework.response import Response

from core.models import Student
from core.views import _jpeg

from .models import Comment, Post


def _fail(message, status=400):
    return Response({'error': message}, status=status)


def _field(request):
    return str(request.data.get('text', '')).strip() if isinstance(request.data, dict) else ''


def _too_fast(user):
    key = f'post:{user.pk}'
    cache.add(key, 0, 60 * 60)
    return cache.incr(key) > 30


def _author(person):
    return {'name': person.full_name, 'photo': f'/api/users/{person.pk}/photo/' if person.photo else None}


def _item(row, user):
    return {'id': row.id, 'text': row.text, 'created': row.created, **_author(row.author),
            'can_delete': user.is_staff or row.author_id == user.id}


def _feed(user):
    liked = Post.likes.through.objects.filter(post_id=OuterRef('pk'), student_id=user.pk)
    rows = (Post.objects.select_related('author').prefetch_related('comments__author')
            .defer('image')
            .annotate(has_image=ExpressionWrapper(Q(image__isnull=False), output_field=BooleanField()),
                      like_count=Count('likes'), liked=Exists(liked))
            .order_by('-id')[:30])
    return Response([{
        **_item(p, user), 'likes': p.like_count, 'liked': p.liked,
        'image': f'/api/posts/{p.id}/image/' if p.has_image else None,
        'comments': [_item(c, user) for c in sorted(p.comments.all(), key=lambda c: c.id)],
    } for p in rows])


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
        Post.objects.create(author=request.user, text=text, image=picture)
    return _feed(request.user)


@api_view(['POST'])
def like(request, post_id):
    post = get_object_or_404(Post.objects.defer('image'), pk=post_id)
    if post.likes.filter(pk=request.user.pk).exists():
        post.likes.remove(request.user)
    else:
        post.likes.add(request.user)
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
