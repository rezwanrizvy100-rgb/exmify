"""Stories: a photo or a short line that everyone can see for one day."""
from datetime import timedelta

from django.db.models import BooleanField, ExpressionWrapper, Q
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Post
from .posts import _fail, _field, _item, _picture, _too_fast

LIFE = timedelta(hours=24)


def _stories(user):
    Post.objects.filter(story=True, created__lt=timezone.now() - LIFE).delete()  # keeps the database small
    rows = (Post.objects.filter(story=True).select_related('author').defer('image')
            .annotate(has_image=ExpressionWrapper(Q(image__isnull=False), output_field=BooleanField()))
            .order_by('id'))
    people = {}
    for story in rows:
        item = _item(story, user)
        person = people.setdefault(story.author_id, {
            'name': item['name'], 'photo': item['photo'], 'mine': story.author_id == user.pk,
            'latest': story.id, 'items': []})
        person['latest'] = story.id
        person['items'].append({
            'id': item['id'], 'text': item['text'], 'created': item['created'], 'can_delete': item['can_delete'],
            'image': f'/api/posts/{story.id}/image/' if story.has_image else None})
    # My own first, then whoever posted most recently.
    return Response(sorted(people.values(), key=lambda p: (not p['mine'], -p['latest'])))


@api_view(['GET', 'POST'])
def stories(request):
    if request.method == 'POST':
        text = _field(request)
        file = request.FILES.get('photo')
        if len(text) > 200 or not (text or file):
            return _fail('Add a photo or a short line (up to 200 characters).')
        if _too_fast(request.user):
            return _fail('You are posting too fast. Try again later.', 429)
        picture = None
        if file:
            if file.size > 8 * 1024 * 1024:
                return _fail('Choose a photo smaller than 8 MB.')
            picture = _picture(file)
            if picture is None:
                return _fail('That file is not a supported photo. Use JPG or PNG.')
        Post.objects.create(author=request.user, text=text, image=picture, story=True)
    return _stories(request.user)
