"""Social-feed Community page. Put in E:\\EXMIFY\\backend and run: python upgrade_community.py"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
SITE = BACKEND.parent

POSTS_PY = '''"""Community feed: posts with photos, likes and comments."""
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
'''

HTML = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Community | EXMIFY</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="css/variables.css">
<link rel="stylesheet" href="css/global.css">
<link rel="stylesheet" href="css/components.css">
<style>
  body { background: var(--soft); }
  .navbar { background: #fff; }
  .layout { display: grid; grid-template-columns: minmax(0, 620px) 300px; gap: 20px; justify-content: center; padding: 20px 12px; align-items: start; }
  @media (max-width: 960px) { .layout { grid-template-columns: minmax(0, 620px); } .side { order: -1; } }
  .box { background: #fff; border: 1px solid var(--border); border-radius: 12px; padding: 14px; margin-bottom: 14px; }
  .head, .row, .actions-bar, .comment { display: flex; gap: 10px; align-items: center; }
  .row { flex-wrap: wrap; margin: 8px 0; }
  .avatar-s { width: 40px; height: 40px; border-radius: 50%; object-fit: cover; flex: none; }
  .field { flex: 1; min-width: 0; width: 100%; padding: 10px 14px; border: 1px solid var(--border); border-radius: 20px; background: var(--soft); font: inherit; }
  .text { white-space: pre-wrap; overflow-wrap: anywhere; margin: 10px 0; }
  .photo { display: block; width: 100%; border-radius: 8px; margin: 8px 0; }
  .muted { color: var(--muted); font-size: 13px; }
  .actions-bar { border-top: 1px solid var(--border); border-bottom: 1px solid var(--border); margin: 8px 0; }
  .act { flex: 1; background: none; border: 0; padding: 9px; font: inherit; font-weight: 600; color: var(--muted); cursor: pointer; }
  .act[aria-pressed="true"] { color: #1677ff; }
  .comment { align-items: flex-start; margin: 10px 0; }
  .bubble { background: var(--soft); border-radius: 16px; padding: 8px 12px; min-width: 0; }
  .bubble .text { margin: 2px 0 0; }
  .link { background: none; border: 0; color: var(--muted); cursor: pointer; font-size: 13px; }
  .push { margin-left: auto; }
</style>
</head>
<body>
<header class="navbar"><div class="nav-inner">
  <a href="index.html" class="logo">EXMIFY</a>
  <div class="nav-right"><a class="profile-link" href="dashboard.html">Dashboard</a> <a class="profile-link" href="profile.html">Profile</a></div>
</div></header>
<main class="layout">
  <section>
    <p id="message" role="status"></p>
    <form id="postForm" class="box">
      <div class="head"><img id="me" class="avatar-s" src="assets/images/default-avatar.svg" alt="">
        <textarea class="field" name="text" rows="2" maxlength="1000" placeholder="What is on your mind?"></textarea></div>
      <div class="row">
        <label>Photo <input type="file" name="photo" accept="image/jpeg,image/png"></label>
        <button class="btn btn-primary push" type="submit">Post</button>
      </div>
    </form>
    <div id="feed" aria-live="polite"></div>
  </section>
  <aside class="side box">
    <h2>Friends</h2>
    <form id="friendForm" class="row">
      <input class="field" name="student_id" placeholder="Student ID" required>
      <button class="btn" type="submit">Add</button>
    </form>
    <div id="friends"></div>
  </aside>
</main>
<script type="module" src="js/community.js"></script>
</body>
</html>
'''

JS = '''import { api } from './api.js';

const $ = (id) => document.getElementById(id);
const DEFAULT = 'assets/images/default-avatar.svg';

// textContent only, so nothing a student types can run as code.
function make(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

async function run(work) {
  $('message').textContent = '';
  try {
    await work();
  } catch (error) {
    if (error.signedOut) return location.replace('login.html');
    $('message').textContent = error.message;
  }
}

async function upload(url, body) {
  const token = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? '';
  const response = await fetch(url, { method: 'POST', body, headers: { 'X-CSRFToken': token } });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || 'Could not post. Log in again and retry.');
  return data;
}

const button = (label, action, className = 'link') =>
  make('button', { type: 'button', className, textContent: label, onclick: () => run(action) });

const avatar = (src) => make('img', { className: 'avatar-s', src: src || DEFAULT, alt: '' });

function ago(value) {
  const minutes = Math.floor((Date.now() - new Date(value)) / 60000);
  if (minutes < 1) return 'Just now';
  if (minutes < 60) return `${minutes} min`;
  if (minutes < 1440) return `${Math.floor(minutes / 60)} h`;
  return new Date(value).toLocaleDateString('en-GB', { timeZone: 'Asia/Dhaka', day: 'numeric', month: 'short' });
}

const remove = (url) => async () => {
  if (confirm('Delete this?')) drawFeed(await api(url, {}));
};

function comment(item) {
  const bubble = make('div', { className: 'bubble' },
    make('strong', { textContent: item.name }),
    make('p', { className: 'text', textContent: item.text }));
  const below = make('div', { className: 'muted', textContent: ago(item.created) });
  if (item.can_delete) below.append(button('Delete', remove(`/api/comments/${item.id}/delete/`)));
  return make('div', { className: 'comment' }, avatar(item.photo), make('div', {}, bubble, below));
}

const drafts = {}; // replies being typed survive a redraw

function card(post) {
  const head = make('div', { className: 'head' }, avatar(post.photo),
    make('div', {}, make('strong', { textContent: post.name }),
      make('div', { className: 'muted', textContent: ago(post.created) })));
  if (post.can_delete) head.append(button('Delete', remove(`/api/posts/${post.id}/delete/`), 'link push'));

  const box = make('article', { className: 'box' }, head);
  if (post.text) box.append(make('p', { className: 'text', textContent: post.text }));
  if (post.image) box.append(make('img', { className: 'photo', src: post.image, alt: 'Photo posted by a student', loading: 'lazy' }));
  box.append(make('div', { className: 'muted', textContent: `${post.likes} like${post.likes === 1 ? '' : 's'} · ${post.comments.length} comment${post.comments.length === 1 ? '' : 's'}` }));

  const input = make('input', { className: 'field', placeholder: 'Write a comment', maxLength: 500, required: true, value: drafts[post.id] || '' });
  input.oninput = () => { drafts[post.id] = input.value; };
  const like = button(post.liked ? '👍 Liked' : '👍 Like', async () => drawFeed(await api(`/api/posts/${post.id}/like/`, {})), 'act');
  like.setAttribute('aria-pressed', post.liked);
  box.append(make('div', { className: 'actions-bar' }, like,
    make('button', { type: 'button', className: 'act', textContent: '💬 Comment', onclick: () => input.focus() })));
  box.append(...post.comments.map(comment));

  const form = make('form', { className: 'row' }, input, make('button', { className: 'btn', textContent: 'Send' }));
  form.onsubmit = (event) => {
    event.preventDefault();
    run(async () => {
      const feed = await api(`/api/posts/${post.id}/comment/`, { text: input.value });
      delete drafts[post.id];
      drawFeed(feed);
    });
  };
  box.append(form);
  return box;
}

function drawFeed(posts) {
  $('feed').replaceChildren(...posts.map(card));
  if (!posts.length) $('feed').textContent = 'No posts yet. Be the first.';
}

function drawFriends(data) {
  const act = (url, id) => async () => drawFriends(await api(url, { id }));
  const rows = [];
  const section = (title, list, actions) => {
    if (!list.length) return;
    rows.push(make('h3', { textContent: title }));
    for (const friend of list) {
      rows.push(make('div', { className: 'row' },
        make('span', { textContent: `${friend.name} (${friend.student_id})` }),
        ...actions.map(([label, url]) => button(label, act(url, friend.id)))));
    }
  };
  section('Requests', data.incoming, [['Accept', '/api/social/accept/'], ['Decline', '/api/social/remove/']]);
  section('Your friends', data.friends, [['Remove', '/api/social/remove/']]);
  section('Sent', data.outgoing, [['Cancel', '/api/social/remove/']]);
  $('friends').replaceChildren(...rows);
}

$('postForm').addEventListener('submit', (event) => {
  event.preventDefault();
  const form = event.target;
  const send = form.querySelector('button');
  send.disabled = true;
  run(async () => {
    const body = new FormData(form);
    if (!body.get('photo').size) body.delete('photo');
    drawFeed(await upload('/api/posts/', body));
    form.reset();
  }).finally(() => { send.disabled = false; });
});

$('friendForm').addEventListener('submit', (event) => {
  event.preventDefault();
  run(async () => {
    drawFriends(await api('/api/social/add/', Object.fromEntries(new FormData(event.target))));
    event.target.reset();
  });
});

run(async () => {
  const me = await api('/api/profile/');
  if (me.has_photo) $('me').src = '/api/profile/photo/';
});
run(async () => drawFeed(await api('/api/posts/')));
run(async () => drawFriends(await api('/api/social/')));
'''

models_path, urls_path = BACKEND / 'social/models.py', BACKEND / 'config/urls.py'
models = models_path.read_text(encoding='utf-8')
urls = urls_path.read_text(encoding='utf-8')
if 'likes = models.ManyToManyField' in models:
    sys.exit('Already upgraded. Nothing changed.')
old_text = '    text = models.CharField(max_length=1000)\n'
anchor = "    path('api/posts/', posts.posts),\n"
if models.count(old_text) != 1 or urls.count(anchor) != 1:
    sys.exit('Nothing changed: the community files look different than expected.')

models = models.replace(old_text,
    "    text = models.CharField(max_length=1000, blank=True)\n"
    "    image = models.BinaryField(null=True, blank=True)\n"
    "    likes = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name='+')\n")
urls = urls.replace(anchor, anchor +
    "    path('api/posts/<int:post_id>/like/', posts.like),\n"
    "    path('api/posts/<int:post_id>/image/', posts.post_image),\n"
    "    path('api/users/<int:user_id>/photo/', posts.user_photo),\n")
models_path.write_text(models, encoding='utf-8')
urls_path.write_text(urls, encoding='utf-8')
(BACKEND / 'social/posts.py').write_text(POSTS_PY, encoding='utf-8')
(SITE / 'community.html').write_text(HTML, encoding='utf-8')
(SITE / 'js/community.js').write_text(JS, encoding='utf-8')
print('Done. Now run: python manage.py makemigrations social')
