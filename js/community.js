import { api } from './api.js';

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
