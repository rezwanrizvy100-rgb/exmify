// Study plan: weekly calendar, spaced repetition, forgetting curve. Stored in this browser only.
import { api } from './api.js';

const $ = (id) => document.getElementById(id);
const KEY = 'exmify:study';
const SUBJECTS = ['Physics', 'Chemistry', 'Higher Math', 'Biology', 'Bangla', 'English', 'ICT', 'Test', 'Revision'];
const DAYS = ['Saturday', 'Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
const REVIEW_DAYS = [1, 3, 7, 30];
const STRENGTH = [2.8, 5.6, 11, 64, 150]; // larger means slower forgetting (illustrative)
const RECALL_MINUTES = 10;

const fresh = () => ({
  topics: [], timer: null, notified: '',
  weak: { Bangla: 2, English: 3, ICT: 3 },
  week: [['Higher Math', 'Physics', 'Biology', 'English'], ['Higher Math', 'Chemistry', 'Biology', 'Bangla'],
    ['Higher Math', 'Physics', 'Biology', 'ICT'], ['Higher Math', 'Chemistry', 'Biology', 'English'],
    ['Higher Math', 'Physics', 'Biology', 'Bangla'], ['Higher Math', 'Chemistry', 'Biology', 'ICT'],
    ['Test', 'Revision']],
});

let data = fresh();
try { data = { ...data, ...JSON.parse(localStorage.getItem(KEY)) }; } catch { /* start fresh */ }
let selected = null;

function save() {
  try { localStorage.setItem(KEY, JSON.stringify(data)); syncPush(); } catch { $('alertNote').textContent = 'This browser is not saving your plan.'; }
}

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

// ---------- dates (local calendar days) ----------
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const today = () => iso(new Date());
const addDays = (day, n) => { const d = new Date(`${day}T12:00`); d.setDate(d.getDate() + n); return iso(d); };
const between = (a, b) => Math.round((new Date(`${b}T12:00`) - new Date(`${a}T12:00`)) / 864e5);
const nice = (day) => new Date(`${day}T12:00`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });

// ---------- spaced repetition ----------
// step = reviews passed in a row. topic.next = the day the next recall is due (null = finished).
function result(id, answer) {
  const t = data.topics.find((x) => x.id === id);
  if (!t || !t.next) return;
  if (answer === 'yes') {
    t.step += 1;
    t.history.push({ day: today(), step: t.step });
    t.next = t.step >= REVIEW_DAYS.length ? null : addDays(today(), REVIEW_DAYS[t.step] - REVIEW_DAYS[t.step - 1]);
  } else {
    if (answer === 'no') t.step = 0;
    t.history.push({ day: today(), step: t.step });
    t.next = addDays(today(), 1); // try again tomorrow
  }
  if (data.timer?.id === id) data.timer = null;
  save();
  render();
}

const dueTopics = () => data.topics.filter((t) => t.next && t.next <= today()).sort((a, b) => a.next.localeCompare(b.next));

function answerButtons(id) {
  return [['I recalled it', 'yes', 'primary'], ['Partly', 'partly', ''], ['I forgot', 'no', '']].map(([label, answer, className]) =>
    el('button', { type: 'button', textContent: label, className, onclick: () => result(id, answer) }));
}

function drawDue() {
  const list = dueTopics();
  $('due').replaceChildren(...(list.length ? list.map((t) => {
    const late = between(t.next, today());
    return el('li', {},
      el('span', { className: 'what' }, el('b', { textContent: `${t.subject}: ${t.topic}` }),
        el('small', { className: late ? 'late' : 'muted', textContent: late ? `${late} day${late > 1 ? 's' : ''} overdue` : 'Due today' })),
      el('button', { type: 'button', textContent: `Start ${RECALL_MINUTES}-min recall`, onclick: () => {
        data.timer = { id: t.id, ends: Date.now() + RECALL_MINUTES * 60000 };
        save(); drawTimer(); $('timer').scrollIntoView({ block: 'center' });
      } }),
      ...answerButtons(t.id));
  }) : [el('li', { className: 'muted', textContent: 'Nothing to recall right now.' })]));
}

let timerFor = null;
function drawTimer() {
  const running = data.timer && data.topics.find((t) => t.id === data.timer.id);
  $('timer').hidden = !running;
  if (!running) { timerFor = null; return; }
  if (timerFor !== data.timer.ends) {
    timerFor = data.timer.ends;
    $('timer').replaceChildren(el('strong', { id: 'clock' }),
      el('span', { textContent: `Close your book and write what you remember about ${running.topic}.` }),
      ...answerButtons(running.id));
  }
  const left = Math.max(0, Math.ceil((data.timer.ends - Date.now()) / 1000));
  $('clock').textContent = left ? `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}` : 'Time is up';
}

