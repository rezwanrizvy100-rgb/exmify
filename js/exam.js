import { api, ApiError } from './api.js';
import { createAutosave } from './answers.js';
import { createCountdown } from './timer.js';
import { createPaper } from './paper.js';

const $ = (id) => document.getElementById(id);
const params = new URLSearchParams(location.search);
const examId = Number(params.get('id') ?? params.get('exam'));
const battleId = Number(params.get('battle')) || null;

// Set by the dashboard's "Start exam?" dialog, so students are not asked twice. Used once.
let confirmed = false;
try {
  confirmed = sessionStorage.getItem('exmify:start') === String(examId);
  sessionStorage.removeItem('exmify:start');
} catch { /* the page will simply ask again */ }

let paper = null;
let index = 0;
let autosave = null;
let paperView = null;   // set for uploaded question papers
let submitting = false;
let retryTimer = 0;
const announced = new Set();
const countdown = createCountdown(showTime);

// ---------- small helpers ----------

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

const when = (iso) => new Date(iso).toLocaleString('en-GB', {
  timeZone: 'Asia/Dhaka', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', hour12: true,
});

// ---------- panel screens ----------

function showPanel(title, ...content) {
  $('room').hidden = true;
  $('panel').hidden = false;
  $('panel').replaceChildren(el('h1', { textContent: title }), ...content);
}

const dashboardLink = () => el('a', { className: 'btn', href: 'dashboard.html', textContent: 'Back to dashboard' });
const actions = (...items) => el('div', { className: 'actions' }, ...items);
const button = (label, onclick, primary = true) =>
  el('button', { type: 'button', className: primary ? 'btn btn-primary' : 'btn', textContent: label, onclick });
const text = (value) => el('p', { textContent: value });

function showError(error) {
  if (error.signedOut) return location.assign('login.html');
  const message = error.status === 404 ? 'This exam could not be found.' : error.message;
  showPanel('Something went wrong', text(message), actions(button('Try again', load), dashboardLink()));
}

function showIntro(exam) {
  const facts = el('dl', {}, ...[
    ['Duration', `${exam.minutes} minutes`],
    ['Questions', `${exam.question_count} ${exam.paper_type === 'cq_paper' ? 'CQ' : 'MCQ'}`],
    ['Opens', when(exam.opens)],
    ['Closes', when(exam.closes)],
  ].map(([k, v]) => el('div', {}, el('dt', { textContent: k }), el('dd', { textContent: v }))));
  const subject = el('p', { className: 'muted', textContent: exam.subject });

  if (exam.attempt) {
    if (exam.attempt.status === 'in_progress') {
      showPanel(exam.title, subject, facts, text('Your exam is running and the timer has not stopped.'),
        actions(button('Resume exam', start), dashboardLink()));
    } else {
      showPanel(exam.title, subject, facts, text('You have already submitted this exam.'),
        actions(button('View result', () => viewResult(exam.attempt.id)), dashboardLink()));
    }
  } else if (exam.status === 'upcoming') {
    showPanel(exam.title, subject, facts, text(`This exam unlocks on ${when(exam.opens)}.`), actions(dashboardLink()));
    // Check again when it should open (at most every 10 minutes).
    setTimeout(load, Math.min(exam.opens_in_seconds + 1, 600) * 1000);
  } else if (exam.status === 'previous') {
    showPanel(exam.title, subject, facts, text('This exam has closed.'), actions(dashboardLink()));
  } else {
    const rules = [text('The timer starts as soon as you begin and cannot be paused.')];
    if (exam.paper_type === 'cq_paper') {
      rules.push(text('Write your answers on paper, then photograph and upload each page before the time ends.'));
    }
    if (exam.closes_in_seconds < exam.minutes * 60) {
      rules.push(el('p', { className: 'notice', textContent:
        `The exam window closes soon. You will have only about ${Math.ceil(exam.closes_in_seconds / 60)} minutes.` }));
    }
    showPanel(exam.title, subject, facts, el('h2', { textContent: 'Start Exam?' }), ...rules,
      actions(button('Start exam', start), dashboardLink()));
  }
}

function showResult(result) {
  countdown.stop();
  clearTimeout(retryTimer);
  autosave?.stop();
  autosave = null;
  paper = null;
  if ($('confirm').open) $('confirm').close('no');

  const content = [el('p', { className: 'muted', textContent: result.title })];
  if (result.score === null) content.push(text('Your result is not available yet.'));
  else content.push(el('p', { className: 'score', textContent: `${Number(result.score)} / ${result.total_marks}` }));
  if (result.xp_earned) content.push(text(`You earned ${result.xp_earned} XP for this exam.`));
  content.push(text(result.kind === 'cq_paper'
    ? `You uploaded ${result.answered} ${result.answered === 1 ? 'page' : 'pages'}.`
    : `You answered ${result.answered} of ${result.count} questions.`), actions(dashboardLink()), ...answerSheet(result.solution));
  showPanel('Exam submitted', ...content);
}

