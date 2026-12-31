import { api } from './api.js';

const $ = (id) => document.getElementById(id);
const form = $('send');
const button = form.querySelector('button');
let owner = '';
let current = 'ai.nova';
let waiting = false;

// Kept on this device only, and separately for each student and buddy.
const key = () => `exmify:chat:${owner}:${current}`;
function load() {
  try { return JSON.parse(localStorage.getItem(key())) || []; } catch { return []; }
}
function save(messages) {
  try { localStorage.setItem(key(), JSON.stringify(messages.slice(-40))); } catch { /* chat still works */ }
}
let chats = [];

function draw() {
  const name = document.querySelector(`[data-bot="${current}"] b`).textContent;
  const rows = chats.map((m) => Object.assign(document.createElement('p'), { className: `msg ${m.role}`, textContent: m.text }));
  if (!rows.length) rows.push(Object.assign(document.createElement('p'), { className: 'muted', textContent: `Say hi to ${name}.` }));
  if (waiting) rows.push(Object.assign(document.createElement('p'), { className: 'muted', textContent: `${name} is typing…` }));
  $('log').replaceChildren(...rows);
  $('log').scrollTop = $('log').scrollHeight;
  button.disabled = waiting || !owner;
  $('clear').disabled = waiting;
  document.querySelectorAll('[data-bot]').forEach((b) => {
    b.disabled = waiting;
    b.setAttribute('aria-pressed', b.dataset.bot === current);
  });
}

async function reply(job) {
  for (let i = 0; i < 25; i += 1) {
    await new Promise((done) => { setTimeout(done, 1500); });
    const result = await api(`/api/ai-chat/?job=${job}`);
    if (result.state === 'done') return result.text;
    if (result.state === 'error') break;
  }
  throw new Error('No reply this time. Please try again.');
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = form.elements.text.value.trim();
  if (!text || waiting || !owner) return;
  const messages = [...chats, { role: 'me', text }];
  chats = messages;
  waiting = true;
  form.reset();
  $('message').textContent = '';
  draw();
  try {
    const { job } = await api('/api/ai-chat/', { bot: current, messages: messages.slice(-11) });
    chats = [...messages, { role: 'ai', text: await reply(job) }];
    save(chats);
  } catch (error) {
    if (error.signedOut) location.replace('login.html');
    chats = messages.slice(0, -1);
    form.elements.text.value = text; // nothing typed is lost
    $('message').textContent = error.message;
  }
  waiting = false;
  draw();
});

$('who').addEventListener('click', (event) => {
  const chosen = event.target.closest('[data-bot]');
  if (!chosen) return;
  current = chosen.dataset.bot;
  chats = load();
  $('message').textContent = '';
  draw();
});

$('clear').onclick = () => {
  chats = [];
  save(chats);
  draw();
};

draw();
try {
  owner = (await api('/api/profile/')).student_id;
  chats = load();
  draw();
} catch (error) {
  if (error.signedOut) location.replace('login.html');
  else $('message').textContent = error.message;
}
