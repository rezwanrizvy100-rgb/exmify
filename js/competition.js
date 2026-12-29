import { api } from './api.js';

const $ = (id) => document.getElementById(id);
const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, (character) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
})[character]);

function renderLeaderboard(entries) {
  const list = $('leaderboardList');
  list.innerHTML = entries.length ? entries.map((entry) => `
    <li class="leaderboard-row ${entry.is_me ? 'is-me' : ''}">
      <span class="leaderboard-rank">${entry.rank}</span>
      <span class="leaderboard-name">${escapeHtml(entry.name)}${entry.is_me ? ' <small>(you)</small>' : ''}</span>
      <strong class="leaderboard-xp">${Number(entry.xp).toLocaleString()} XP</strong>
    </li>`).join('') : '<li class="competition-empty">No students on the board yet.</li>';
}

function renderBattles(battles) {
  const list = $('battleList');
  if (!battles.length) {
    list.innerHTML = '<p class="competition-empty">No battles yet. Send your first challenge.</p>';
    return;
  }
  list.innerHTML = battles.map((battle) => {
    const heading = battle.status === 'pending'
      ? (battle.incoming ? `${escapeHtml(battle.opponent_name)} challenged you` : `Waiting for ${escapeHtml(battle.opponent_name)}`)
      : `${escapeHtml(battle.opponent_name)} · ${escapeHtml(battle.exam_title)}`;
    let detail = `${escapeHtml(battle.subject)} · ${escapeHtml(battle.exam_title)}`;
    let actions = '';
    if (battle.status === 'pending' && battle.incoming) {
      actions = `<div class="battle-actions"><button class="competition-button" data-action="accept" data-id="${battle.id}">Accept</button><button class="competition-button quiet" data-action="decline" data-id="${battle.id}">Decline</button></div>`;
      detail = `${escapeHtml(battle.subject)} · Open exam`;
    } else if (battle.status === 'active') {
      const done = battle.my_status && battle.my_status !== 'in_progress';
      detail = done ? `Your score: ${escapeHtml(battle.my_score)} · Waiting for opponent` : `${escapeHtml(battle.subject)} · Take the same exam to compete`;
      if (!done) actions = `<a class="competition-button" href="exam.html?id=${battle.exam_id}&amp;battle=${battle.id}">Start battle</a>`;
    } else if (battle.status === 'completed') {
      detail = battle.result === 'draw'
        ? `Draw · ${escapeHtml(battle.my_score)}–${escapeHtml(battle.opponent_score)} · +10 XP each`
        : `${battle.result === 'win' ? 'You won' : `${escapeHtml(battle.opponent_name)} won`} · ${escapeHtml(battle.my_score)}–${escapeHtml(battle.opponent_score)}${battle.result === 'win' ? ' · +25 XP' : ''}`;
    } else if (battle.status === 'declined') {
      detail = 'Challenge declined';
    }
    const label = { pending: 'Pending', active: 'In progress', completed: 'Finished', declined: 'Declined' }[battle.status] || battle.status;
    return `<article class="battle-row"><div class="battle-row-top"><strong>${heading}</strong><span class="battle-status ${battle.status}">${label}</span></div><p>${detail}</p>${actions}</article>`;
  }).join('');
}

async function loadCompetition() {
  try {
    const [profile, board, battles] = await Promise.all([
      api('/api/profile/'), api('/api/leaderboard/'), api('/api/battles/'),
    ]);
    $('studentXp').textContent = `${Number(profile.xp || 0).toLocaleString()} XP`;
    renderLeaderboard(board.entries || []);
    renderBattles(battles || []);
  } catch (error) {
    $('leaderboardList').innerHTML = '<li class="competition-empty">Could not load the leaderboard.</li>';
    $('battleList').innerHTML = `<p class="competition-empty">${escapeHtml(error.message)}</p>`;
  }
}

async function loadBattleExams() {
  const select = $('battleExam');
  try {
    const exams = await api('/api/exams/');
    const available = exams.filter((exam) => exam.status === 'live'
      && ['bank', 'mcq_paper'].includes(exam.paper_type));
    select.replaceChildren(new Option('Choose an open exam', ''), ...available.map((exam) =>
      new Option(`${exam.title} · ${exam.subject}`, String(exam.id))));
    if (!available.length) {
      select.replaceChildren(new Option('No open MCQ exams right now', ''));
      $('battleSubmit').disabled = true;
    }
  } catch {
    select.replaceChildren(new Option('Could not load exams', ''));
    $('battleSubmit').disabled = true;
  }
}

$('battleForm').addEventListener('submit', async (event) => {
  event.preventDefault();
  const message = $('battleMessage');
  const button = $('battleSubmit');
  button.disabled = true;
  message.textContent = 'Sending challenge…';
  try {
    const battle = await api('/api/battles/', {
      opponent_id: $('battleOpponent').value.trim(),
      exam_id: Number($('battleExam').value),
    });
    message.textContent = `Challenge sent to ${battle.opponent_name}.`;
    $('battleOpponent').value = '';
    await loadCompetition();
  } catch (error) {
    message.textContent = error.message;
  } finally {
    button.disabled = $('battleExam').options.length < 2;
  }
});

$('battleList').addEventListener('click', async (event) => {
  const button = event.target.closest('[data-action]');
  if (!button) return;
  button.disabled = true;
  const action = button.dataset.action;
  try {
    await api(`/api/battles/${button.dataset.id}/${action}/`, {});
    $('battleMessage').textContent = action === 'accept' ? 'Battle accepted. You can start now.' : 'Challenge declined.';
    await loadCompetition();
  } catch (error) {
    $('battleMessage').textContent = error.message;
    button.disabled = false;
  }
});

await Promise.all([loadBattleExams(), loadCompetition()]);