function answerSheet(solution) {
  if (!solution?.exists) return [];
  const heading = el('h2', { textContent: 'Answer sheet' });
  if (!solution.took_part) return [heading, text('Only students who hand in answers can see the answer sheet.')];
  if (!solution.pages.length) return [heading, text(`It unlocks here after ${when(solution.opens)}.`)];
  return [heading, text('Tap a page to open or save it.'), ...solution.pages.map((url, i) =>
    el('a', { href: url, target: '_blank', className: 'solution' }, el('img', { src: url, alt: `Answer sheet, page ${i + 1}` })))];
}

async function viewResult(attemptId) {
  try {
    showResult(await api(`/api/attempts/${attemptId}/`));
  } catch (error) {
    showError(error);
  }
}

// ---------- loading and starting ----------

async function load() {
  if (!Number.isInteger(examId) || examId < 1) {
    return showPanel('No exam selected', text('Choose an exam from your dashboard.'), actions(dashboardLink()));
  }
  try {
    const exam = await api(`/api/exams/${examId}/`);
    const startNow = confirmed && exam.status === 'live' && !exam.attempt;
    confirmed = false;
    if (startNow) return start();
    if (exam.attempt && exam.attempt.status !== 'in_progress') return viewResult(exam.attempt.id);
    showIntro(exam);
  } catch (error) {
    showError(error);
  }
}

async function start(event) {
  if (event) event.target.disabled = true;
  try {
    const data = await api(`/api/exams/${examId}/start/`, battleId ? { battle_id: battleId } : {});
    if (data.status !== 'in_progress') return showResult(data);
    openRoom(data);
  } catch (error) {
    showError(error);
  }
}

function openRoom(data) {
  paper = data;
  autosave = createAutosave(paper.attempt_id, {
    onSaving: () => { $('save-state').textContent = 'Saving…'; },
    onSaved: (reply) => {
      notice('');
      $('save-state').textContent = 'All answers saved';
      countdown.set(reply.remaining_seconds);
    },
    onError: (error) => {
      if (error.status === 409 && error.data.status) return showResult(error.data);
      $('save-state').textContent = 'Not saved yet';
      notice(error.signedOut
        ? 'You were signed out. Log in again in a new tab, then return here. Do not close this page.'
        : 'Your latest answers are not saved yet. Trying again. Check your connection.');
    },
  });
  // Restore choices that were made but never reached the server (lost connection, reload).
  const pending = autosave.pending();
  for (const q of paper.questions) {
    if (q.id in pending) q.selected = pending[q.id];
  }
  for (const id of Object.keys(pending)) {
    if (!paper.questions.some((q) => q.id === Number(id))) delete pending[id];
  }

  $('panel').hidden = true;
  $('room').hidden = false;
  $('title').textContent = paper.title;
  $('save-state').textContent = 'All answers saved';
  $('submit').disabled = false;

  const uploaded = paper.kind !== 'bank';
  $('bank-room').hidden = uploaded;
  $('paper-room').hidden = !uploaded;
  if (uploaded) {
    paperView = createPaper(paper, {
      onChoose: choose,
      onClosed: showResult,
      onChange: refresh,
      notice,
    });
    refresh();
    countdown.set(paper.remaining_seconds);
    autosave.flush();
    return;
  }
  $('numbers').replaceChildren(...paper.questions.map((_, i) =>
    el('li', {}, el('button', { type: 'button', textContent: i + 1, onclick: () => go(i) }))));
  go(0);
  countdown.set(paper.remaining_seconds);
  autosave.flush();
}

// ---------- the paper ----------

function go(i) {
  index = Math.min(Math.max(i, 0), paper.questions.length - 1);
  const q = paper.questions[index];
  const options = q.options.map((option) => el('label', { className: 'option' },
    el('input', { type: 'radio', name: 'option', value: option.id, checked: q.selected === option.id,
      onchange: () => choose(q, option.id) }),
    el('span', { textContent: option.text })));

  $('question').replaceChildren(el('fieldset', {},
    el('legend', {},
      el('span', { className: 'meta' },
        el('span', { textContent: `Question ${index + 1} of ${paper.questions.length}` }),
        el('span', { textContent: `${q.marks} ${q.marks === 1 ? 'mark' : 'marks'}` })),
      el('span', { className: 'stem', textContent: q.text })),
    ...options));
  refresh();
}

