import { api } from './api.js';
import { getExams, statusOf } from './exams.js';
import { timeUntil } from './timer.js';
import { setupTabs, openExam } from './navigation.js';

const list = document.getElementById('examList');
const dialog = document.getElementById('startDialog');
let exams = [];
try {
  exams = await getExams();
} catch (error) {
  list.innerHTML = '<p class="empty">Could not load exams. Refresh the page to try again.</p>';
  throw error;
}
let view = 'live';
let selected = null;

const format = new Intl.DateTimeFormat('en-GB', {
  weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit',
  hour12: true, timeZone: 'Asia/Dhaka'
});

const answersLink = (exam) => (exam.solution_ready
  ? `<br><a class="btn" href="exam.html?id=${exam.id}">View answers</a>` : '');

function side(exam) {
  if (view === 'live') {
    if (exam.attempted && !exam.in_progress) {
      return (exam.score !== null ? `Score ${escapeHtml(exam.score)}` : 'Submitted') + answersLink(exam);
    }
    return `<p class="live">Closes in ${timeUntil(exam.closes)}</p>
      <button class="btn btn-primary" data-id="${exam.id}">${exam.in_progress ? 'Resume' : 'Start'} exam</button>`;
  }
  if (view === 'upcoming') return `Opens in ${timeUntil(exam.opens)}`;
  if (exam.score !== null) return `Score ${escapeHtml(exam.score)}${answersLink(exam)}`;
  return exam.attempted ? `Not graded yet${answersLink(exam)}` : 'Not attempted';
}

const empty = {
  live: 'No exam is open right now. Check Upcoming for the next one.',
  upcoming: 'No exams are scheduled yet.',
  previous: 'Finished exams will appear here.'
};

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
}

function render(animate = false) {
  list.classList.toggle('enter', animate); // not on the 30-second refresh
  const rows = exams.filter((e) => statusOf(e) === view && matchesGroup(e))
    .sort((a, b) => view === 'previous' ? b.opens - a.opens : a.opens - b.opens);
  list.innerHTML = rows.map((e) => `<article class="exam">
    <div><h2>${escapeHtml(e.title)}</h2>
      <p>${escapeHtml(e.subject)}, ${e.minutes} minutes<br>${format.format(e.opens)}</p></div>
    <div class="exam-side">${side(e)}</div>
  </article>`).join('') || `<p class="empty">${empty[view]}</p>`;
}

list.addEventListener('click', (event) => {
  const button = event.target.closest('[data-id]');
  if (!button) return;
  selected = exams.find((e) => String(e.id) === button.dataset.id);
  if (statusOf(selected) !== 'live') return render();
  if (selected.in_progress) return openExam(selected.id); // already running: nothing to confirm
  const minutesLeft = Math.ceil((selected.closes - new Date()) / 6e4);
  document.getElementById('dialogText').textContent = minutesLeft < selected.minutes
    ? `${selected.title}. The exam closes soon, so you will have only about ${minutesLeft} minutes.`
    : `${selected.title}. You will have ${selected.minutes} minutes once you start.`;
  dialog.showModal();
});

document.getElementById('cancelBtn').addEventListener('click', () => dialog.close());
document.getElementById('confirmBtn').addEventListener('click', () => {
  if (statusOf(selected) === 'live') {
    try { sessionStorage.setItem('exmify:start', selected.id); } catch { /* exam page asks again */ }
    return openExam(selected.id);
  }
  dialog.close();
  render();
});

// Subjects that belong to one group. Everything else (Bangla, English, ICT...) is for all.
const GROUP_SUBJECTS = {
  science: ['Physics', 'Chemistry', 'Biology', 'Higher Math'],
  commerce: ['Accounting', 'Business Organisation', 'Finance', 'Production Management'],
  arts: ['Civics', 'Logic', 'Sociology', 'Social Work', 'Islamic', 'History', 'Geography', 'Psychology'],
};
const groupFilter = document.getElementById('groupFilter');
function matchesGroup(exam) {
  const chosen = groupFilter.value;
  return !chosen || !Object.entries(GROUP_SUBJECTS).some(
    ([group, names]) => group !== chosen && names.some((name) => exam.subject.startsWith(name)));
}
try {
  groupFilter.value = (await api('/api/profile/')).group || '';
} catch { /* show all groups */ }
groupFilter.addEventListener('change', () => render(true));

setupTabs((next) => { view = next; render(true); });
render(true);
setInterval(() => { if (!dialog.open && !list.contains(document.activeElement)) render(); }, 30000);