// ---------- alerts (only while EXMIFY is open) ----------
async function alertIfDue() {
  const count = dueTopics().length;
  document.title = count ? `(${count}) Study plan | EXMIFY` : 'Study plan | EXMIFY';
  if (!count || data.notified === today() || globalThis.Notification?.permission !== 'granted') return;
  const options = { body: `${count} topic${count > 1 ? 's' : ''} waiting. Ten minutes now saves an hour later.` };
  try {
    const worker = await navigator.serviceWorker?.getRegistration();
    if (worker) await worker.showNotification('Time to recall', options);
    else new Notification('Time to recall', options);
    data.notified = today();
    save();
  } catch { /* the list on this page still shows them */ }
}

// ---------- notifications when EXMIFY is closed ----------
const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
const installed = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;

const subscription = async () => (await (await navigator.serviceWorker?.getRegistration())?.pushManager?.getSubscription()) || null;

async function sendPlan(sub, test = false) {
  return api('/api/push/', { subscription: sub.toJSON(), dates: data.topics.map((t) => t.next).filter(Boolean), test });
}

let syncTimer;
function syncPush() {
  clearTimeout(syncTimer);
  syncTimer = setTimeout(async () => {
    try {
      const sub = await subscription();
      if (sub) await sendPlan(sub);
    } catch { /* tried again the next time the page is used */ }
  }, 800);
}

async function subscribePush() {
  const { key } = await api('/api/push/');
  if (!key) throw new Error('Notifications are not set up on the server yet.');
  const worker = await navigator.serviceWorker.ready;
  await (await worker.pushManager.getSubscription())?.unsubscribe();
  const bytes = Uint8Array.from(atob(key.replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));
  const sub = await worker.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: bytes });
  return sendPlan(sub, true);
}

$('alerts').onclick = async () => {
  const note = (text) => { $('alertNote').textContent = text; };
  if (isIOS && !installed) { note('On iPhone or iPad, first tap "Install app" (add to Home Screen), open EXMIFY from there, then turn on alerts.'); return; }
  if (!globalThis.Notification || !('PushManager' in window)) { note('This browser has no alerts. Use the phone calendar button below.'); return; }
  if ((await Notification.requestPermission()) !== 'granted') { note('Alerts are blocked. Allow notifications in your browser settings.'); return; }
  note('Turning on alerts...');
  try {
    const answer = await subscribePush();
    note(answer.test_sent ? 'Alerts are on. A test notification is on its way.' : 'Alerts are on.');
  } catch (error) {
    note(error.status === 403 ? 'Log in first, then turn on alerts.' : error.message || 'Could not turn on alerts.');
  }
  data.notified = '';
  alertIfDue();
};

// ---------- forgetting curve ----------
function drawGraph() {
  $('pick').replaceChildren(...data.topics.map((t) => el('option', { value: t.id, textContent: `${t.subject}: ${t.topic}` })));
  const t = data.topics.find((x) => x.id === selected) ?? data.topics.at(-1);
  selected = t?.id ?? null;
  if (t) $('pick').value = t.id;
  $('pick').hidden = $('ics').hidden = $('remove').hidden = !t;

  // Reviews already done, then the planned ones assuming each goes well.
  const points = t ? t.history.map((h) => ({ x: between(t.date, h.day), step: h.step })) : [{ x: 0, step: 0 }];
  if (!t) REVIEW_DAYS.forEach((d, i) => points.push({ x: d, step: i + 1 }));
  else for (let day = t.next, step = t.step; day && step < REVIEW_DAYS.length; step += 1) {
    points.push({ x: between(t.date, day), step: step + 1 });
    day = step + 1 < REVIEW_DAYS.length ? addDays(day, REVIEW_DAYS[step + 1] - REVIEW_DAYS[step]) : null;
  }
  const end = Math.max(35, points.at(-1).x + 5);
  const X = (d) => 36 + (d / end) * 550;
  const Y = (r) => 12 + (1 - r) * 190;
  const curve = (from, to, strength) => {
    let path = '';
    for (let i = 0; i <= 30; i += 1) {
      const d = from + ((to - from) * i) / 30;
      path += `${i ? 'L' : 'M'}${X(d).toFixed(1)} ${Y(Math.exp(-(d - from) / strength)).toFixed(1)}`;
    }
    return path;
  };
  let solid = '';
  points.forEach((p, i) => {
    const next = points[i + 1]?.x ?? end;
    const part = curve(p.x, next, STRENGTH[p.step]);
    solid += i ? `L${part.slice(1)}` : part; // the upward line is the review
  });
  const grid = [0, 0.5, 1].map((r) => `<path d="M36 ${Y(r)}H586" stroke="#e3e8ef"/><text x="0" y="${Y(r) + 4}">${r * 100}%</text>`).join('');
  const ticks = [0, 3, 7, 30].map((d) => `<text x="${X(d)}" y="222" text-anchor="middle">${d}</text>`).join('');
  const now = t ? between(t.date, today()) : -1;
  // Only numbers go into this markup, never the topic name.
  $('graph').innerHTML = `<svg viewBox="0 0 600 240" role="img" aria-label="Estimated memory over ${end} days, with and without reviews">
    ${grid}${ticks}<text x="586" y="237" text-anchor="end">days since studying</text>
    <path d="${curve(0, end, STRENGTH[0])}" fill="none" stroke="#94a3b8" stroke-width="2" stroke-dasharray="6 5"/>
    <path d="${solid}" fill="none" stroke="#18f" stroke-width="2.5"/>
    ${now >= 0 && now <= end ? `<path d="M${X(now)} 12V202" stroke="#172033" stroke-dasharray="2 3"/><text x="${X(now) + 4}" y="22">today</text>` : ''}
  </svg>`;
}

