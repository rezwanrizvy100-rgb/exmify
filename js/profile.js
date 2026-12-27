import { api } from './api.js';

const $ = (id) => document.getElementById(id);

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
  $('full_name').value = student.full_name;
  $('avatar').src = student.has_photo ? `/api/profile/photo/?t=${Date.now()}` : 'assets/images/default-avatar.svg';
  $('photoRemove').hidden = !student.has_photo;
  $('group').value = student.group;
}

function handle(form, action, done) {
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const message = form.querySelector('.message');
    const button = form.querySelector('button');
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

handle($('nameForm'), async (values) => draw(await api('/api/profile/', values)), 'Name saved.');
handle($('passwordForm'), async (values) => {
  await api('/api/password/', values);
  $('passwordForm').reset();
}, 'Password changed.');

$('logout').onclick = async () => {
  try {
    await api('/api/logout/', {});
    location.replace('login.html');
  } catch (error) {
    $('status').textContent = fail(error) ?? '';
    $('status').scrollIntoView();
  }
};

try {
  draw(await api('/api/profile/'));
  $('content').hidden = false;
  $('status').textContent = '';
} catch (error) {
  $('status').textContent = fail(error) ?? '';
}

// ---------- profile picture ----------
async function sendPhoto(url, body, done) {
  $('photoMessage').textContent = 'Please wait...';
  try {
    const token = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? '';
    const response = await fetch(url, { method: 'POST', body, headers: { 'X-CSRFToken': token } });
    if (response.status === 401 || response.status === 403) {
      throw new Error('Could not save. Log out, log in again and retry.');
    }
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || 'Could not save the picture.');
    draw(data);
    $('photoMessage').textContent = done;
  } catch (error) {
    $('photoMessage').textContent = error.message;
  }
  $('photoInput').value = '';
}

$('photoInput').addEventListener('change', () => {
  const file = $('photoInput').files[0];
  if (!file) return;
  const body = new FormData();
  body.append('photo', file);
  sendPhoto('/api/profile/photo/', body, 'Picture saved.');
});

$('photoRemove').addEventListener('click',
  () => sendPhoto('/api/profile/photo/delete/', new FormData(), 'Picture removed.'));
