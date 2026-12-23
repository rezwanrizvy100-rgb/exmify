const form = document.getElementById('registerForm');
const error = document.getElementById('error');
const button = form.querySelector('button');

const csrfToken = () => document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? '';

const ready = fetch('/api/login/').catch(() => {}); // sets the CSRF cookie

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  error.textContent = '';
  button.disabled = true;
  try {
    await ready;
    const response = await fetch('/api/register/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
      body: JSON.stringify(Object.fromEntries(new FormData(form)))
    });
    if (response.ok) return location.replace('dashboard.html');
    const data = await response.json().catch(() => ({}));
    error.textContent = data.error ?? 'Sign-up failed. Refresh the page and try again.';
  } catch {
    error.textContent = 'Cannot reach the server. Check that it is running.';
  }
  button.disabled = false;
});