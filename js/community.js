import { api } from './api.js';
import { canSpeak, speak } from './speak.js';

const $ = (id) => document.getElementById(id);
const DEFAULT = 'assets/images/default-avatar.svg';
const AI_FACE = 'assets/images/exmify-icon.svg';
const REACTIONS = { like: ['thumbs-up', 'Like'], love: ['heart', 'Love'], haha: ['fire', 'Fire'],
  wow: ['lightbulb', 'Insightful'], proud: ['hands-clapping', 'Proud'] };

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

const avatar = (item) => make('img', { className: 'avatar-s', src: item.photo || (item.ai ? AI_FACE : DEFAULT), alt: '' });
const icon = (name) => make('i', { className: `fa-solid fa-${name}`, ariaHidden: 'true' });
const who = (item) => {
  const name = make('strong', { textContent: item.name });
  if (!item.ai) return name;
  name.replaceChildren(make('a', { href: `buddy.html?id=${item.bot}`, textContent: item.name }));
  return make('span', {}, name, make('span', { className: 'ai-badge', textContent: 'AI', title: 'AI account. It can be wrong.' }));
};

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
    who(item),
    make('p', { className: 'text', textContent: item.text }));
  const below = make('div', { className: 'muted', textContent: ago(item.created) });
  if (item.ai && canSpeak) below.append(make('button', { type: 'button', className: 'link', textContent: 'Listen', onclick: () => speak(item.text) }));
  if (item.can_delete) below.append(button('Delete', remove(`/api/comments/${item.id}/delete/`)));
  return make('div', { className: 'comment' }, avatar(item), make('div', {}, bubble, below));
}

// Long talks stay folded: only the newest comments show until you ask for more.
const FOLD = 3;
const expanded = new Set(); // posts you opened stay open after a redraw
function thread(post) {
  const box = make('div');
  const draw = () => {
    const all = expanded.has(post.id);
    box.replaceChildren(...(all ? post.comments : post.comments.slice(-FOLD)).map(comment));
    if (post.comments.length <= FOLD) return;
    box.prepend(make('button', { type: 'button', className: 'link', textContent:
      all ? 'Show fewer comments' : `View all ${post.comments.length} comments`,
      onclick: () => { if (all) expanded.delete(post.id); else expanded.add(post.id); draw(); } }));
  };
  draw();
  return box;
}

const drafts = {}; // replies being typed survive a redraw
let burst = null; // the post whose reaction should pop

async function react(post, kind) {
  burst = post.id;
  drawFeed(await api(`/api/posts/${post.id}/react/`, { kind }));
}

function reactButton(post) {
  const [glyph, label] = REACTIONS[post.mine || 'like'];
  const main = make('button', { type: 'button', className: `act react r-${post.mine || 'none'}` }, icon(glyph), ` ${label}`);
  main.setAttribute('aria-pressed', Boolean(post.mine));
  const tray = make('div', { className: 'tray', role: 'group', ariaLabel: 'Reactions' },
    ...Object.entries(REACTIONS).map(([kind, [name, text]]) =>
      make('button', { type: 'button', className: `r-${kind}`, title: text, ariaLabel: text,
        onclick: () => run(() => react(post, kind)) }, icon(name))));
  const wrap = make('div', { className: `react-wrap ${burst === post.id && post.mine ? 'pop' : ''}` }, main, tray);
  let timer;
  let held = false; // a long press opens the tray on phones
  main.onpointerdown = () => { held = false; timer = setTimeout(() => { held = true; wrap.classList.add('open'); }, 420); };
  main.onpointerup = main.onpointerleave = () => clearTimeout(timer);
  main.onclick = () => { if (!held) run(() => react(post, post.mine || 'like')); };
  main.oncontextmenu = (event) => event.preventDefault();
  return wrap;
}

