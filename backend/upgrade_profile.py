"""Modern profile settings. Put in E:\\EXMIFY\\backend and run: python upgrade_profile.py"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
SITE = BACKEND.parent

AVATAR = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96">
  <rect width="96" height="96" fill="#e8edf3"/>
  <circle cx="48" cy="37" r="17" fill="#98a2b3"/>
  <path d="M16 96c0-19 14-32 32-32s32 13 32 32z" fill="#98a2b3"/>
</svg>
'''

HTML = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Settings | EXMIFY</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="css/variables.css">
<link rel="stylesheet" href="css/global.css">
<link rel="stylesheet" href="css/components.css">
<style>
  .wrap { max-width: 640px; margin: 0 auto; padding: 20px 14px 40px; }
  .panel-box { border: 1px solid var(--border); border-radius: 16px; background: #fff; padding: 20px; margin-bottom: 14px; }
  .top { text-align: center; }
  .pic { position: relative; width: 112px; height: 112px; margin: 0 auto 10px; }
  .pic img { width: 112px; height: 112px; border-radius: 50%; object-fit: cover; }
  .cam { position: absolute; right: 0; bottom: 0; width: 38px; height: 38px; border-radius: 50%; border: 3px solid #fff; background: #1677ff; color: #fff; display: grid; place-items: center; cursor: pointer; }
  .hidden-input { position: absolute; opacity: 0; width: 1px; height: 1px; }
  .hidden-input:focus-visible + .cam { outline: 3px solid #101828; }
  .muted { color: var(--muted); font-size: 14px; }
  .chips { display: flex; justify-content: center; gap: 8px; flex-wrap: wrap; margin-top: 10px; }
  .chip { background: var(--soft); border-radius: 99px; padding: 6px 12px; font-size: 13px; }
  .switcher { display: flex; gap: 4px; background: var(--soft); border-radius: 12px; padding: 4px; margin-bottom: 14px; }
  .switcher button { flex: 1; border: 0; background: none; border-radius: 9px; padding: 9px; font: inherit; font-weight: 600; color: var(--muted); cursor: pointer; }
  .switcher button[aria-selected="true"] { background: #fff; color: #1677ff; box-shadow: 0 1px 4px rgba(16,24,40,.12); }
  .form label { display: block; font-weight: 600; font-size: 14px; margin: 14px 0 6px; }
  .form input:not([type="checkbox"]), .form select, .form textarea { width: 100%; padding: 11px 12px; border: 1px solid var(--border); border-radius: 10px; font: inherit; background: #fff; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 0 12px; }
  @media (max-width: 520px) { .two { grid-template-columns: 1fr; } }
  .full { width: 100%; margin-top: 16px; }
  .text-btn { background: none; border: 0; color: var(--muted); text-decoration: underline; cursor: pointer; }
</style>
</head>
<body>
<header class="navbar"><div class="nav-inner">
  <a href="index.html" class="logo">EXMIFY</a>
  <div class="nav-right"><a class="profile-link" href="dashboard.html">Dashboard</a> <a class="profile-link" href="community.html">Community</a></div>
</div></header>
<main class="wrap">
  <p id="status" role="status">Loading...</p>
  <div id="content" hidden>
    <section class="panel-box top">
      <div class="pic">
        <img id="avatar" src="assets/images/default-avatar.svg" alt="Your profile picture">
        <input class="hidden-input" id="photoInput" type="file" accept="image/jpeg,image/png" aria-label="Change profile picture">
        <label class="cam" for="photoInput" title="Change picture"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 7h3l2-3h6l2 3h3v13H4z"/><circle cx="12" cy="13" r="4"/></svg></label>
      </div>
      <h2 id="name"></h2>
      <p class="muted">ID: <span id="studentId"></span></p>
      <p class="muted" id="bioText"></p>
      <div class="chips">
        <span class="chip">Exams taken: <b id="taken"></b></span>
        <span class="chip">Joined <b id="joined"></b></span>
      </div>
      <p id="photoMessage" class="muted" role="status"></p>
      <button class="text-btn" type="button" id="photoRemove" hidden>Remove picture</button>
    </section>

    <div class="switcher" role="tablist">
      <button type="button" role="tab" data-tab="about" aria-selected="true">About me</button>
      <button type="button" role="tab" data-tab="security" aria-selected="false">Security</button>
    </div>

    <section class="panel-box" data-panel="about">
      <form id="nameForm" class="form">
        <label for="full_name">Full name</label>
        <input id="full_name" name="full_name" autocomplete="name" minlength="2" maxlength="120" required>
        <div class="two">
          <div><label for="group">Group</label>
            <select id="group" name="group">
              <option value="">Not selected</option><option value="science">Science</option>
              <option value="arts">Arts</option><option value="commerce">Commerce</option>
            </select></div>
          <div><label for="gender">Gender</label>
            <select id="gender" name="gender">
              <option value="">Not selected</option><option value="male">Male</option>
              <option value="female">Female</option><option value="private">Prefer not to say</option>
            </select></div>
        </div>
        <label for="college">College</label>
        <input id="college" name="college" maxlength="120">
        <label for="bio">Short bio <span class="muted" id="bioCount"></span></label>
        <textarea id="bio" name="bio" rows="3" maxlength="200"></textarea>
        <p class="message" role="status"></p>
        <button class="btn btn-primary full" type="submit">Save changes</button>
      </form>
    </section>

    <section class="panel-box" data-panel="security" hidden>
      <form id="passwordForm" class="form">
        <label for="current">Current password</label>
        <input id="current" name="current" type="password" autocomplete="current-password" required>
        <label for="new">New password (at least 8 characters)</label>
        <input id="new" name="new" type="password" autocomplete="new-password" minlength="8" required>
        <p class="muted" id="strength" role="status"></p>
        <label><input type="checkbox" id="showPasswords"> Show passwords</label>
        <p class="message" role="status"></p>
        <button class="btn btn-primary full" type="submit">Change password</button>
      </form>
      <button class="btn full" id="logout" type="button">Log out</button>
    </section>
  </div>
</main>
<script type="module" src="js/profile.js"></script>
</body>
</html>
'''

JS = '''import { api } from './api.js';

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
'''

VALIDATE = """        gender = str(request.data.get('gender', request.user.gender))
        if gender not in ['', 'male', 'female', 'private']:
            return Response({'error': 'Choose a gender from the list.'}, status=400)
        college = ' '.join(str(request.data.get('college', request.user.college)).split())
        bio = str(request.data.get('bio', request.user.bio)).strip()
        if len(college) > 120 or len(bio) > 200:
            return Response({'error': 'College or bio is too long.'}, status=400)
        request.user.gender, request.user.college, request.user.bio = gender, college, bio
