"""Adds the Community page. Put in E:\\EXMIFY\\backend and run: python add_community.py"""
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
SITE = BACKEND.parent

MODELS = '''

class Post(models.Model):
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    text = models.CharField(max_length=1000)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.text[:60]


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    text = models.CharField(max_length=500)
    created = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.text[:60]
'''

POSTS_PY = '''"""Community posts and comments."""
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
'''

ADMIN = '''from django.contrib import admin

from .models import Comment, Friendship, Post

admin.site.register(Friendship)


@admin.register(Post, Comment)
class TextAdmin(admin.ModelAdmin):
    list_display = ('text', 'author', 'created')
    search_fields = ('text', 'author__student_id', 'author__full_name')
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
  .wrap { max-width: 720px; margin: 0 auto; padding: 32px 16px; }
  .wrap h1, .wrap h2 { margin: 16px 0 8px; }
  .box { border: 1px solid var(--border); border-radius: var(--radius); padding: 16px; margin: 12px 0; }
  .field { width: 100%; padding: 10px; margin: 8px 0; border: 1px solid var(--border); border-radius: var(--radius); font: inherit; }
  .text { white-space: pre-wrap; overflow-wrap: anywhere; margin: 6px 0; }
  .muted { color: var(--muted); font-size: 13px; }
  .reply { border-left: 3px solid var(--border); padding-left: 10px; margin: 10px 0; }
  .link { background: none; border: 0; color: var(--muted); cursor: pointer; text-decoration: underline; }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 8px 0; }
</style>
</head>
<body>
<header class="navbar"><div class="nav-inner">
  <a href="index.html" class="logo">EXMIFY</a>
  <div class="nav-right"><a class="profile-link" href="dashboard.html">Dashboard</a></div>
</div></header>
<main class="wrap">
  <h1>Community</h1>
  <p id="message" role="status"></p>

  <details class="box">
    <summary>Friends</summary>
    <form id="friendForm" class="row">
      <input class="field" name="student_id" placeholder="Friend's Student ID" required>
      <button class="btn" type="submit">Add friend</button>
    </form>
    <div id="friends"></div>
  </details>

  <form id="postForm" class="box">
    <textarea class="field" name="text" rows="3" maxlength="1000" placeholder="Ask a question or share something" required></textarea>
    <button class="btn btn-primary" type="submit">Post</button>
  </form>
  <div id="feed" aria-live="polite"></div>
</main>
<script type="module" src="js/community.js"></script>
</body>
</html>
'''

JS = '''import { api } from './api.js';

const $ = (id) => document.getElementById(id);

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

const button = (label, action, className = 'link') =>
  make('button', { type: 'button', className, textContent: label, onclick: () => run(action) });

const when = (value) => new Date(value).toLocaleString('en-GB', {
  timeZone: 'Asia/Dhaka', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', hour12: true });

function entry(item, url) {
  const box = make('div', {},
    make('strong', { textContent: item.name }),
    make('span', { className: 'muted', textContent: ` ${when(item.created)}` }),
    make('p', { className: 'text', textContent: item.text }));
  if (item.can_delete) {
    box.append(button('Delete', async () => {
      if (confirm('Delete this?')) drawFeed(await api(url, {}));
    }));
  }
  return box;
}

function drawFeed(posts) {
  $('feed').replaceChildren(...posts.map((post) => {
    const card = make('article', { className: 'box' }, entry(post, `/api/posts/${post.id}/delete/`));
    for (const comment of post.comments) {
      card.append(make('div', { className: 'reply' }, entry(comment, `/api/comments/${comment.id}/delete/`)));
    }
    const input = make('input', { className: 'field', placeholder: 'Write a reply', maxLength: 500, required: true });
    const form = make('form', { className: 'row' }, input, make('button', { className: 'btn', textContent: 'Reply' }));
    form.onsubmit = (event) => {
      event.preventDefault();
      run(async () => drawFeed(await api(`/api/posts/${post.id}/comment/`, { text: input.value })));
    };
    card.append(form);
    return card;
  }));
  if (!posts.length) $('feed').textContent = 'No posts yet. Be the first.';
}

function drawFriends(data) {
  const act = (url, id) => async () => drawFriends(await api(url, { id }));
  const rows = [];
  const section = (title, list, actions) => {
    if (!list.length) return;
    rows.push(make('h2', { textContent: title }));
    for (const friend of list) {
      rows.push(make('div', { className: 'row' },
        make('span', { textContent: `${friend.name} (${friend.student_id})` }),
        ...actions.map(([label, url]) => button(label, act(url, friend.id)))));
    }
  };
  section('Requests for you', data.incoming,
    [['Accept', '/api/social/accept/'], ['Decline', '/api/social/remove/']]);
  section('Your friends', data.friends, [['Remove', '/api/social/remove/']]);
  section('Sent requests', data.outgoing, [['Cancel', '/api/social/remove/']]);
  $('friends').replaceChildren(...rows);
}

function submit(id, work) {
  $(id).addEventListener('submit', (event) => {
    event.preventDefault();
    run(async () => {
      await work(Object.fromEntries(new FormData(event.target)));
      event.target.reset();
    });
  });
}

submit('postForm', async (values) => drawFeed(await api('/api/posts/', values)));
submit('friendForm', async (values) => drawFriends(await api('/api/social/add/', values)));

run(async () => drawFeed(await api('/api/posts/')));
run(async () => drawFriends(await api('/api/social/')));
'''