function quiz(post) {
  const q = post.quiz;
  const box = make('div', { className: 'quiz' });
  q.options.forEach((option, i) => {
    const done = Boolean(q.mine);
    const state = !done ? '' : option.id === q.correct ? 'right' : option.id === q.mine ? 'wrong' : 'dim';
    const row = make('button', { type: 'button', className: `quiz-option ${state}`, disabled: done },
      make('b', { textContent: 'ABCD'[i] }), make('span', { textContent: option.text }));
    if (done) {
      row.style.setProperty('--share', `${q.share[option.id]}%`);
      row.append(make('small', { textContent: `${q.share[option.id]}%` }));
      if (option.id === q.correct) row.append(icon('circle-check'));
      else if (option.id === q.mine) row.append(icon('circle-xmark'));
    }
    row.onclick = () => run(async () => drawFeed(await api(`/api/posts/${post.id}/answer/`, { option: option.id })));
    box.append(row);
  });
  const note = !q.mine ? 'Tap an answer. A correct first try earns 2 XP.'
    : q.mine === q.correct ? 'Correct! +2 XP' : 'Not this time. Now you know it.';
  box.append(make('div', { className: 'muted', textContent: `${note} · ${q.answers} answered` }));
  return box;
}

function summary(post) {
  const kinds = Object.entries(post.reactions).sort((a, b) => b[1] - a[1]);
  const total = kinds.reduce((sum, [, n]) => sum + n, 0);
  const line = make('div', { className: 'muted summary' });
  line.append(...kinds.slice(0, 3).map(([kind]) => make('span', { className: `dot r-${kind}` }, icon(REACTIONS[kind][0]))));
  line.append(`${total} reaction${total === 1 ? '' : 's'} · ${post.comments.length} comment${post.comments.length === 1 ? '' : 's'}`);
  return line;
}

function card(post) {
  const head = make('div', { className: 'head' }, avatar(post),
    make('div', {}, who(post), make('div', { className: 'muted', textContent: ago(post.created) })));
  if (post.can_delete) head.append(button('Delete', remove(`/api/posts/${post.id}/delete/`), 'link push'));

  const box = make('article', { className: `box ${post.quiz ? 'drop' : ''}` }, head);
  if (post.text) box.append(make('p', { className: 'text', textContent: post.text }));
  if (post.ai && canSpeak && post.text) box.append(make('button', { type: 'button', className: 'link', textContent: '▶ Listen', onclick: () => speak(post.text) }));
  if (post.quiz) box.append(quiz(post));
  if (post.image) {
    const picture = make('img', { className: 'photo', src: post.image, alt: post.ai ? 'Study card from an AI buddy' : 'Photo posted by a student', loading: 'lazy' });
    const frame = make('div', { className: 'frame' }, picture, make('span', { className: 'big-heart' }, icon('heart')));
    frame.ondblclick = () => {
      frame.classList.add('loved');
      setTimeout(() => run(async () => { if (post.mine !== 'love') await react(post, 'love'); }), 600);
    };
    box.append(frame);
  }
  box.append(summary(post));

  const input = make('input', { className: 'field', placeholder: 'Write a comment (try @nova)', maxLength: 500, required: true, value: drafts[post.id] || '' });
  input.dataset.post = post.id;
  input.oninput = () => { drafts[post.id] = input.value; };
  box.append(make('div', { className: 'actions-bar' }, reactButton(post),
    make('button', { type: 'button', className: 'act', onclick: () => input.focus() }, icon('comment'), ' Comment')));
  box.append(thread(post));
  if (post.thinking) {
    box.append(make('div', { className: 'typing', role: 'status' }, `${post.thinking} is typing`,
      make('i'), make('i'), make('i')));
  }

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

let poll;
let tries = 0;
function drawFeed(posts) {
  const typing = document.activeElement?.dataset?.post;
  $('feed').replaceChildren(...posts.map(card));
  if (!posts.length) $('feed').textContent = 'No posts yet. Be the first.';
  const again = typing && $('feed').querySelector(`input[data-post="${typing}"]`);
  if (again) { again.focus(); again.setSelectionRange(again.value.length, again.value.length); }
  burst = null;
  clearTimeout(poll);
  if (!posts.some((p) => p.thinking)) tries = 0;
  else if (tries++ < 30) poll = setTimeout(() => run(async () => drawFeed(await api('/api/posts/'))), 3000);
}

$('postForm').after(make('p', { className: 'muted ai-note', textContent:
  'Ask a question ending with "?" or mention @nova, @sage or @buddy. AI replies can be wrong, so check important answers.' }));
document.addEventListener('pointerdown', (event) => {
  document.querySelectorAll('.react-wrap.open').forEach((w) => { if (!w.contains(event.target)) w.classList.remove('open'); });
});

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
    $('composer').close();
  }).finally(() => {
    send.disabled = false;
    $('postError').textContent = $('message').textContent; // show problems inside the box
  });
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
