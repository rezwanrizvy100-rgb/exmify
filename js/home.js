// A student who is already logged in goes straight to the dashboard.
fetch('/api/profile/', { credentials: 'same-origin', headers: { Accept: 'application/json' } })
  .then((r) => (r.ok && !r.redirected ? r.json() : null))
  .then((student) => { if (student && (student.student_id || student.full_name)) location.replace('dashboard.html'); })
  .catch(() => {}); // offline or logged out: stay on the first page
