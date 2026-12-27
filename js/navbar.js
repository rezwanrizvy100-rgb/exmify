import { api } from './api.js';

const button = document.getElementById('xnButton');
const menu = document.getElementById('xnMenu');
const show = (open) => {
  menu.hidden = !open;
  button.setAttribute('aria-expanded', open);
};
button.onclick = () => show(menu.hidden);
document.addEventListener('click', (event) => { if (!event.target.closest('.xn-user')) show(false); });
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') show(false); });

document.getElementById('xnLogout').onclick = async () => {
  try {
    await api('/api/logout/', {});
  } finally {
    location.replace('login.html');
  }
};

try {
  const me = await api('/api/profile/');
  document.getElementById('xnName').textContent = me.full_name.split(' ')[0];
  document.getElementById('xnId').textContent = `${me.full_name} · ID ${me.student_id}`;
  if (me.has_photo) document.getElementById('xnPhoto').src = `/api/profile/photo/?t=${Date.now()}`;
} catch { /* the page itself sends signed-out visitors to the login page */ }