"""

PATHS = {'models': BACKEND / 'core/models.py', 'views': BACKEND / 'core/views.py',
         'page': SITE / 'profile.html', 'js': SITE / 'js/profile.js'}
code = {name: path.read_text(encoding='utf-8') for name, path in PATHS.items()}
if 'gender' in code['models']:
    sys.exit('Already upgraded. Nothing changed.')
problems = []


def edit(name, old, new):
    if code[name].count(old) != 1:
        problems.append(f'{name}: could not find {old!r}')
    code[name] = code[name].replace(old, new, 1)


if 'photoInput' not in code['page']:
    problems.append('page: run add_profile_photo.py first')
edit('models', '    photo = models.BinaryField(null=True, blank=True)',
     "    gender = models.CharField(max_length=10, blank=True, choices=[\n"
     "        ('male', 'Male'), ('female', 'Female'), ('private', 'Prefer not to say')])\n"
     "    college = models.CharField(max_length=120, blank=True)\n"
     "    bio = models.CharField(max_length=200, blank=True)\n"
     '    photo = models.BinaryField(null=True, blank=True)')
edit('views', "        'group': student.group,\n", "        'group': student.group,\n"
     "        'gender': student.gender,\n        'college': student.college,\n        'bio': student.bio,\n")
edit('views', '        request.user.full_name = name\n', VALIDATE + '        request.user.full_name = name\n')
edit('views', "update_fields=['full_name', 'group']", "update_fields=['full_name', 'group', 'gender', 'college', 'bio']")

if problems:
    print('Nothing was changed. Send these lines to Claude:')
    sys.exit('\n'.join(problems))
for name in ('page', 'js'):  # keep copies of the old page (Git ignores .bak files)
    PATHS[name].with_name(PATHS[name].name + '.bak').write_text(code[name], encoding='utf-8')
code['page'], code['js'] = HTML, JS
for name, path in PATHS.items():
    path.write_text(code[name], encoding='utf-8')
(SITE / 'assets/images/default-avatar.svg').write_text(AVATAR, encoding='utf-8')
print('Done. Now run: python manage.py makemigrations core')
