import { api } from './api.js';

const $ = (id) => document.getElementById(id);
const DEFAULT = 'assets/images/default-avatar.svg';

function fail(error) {
  if (error.signedOut) return location.replace('login.html');
  return error.message;
}

function draw(student) {
  $('name').textContent = student.full_name;
  $('studentId').textContent = student.student_id;
  $('joined').textContent = new Date(student.joined).toLocaleDateString('en-GB', {
    timeZone: 'Asia/Dhaka', day: 'numeric', month: 'short', year: 'numeric' });
  $('taken').textContent = student.exams_taken;
  for (const id of ['full_name', 'group', 'gender', 'college', 'bio']) $(id).value = student[id];
  $('bioText').textContent = student.bio;
  $('bioCount').textContent = `${student.bio.length}/200`;
  $('avatar').src = student.has_photo ? `/api/profile/photo/?t=${Date.now()}` : DEFAULT;
  $('photoRemove').hidden = !student.has_photo;
}

function handle(form, action, done) {
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const message = form.querySelector('.message');
    const button = form.querySelector('button[type="submit"]');
    message.textContent = '';
    button.disabled = true;
    try {
      await action(Object.fromEntries(new FormData(form)));
      message.className = 'message';
      message.textContent = done;
    } catch (error) {
      message.className = 'message bad';
      message.textContent = fail(error) ?? '';
    }
    button.disabled = false;
  });
}

handle($('nameForm'), async (values) => draw(await api('/api/profile/', values)), 'Saved.');
handle($('passwordForm'), async (values) => {
  await api('/api/password/', values);
  $('passwordForm').reset();
  $('strength').textContent = '';
}, 'Password changed.');

for (const tab of document.querySelectorAll('[data-tab]')) {
  tab.onclick = () => {
    for (const other of document.querySelectorAll('[data-tab]')) other.setAttribute('aria-selected', other === tab);
    for (const panel of document.querySelectorAll('[data-panel]')) panel.hidden = panel.dataset.panel !== tab.dataset.tab;
  };
}

$('bio').oninput = () => { $('bioCount').textContent = `${$('bio').value.length}/200`; };
$('showPasswords').onchange = () => {
  for (const id of ['current', 'new']) $(id).type = $('showPasswords').checked ? 'text' : 'password';
};
$('new').oninput = () => {
  const value = $('new').value;
  const mixed = /[a-z]/i.test(value) && /[0-9]/.test(value);
  $('strength').textContent = !value ? '' : value.length >= 12 && mixed ? 'Strong'
    : value.length >= 8 && mixed ? 'Good' : 'Weak: use 8 or more letters and numbers';
};

async function sendPhoto(url, body, done) {
  $('photoMessage').textContent = 'Please wait...';
  try {
    const token = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? '';
    const response = await fetch(url, { method: 'POST', body, headers: { 'X-CSRFToken': token } });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || 'Could not save. Log in again and retry.');
    draw(data);
    $('photoMessage').textContent = done;
  } catch (error) {
    $('photoMessage').textContent = error.message;
  }
  $('photoInput').value = '';
}

$('photoInput').onchange = () => {
  const file = $('photoInput').files[0];
  if (!file) return;
  const body = new FormData();
  body.append('photo', file);
  sendPhoto('/api/profile/photo/', body, 'Picture saved.');
};
$('photoRemove').onclick = () => sendPhoto('/api/profile/photo/delete/', new FormData(), 'Picture removed.');

$('logout').onclick = async () => {
  try {
    await api('/api/logout/', {});
    location.replace('login.html');
  } catch (error) {
    $('status').textContent = fail(error) ?? '';
  }
};

try {
  draw(await api('/api/profile/'));
  $('content').hidden = false;
  $('status').textContent = '';
} catch (error) {
  $('status').textContent = fail(error) ?? '';
}
