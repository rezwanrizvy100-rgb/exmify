import { api } from './api.js';
import { openExam } from './navigation.js';

const $ = (id) => document.getElementById(id);
const fail = (error) => {
  if (error.signedOut) return location.replace('login.html');
  $('createMessage').textContent = error.message;
};

let subjects = [];

function fill() {
  const cq = $('createKind').value === 'cq';
  if (cq) $('createAI').checked = true;
  $('createAI').disabled = cq; // written questions are always new
  const ai = $('createAI').checked;
  $('aiFields').hidden = !ai;
  const list = subjects.filter((s) => ai || s.available >= 5);
  $('createSubject').replaceChildren(...list.map(
    (s) => new Option(ai ? s.name : `${s.name} (${s.available} questions)`, s.id)));
  $('createSubmit').disabled = list.length === 0;
  $('createMessage').textContent = list.length ? '' : 'No subject has enough questions yet. Try AI.';
}

$('createAI').addEventListener('change', fill);

$('createKind').addEventListener('change', () => {
  const cq = $('createKind').value === 'cq';
  const set = (id, text, min, max, value) => {
    document.querySelector(`label[for="${id}"]`).textContent = `${text} (${min} to ${max})`;
    Object.assign($(id), { min, max, value });
  };
  set('createCount', 'Questions', cq ? 1 : 5, cq ? 7 : 50, cq ? 3 : 25);
  set('createMinutes', 'Minutes', 5, cq ? 180 : 120, cq ? 60 : 25);
  if (!cq) $('createAI').checked = false;
  fill();
});

async function waitFor(job) {
  $('createMessage').textContent = 'AI is writing and checking your questions. This can take a few minutes. Keep this page open.';
  for (;;) {
    await new Promise((resolve) => setTimeout(resolve, 5000));
    const result = await api(`/api/custom-exam/?job=${job}`);
    if (result.state === 'done') return result;
    if (result.state === 'error') throw new Error(result.error);
  }
}

$('createBtn').addEventListener('click', async (event) => {
  event.preventDefault();
  $('createMessage').textContent = '';
  $('createSubmit').disabled = true;
  $('createDialog').showModal();
  try {
    subjects = await api('/api/custom-exam/');
    fill();
  } catch (error) {
    fail(error);
  }
});

$('createCancel').addEventListener('click', () => $('createDialog').close());

$('createForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  $('createSubmit').disabled = true;
  try {
    let exam = await api('/api/custom-exam/', Object.fromEntries(new FormData(event.target)));
    if (exam.job) exam = await waitFor(exam.job);
    try { sessionStorage.setItem('exmify:start', exam.id); } catch { /* exam page asks */ }
    openExam(exam.id);
  } catch (error) {
    fail(error);
    $('createSubmit').disabled = false;
  }
});

// Look exactly like the tabs that are not selected.
const tabStyle = getComputedStyle(document.querySelector('[data-view="previous"]'));
for (const name of ['font', 'color', 'padding', 'margin', 'line-height', 'background-color',
  'border-top', 'border-right', 'border-bottom', 'border-left']) {
  $('createBtn').style.setProperty(name, tabStyle.getPropertyValue(name));
}
$('createBtn').style.textDecoration = 'none';
