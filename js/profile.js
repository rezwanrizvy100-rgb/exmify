import { api } from './api.js';

const $ = (id) => document.getElementById(id);

function fail(error) {
  if (error.signedOut) return location.replace('login.html');
  return error.message;
}

function draw(student) {
  $('name').textContent = student.full_name;
  $('studentId').textContent = student.student_id;
  $('batch').textContent = `HSC ${student.batch}`;
  $('joined').textContent = new Date(student.joined).toLocaleDateString('en-GB', {
    timeZone: 'Asia/Dhaka', day: 'numeric', month: 'short', year: 'numeric' });
  $('taken').textContent = student.exams_taken;
  $('full_name').value = student.full_name;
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
