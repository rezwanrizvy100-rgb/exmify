import { api } from './api.js';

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
