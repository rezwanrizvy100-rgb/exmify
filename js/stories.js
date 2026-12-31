import { api } from './api.js';

const $ = (id) => document.getElementById(id);
const DEFAULT = 'assets/images/default-avatar.svg';
const make = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};

// ---------- the two pop-up boxes ----------
$('openComposer').onclick = () => {
  $('postError').textContent = '';
  $('composer').showModal();
  $('postForm').elements.text.focus();
};
document.querySelectorAll('dialog [data-close]').forEach((b) => { b.onclick = () => b.closest('dialog').close(); });

// ---------- the row of circles ----------
let people = [];
function draw(list) {
  people = list;
  const add = make('button', { type: 'button', className: 'story add', onclick: () => {
    $('storyError').textContent = '';
    $('storyMaker').showModal();
  } }, make('i', { textContent: '+' }), make('span', { textContent: 'Add story' }));
  $('stories').replaceChildren(add, ...list.map((person) => make('button',
    { type: 'button', className: 'story', onclick: () => open(person) },
    make('img', { src: person.photo || DEFAULT, alt: '' }),
    make('span', { textContent: person.mine ? 'Your story' : person.name.split(' ')[0] }))));
}

$('storyForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const form = event.target;
  const button = form.querySelector('[type="submit"]');
  const body = new FormData(form);
  if (!body.get('photo').size) body.delete('photo');
  button.disabled = true;
  $('storyError').textContent = '';
  try {
    draw(await api('/api/stories/', body));
    form.reset();
    $('storyMaker').close();
  } catch (error) {
    $('storyError').textContent = error.message;
  }
  button.disabled = false;
});

// ---------- the viewer ----------
let person;
let index = 0;
let timer;

function show() {
  clearTimeout(timer);
  const story = person.items[index];
  $('bars').replaceChildren(...person.items.map((_, i) =>
    make('i', { className: i < index ? 'seen' : i === index ? 'now' : '' })));
  $('storyPhoto').src = person.photo || DEFAULT;
  $('storyName').textContent = person.name;
  const hours = Math.floor((Date.now() - new Date(story.created)) / 36e5);
  $('storyTime').textContent = hours < 1 ? 'Just now' : `${hours} h ago`;
  $('stage').replaceChildren(
    ...(story.image ? [make('img', { src: story.image, alt: 'Story photo' })] : []),
    ...(story.text ? [make('p', { textContent: story.text })] : []));
  $('stage').className = story.image ? 'stage' : 'stage words';
  $('deleteStory').hidden = !story.can_delete;
  timer = setTimeout(() => step(1), 6000);
}

function step(by) {
  index += by;
  if (index >= person.items.length) return $('viewer').close();
  index = Math.max(0, index);
  show();
}

function open(chosen) {
  person = chosen;
  index = 0;
  $('viewer').showModal();
  show();
}

$('viewer').addEventListener('close', () => clearTimeout(timer));
$('nextStory').onclick = () => step(1);
$('prevStory').onclick = () => step(-1);
$('stage').onclick = () => step(1);
$('deleteStory').onclick = async () => {
  clearTimeout(timer);
  if (!confirm('Delete this story?')) return show();
  await api(`/api/posts/${person.items[index].id}/delete/`, {});
  $('viewer').close();
  draw(await api('/api/stories/'));
};

try {
  draw(await api('/api/stories/'));
} catch { draw([]); /* the feed shows its own message */ }