function refresh() {
  if (paper.kind !== 'bank') {
    if (!paperView) return; // still being built
    $('progress').textContent = paperView.progress();
    if (paper.kind === 'cq_paper') $('save-state').textContent = 'Pages save as you upload';
    return;
  }
  const answered = paper.questions.filter((q) => q.selected !== null).length;
  $('progress').textContent = `${answered}/${paper.questions.length} answered`;
  [...$('numbers').querySelectorAll('button')].forEach((node, i) => {
    const done = paper.questions[i].selected !== null;
    node.classList.toggle('done', done);
    node.setAttribute('aria-label', `Question ${i + 1}, ${done ? 'answered' : 'not answered'}`);
    node.toggleAttribute('aria-current', i === index);
  });
  $('prev').disabled = index === 0;
  $('next').disabled = index === paper.questions.length - 1;
  $('clear').disabled = paper.questions[index].selected === null;
}

function choose(question, optionId) {
  if (countdown.isOver() || submitting) return;
  question.selected = optionId;
  refresh();
  autosave.set(question.id, optionId);
}

function notice(message) {
  $('notice').textContent = message;
  $('notice').hidden = !message;
}

// ---------- timer ----------

function showTime(left) {
  if (!paper) return;
  const h = Math.floor(left / 3600);
  const mm = String(Math.floor(left / 60) % 60).padStart(2, '0');
  const ss = String(left % 60).padStart(2, '0');
  $('time').textContent = h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
  $('timer').classList.toggle('low', left <= 60);
  for (const mark of [300, 60]) {
    if (left <= mark && left > mark - 5 && !announced.has(mark)) {
      announced.add(mark);
      $('announce').textContent = `${mark / 60} ${mark === 60 ? 'minute' : 'minutes'} remaining`;
    }
  }
  if (left === 0 && !submitting) submit(true);
}

// The device may have slept: ask the server how much time is really left.
async function resync() {
  if (!paper || submitting || document.visibilityState !== 'visible') return;
  try {
    const data = await api(`/api/attempts/${paper.attempt_id}/`);
    if (!paper) return;
    if (data.status !== 'in_progress') return showResult(data);
    countdown.set(data.remaining_seconds);
    autosave.flush();
  } catch { /* the next save or submit reports connection problems */ }
}

// ---------- submit ----------

async function submit(timeUp = false) {
  if (!paper || submitting) return;
  submitting = true;
  autosave.pause();
  if ($('confirm').open) $('confirm').close('no');
  $('submit').disabled = true;
  $('paper-side').inert = true;
  $('question').querySelectorAll('input').forEach((input) => { input.disabled = true; });
  $('save-state').textContent = timeUp ? 'Time is up. Submitting…' : 'Submitting…';
  try {
    const result = await api(`/api/attempts/${paper.attempt_id}/submit/`, { answers: autosave.pending() });
    submitting = false;
    showResult(result);
  } catch (error) {
    submitting = false;
    const reason = error instanceof ApiError && error.signedOut
      ? 'You were signed out. Log in again in a new tab.'
      : error.message;
    if (countdown.isOver()) {
      notice(`Time is up. ${reason} Trying again. Answers already saved are safe.`);
      // showTime() would retry at once, so hold it off for a few seconds.
      submitting = true;
      retryTimer = setTimeout(() => { submitting = false; submit(true); }, 4000);
    } else {
      notice(`Not submitted. ${reason}`);
      $('submit').disabled = false;
      $('save-state').textContent = 'Not submitted';
      $('paper-side').inert = false;
      if (!paperView) go(index);
      autosave.resume(4000);
    }
  }
}

// ---------- wiring ----------

$('prev').onclick = () => go(index - 1);
$('next').onclick = () => go(index + 1);
$('clear').onclick = () => {
  choose(paper.questions[index], null);
  go(index);
};
$('question').onsubmit = (event) => event.preventDefault();
$('submit').onclick = () => {
  if (paperView?.busy()) return notice('Wait until your photos finish uploading.');
  const left = paper.questions.filter((q) => q.selected === null).length;
  const summary = paper.kind === 'cq_paper'
    ? (paper.photos.length ? `You have uploaded ${paper.photos.length} ${paper.photos.length === 1 ? 'page' : 'pages'}. ` : 'You have not uploaded any pages. ')
    : left ? `${left} ${left === 1 ? 'question is' : 'questions are'} not answered. `
      : 'You have answered every question. ';
  $('confirm-text').textContent = summary + 'You cannot change answers after submitting.';
  $('confirm').returnValue = 'no';
  $('confirm').showModal();
};
$('confirm').addEventListener('close', () => {
  if ($('confirm').returnValue === 'yes') submit();
});
document.addEventListener('visibilitychange', resync);
window.addEventListener('online', resync);
window.addEventListener('beforeunload', (event) => {
  if (autosave && Object.keys(autosave.pending()).length) event.preventDefault();
});

load();
