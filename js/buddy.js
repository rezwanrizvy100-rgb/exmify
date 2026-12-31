import { api } from './api.js';
import { canSpeak, speak } from './speak.js';

const $ = (id) => document.getElementById(id);
const make = (tag, props = {}) => Object.assign(document.createElement(tag), props);
const id = new URLSearchParams(location.search).get('id') || 'ai.nova';

try {
  const buddy = await api(`/api/ai-buddies/${encodeURIComponent(id)}/`);
  document.title = `${buddy.name} (AI) | EXMIFY`;
  for (const field of ['name', 'about', 'posts', 'comments']) $(field).textContent = buddy[field];
  $('photo').src = buddy.photo;
  $('chatLink').href = `chat.html?bot=${buddy.id}`;
  $('liveLink').href = `chat.html?bot=${buddy.id}&live=1`;
  $('recent').replaceChildren(...buddy.recent.map((post) => {
    const card = make('article', { className: 'box' });
    card.append(make('small', { className: 'muted', textContent: new Date(post.created).toLocaleDateString('en-GB', { timeZone: 'Asia/Dhaka' }) }),
      make('p', { textContent: post.text }));
    if (canSpeak) card.append(make('button', { type: 'button', className: 'link', textContent: '▶ Listen', onclick: () => speak(post.text) }));
    if (post.image) card.append(make('img', { src: post.image, alt: 'Study card', loading: 'lazy' }));
    return card;
  }));
  $('content').hidden = false;
  $('message').textContent = '';
} catch (error) {
  if (error.signedOut) location.replace('login.html');
  else $('message').textContent = error.message;
}
