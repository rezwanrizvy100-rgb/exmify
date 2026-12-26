import { api } from './api.js';
import { openExam } from './navigation.js';

const $ = (id) => document.getElementById(id);
const fail = (error) => {
  if (error.signedOut) return location.replace('login.html');
  $('createMessage').textContent = error.message;
};

$('createBtn').addEventListener('click', async () => {
  $('createMessage').textContent = '';
  $('createSubmit').disabled = true;
  $('createDialog').showModal();
  try {
    const subjects = await api('/api/custom-exam/');
    $('createSubject').replaceChildren(...subjects.map(
      (s) => new Option(`${s.name} (${s.available} questions)`, s.id)));
    $('createSubmit').disabled = subjects.length === 0;
    if (!subjects.length) $('createMessage').textContent = 'No subject has enough questions yet.';
  } catch (error) {
    fail(error);
  }
});

$('createCancel').addEventListener('click', () => $('createDialog').close());

$('createForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  $('createSubmit').disabled = true;
  try {
    const exam = await api('/api/custom-exam/', Object.fromEntries(new FormData(event.target)));
    try { sessionStorage.setItem('exmify:start', exam.id); } catch { /* exam page asks */ }
    openExam(exam.id);
  } catch (error) {
    fail(error);
    $('createSubmit').disabled = false;
  }
});