// ---------- phone calendar file ----------
$('ics').onclick = () => {
  const lines = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//EXMIFY//Study//EN'];
  const stamp = new Date().toISOString().replace(/[-:]|\.\d+/g, '');
  for (const t of data.topics) {
    for (let day = t.next, step = t.step; day && step < REVIEW_DAYS.length; step += 1) {
      const name = `Recall ${t.subject}: ${t.topic}`.replace(/[\\;,]/g, '\\$&');
      lines.push('BEGIN:VEVENT', `UID:${t.id}-${step}@exmify`, `DTSTAMP:${stamp}`, `DTSTART:${day.replaceAll('-', '')}T200000`,
        'DURATION:PT10M', `SUMMARY:${name}`, 'BEGIN:VALARM', 'ACTION:DISPLAY', 'DESCRIPTION:Recall', 'TRIGGER:PT0S', 'END:VALARM', 'END:VEVENT');
      day = step + 1 < REVIEW_DAYS.length ? addDays(day, REVIEW_DAYS[step + 1] - REVIEW_DAYS[step]) : null;
    }
  }
  lines.push('END:VCALENDAR');
  const link = el('a', { href: URL.createObjectURL(new Blob([lines.join('\r\n')], { type: 'text/calendar' })), download: 'exmify-reviews.ics' });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};

// ---------- calendar and priority ----------
function drawWeek() {
  const now = (new Date().getDay() + 1) % 7; // Saturday first
  $('week').replaceChildren(...DAYS.map((name, i) => el('li', {},
    el('button', { type: 'button', className: i === now ? 'today' : '', onclick: () => editDay(i) },
      el('b', { textContent: name.slice(0, 3) }), ...data.week[i].map((s) => el('span', { textContent: s }))))));
}

function editDay(i) {
  $('dayTitle').textContent = DAYS[i];
  $('dayChoices').replaceChildren(...SUBJECTS.map((s) =>
    el('label', {}, el('input', { type: 'checkbox', value: s, checked: data.week[i].includes(s) }), ` ${s}`)));
  const dialog = $('dayDialog');
  dialog.returnValue = '';
  dialog.onclose = () => {
    if (dialog.returnValue !== 'save') return;
    data.week[i] = [...$('dayChoices').querySelectorAll('input:checked')].map((box) => box.value);
    save(); drawWeek();
  };
  dialog.showModal();
}

const ADVICE = {
  Bangla: 'recall the writer and main idea, then write one CQ to time.',
  English: 'one passage, then grammar exercises and a short piece of writing.',
  ICT: 'practise number conversion, logic gates and code by hand.',
};

function drawPriority() {
  $('weak').replaceChildren(...Object.keys(data.weak).map((s) => el('label', {}, `${s} `,
    el('select', { onchange: (e) => { data.weak[s] = Number(e.target.value); save(); drawOrder(); } },
      ...[1, 2, 3, 4, 5].map((n) => el('option', { value: n, selected: data.weak[s] === n, textContent: n === 1 ? '1 (strong)' : n === 5 ? '5 (weak)' : n }))))));
  drawOrder();
}

function drawOrder() {
  $('order').replaceChildren(...Object.entries(data.weak).sort((a, b) => b[1] - a[1])
    .map(([s]) => el('li', {}, el('b', { textContent: `${s}: ` }), ADVICE[s])));
}

// ---------- start ----------
function render() { drawDue(); drawTimer(); drawGraph(); alertIfDue(); }

$('add').subject.append(...SUBJECTS.slice(0, 7).map((s) => el('option', { textContent: s })));
$('add').date.value = $('add').date.max = today();
$('add').onsubmit = (event) => {
  event.preventDefault();
  const { subject, topic, date } = event.target;
  if (!topic.value.trim() || date.value > today()) return;
  selected = `${Date.now()}`;
  data.topics.push({ id: selected, subject: subject.value, topic: topic.value.trim(), date: date.value,
    step: 0, next: addDays(date.value, 1), history: [{ day: date.value, step: 0 }] });
  topic.value = '';
  save(); render();
};
$('pick').onchange = () => { selected = $('pick').value; drawGraph(); };
$('remove').onclick = () => {
  if (!confirm('Delete this topic and its reviews?')) return;
  data.topics = data.topics.filter((t) => t.id !== selected);
  if (data.timer?.id === selected) data.timer = null;
  selected = null;
  save(); render();
};

drawWeek();
drawPriority();
render();
syncPush();
setInterval(drawTimer, 500);
let shownDay = today();
setInterval(() => { if (today() !== shownDay) { shownDay = today(); drawWeek(); drawDue(); drawGraph(); } alertIfDue(); }, 60000);