ROUTES = """    path('api/posts/', posts.posts),
    path('api/posts/<int:post_id>/comment/', posts.add_comment),
    path('api/posts/<int:post_id>/delete/', posts.delete_post),
    path('api/comments/<int:comment_id>/delete/', posts.delete_comment),
    path('api/social/', social_views.social),
    path('api/social/add/', social_views.add_friend),
    path('api/social/accept/', social_views.accept_friend),
    path('api/social/remove/', social_views.remove_friend),
"""


def read(path):
    return path.read_text(encoding='utf-8')


def main():
    social = BACKEND / 'social'
    if (social / 'posts.py').exists():
        sys.exit('Already added. Nothing changed.')
    files = {
        'settings': BACKEND / 'config/settings.py', 'urls': BACKEND / 'config/urls.py',
        'views': social / 'friends_api.py', 'models': social / 'models.py', 'dashboard': SITE / 'dashboard.html'}
    code = {name: read(path) for name, path in files.items()}
    problems = []

    def edit(name, pattern, new, label):
        code[name], found = re.subn(pattern, new, code[name], count=1)
        if not found:
            problems.append(f'{name}: could not find {label}')

    if not re.search(r"['\"]social(\.apps\.\w+)?['\"]", code['settings']):
        edit('settings', r'INSTALLED_APPS\s*=\s*\[', lambda m: m.group(0) + "\n    'social',", 'INSTALLED_APPS')

    edit('urls', r'from core import ([\w, ]+)\n',
         lambda m: m.group(0) + 'from social import friends_api as social_views, posts\n', 'the core import')
    edit('urls', r"[ \t]*path\('api/exams/', views\.exam_list\),\n",
         lambda m: ROUTES + m.group(0), 'the exams route')
    edit('urls', r'\|register\|profile\)', lambda m: '|register|profile|community)', 'the page list')

    # Use the group saved on the profile page, not the separate social one.
    edit('views', r'groups = \{g\.student_id: g\.group for g in StudentGroup\.objects\.filter\(\s*'
         r'student__in=\[me, \*others\.values\(\)\]\)\}',
         lambda m: 'groups = {s.id: s.group for s in [me, *others.values()]}', 'the friend groups line')

    edit('dashboard', r'<a class="profile-link" href="profile\.html">',
         lambda m: '<a class="profile-link" href="community.html">Community</a>\n    ' + m.group(0),
         'the Profile link')

    if problems:
        print('Nothing was changed. Send these lines to Claude:')
        sys.exit('\n'.join(problems))

    code['models'] = code['models'].rstrip() + '\n' + MODELS
    for name, path in files.items():
        path.write_text(code[name], encoding='utf-8')
    (social / '__init__.py').touch()
    (social / 'posts.py').write_text(POSTS_PY, encoding='utf-8')
    if not (social / 'admin.py').exists():
        (social / 'admin.py').write_text(ADMIN, encoding='utf-8')
    (social / 'migrations').mkdir(exist_ok=True)
    (social / 'migrations/__init__.py').touch()
    (SITE / 'community.html').write_text(HTML, encoding='utf-8')
    (SITE / 'js/community.js').write_text(JS, encoding='utf-8')
    print('Done. Now run: python manage.py makemigrations social')


main()
