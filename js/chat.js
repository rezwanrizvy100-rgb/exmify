import { api } from './api.js';
import { canSpeak, speak } from './speak.js';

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
let liveSince = 0;
let ticker;

// A real picture from Wikimedia Commons, always with its credit.
function photo({ url, page, credit }) {
  const box = document.createElement('figure');
  box.className = 'pic';
  if (!url.startsWith('https://upload.wikimedia.org/')) return box;
  const image = Object.assign(document.createElement('img'), { src: url, alt: 'Picture for this answer' });
  image.onload = () => { $('log').scrollTop = $('log').scrollHeight; };
  const source = Object.assign(document.createElement('a'), { textContent: credit, target: '_blank', rel: 'noopener' });
  if (page.startsWith('https://commons.wikimedia.org/')) source.href = page;
  box.append(image, Object.assign(document.createElement('figcaption'), {}));
  box.lastChild.append(source);
  return box;
}

function draw() {
  const name = document.querySelector(`[data-bot="${current}"] b`).textContent;
  const rows = chats.flatMap((m) => {
    const bubble = Object.assign(document.createElement('p'), { className: `msg ${m.role}`, textContent: m.text });
    return m.picture ? [bubble, photo(m.picture)] : [bubble];
  });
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
    if (result.state === 'done') return result;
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
    const { job } = await api('/api/ai-chat/', { bot: current, live: Boolean(liveSince), messages: messages.slice(-11) });
    const answer = await reply(job);
    chats = [...messages, { role: 'ai', text: answer.text, picture: answer.picture }];
    save(chats);
    if (liveSince) speak(chats.at(-1).text);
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

// ---------- live session: a timed voice talk with one buddy ----------
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;

function tick() {
  const seconds = Math.floor((Date.now() - liveSince) / 1000);
  $('clock').textContent = `Live ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
}

function setLive(on) {
  liveSince = on ? Date.now() : 0;
  clearInterval(ticker);
  if (on) { tick(); ticker = setInterval(tick, 1000); } else if (canSpeak) speechSynthesis.cancel();
  $('live').textContent = on ? 'End session' : 'Start live session';
  $('clock').hidden = $('liveNote').hidden = !on;
  $('mic').hidden = $('lang').hidden = !on || !Recognition;
}

$('live').onclick = () => setLive(!liveSince);
$('mic').onclick = () => {
  if (waiting) return;
  if (canSpeak) speechSynthesis.cancel();
  const ear = new Recognition();
  ear.lang = $('lang').value;
  $('mic').textContent = 'Listening…';
  $('mic').disabled = true;
  ear.onresult = (event) => {
    form.elements.text.value = event.results[0][0].transcript.slice(0, 500);
    form.requestSubmit();
  };
  ear.onerror = () => { $('message').textContent = 'I could not hear you. Check the microphone or type instead.'; };
  ear.onend = () => { $('mic').textContent = '🎤 Speak'; $('mic').disabled = false; };
  ear.start();
};

$('clear').onclick = () => {
  chats = [];
  save(chats);
  draw();
};

const asked = new URLSearchParams(location.search);
if (document.querySelector(`[data-bot="${CSS.escape(asked.get('bot') || '')}"]`)) current = asked.get('bot');
if (asked.has('live')) setLive(true);
draw();
try {
  owner = (await api('/api/profile/')).student_id;
  chats = load();
  draw();
} catch (error) {
  if (error.signedOut) location.replace('login.html');
  else $('message').textContent = error.message;
}
