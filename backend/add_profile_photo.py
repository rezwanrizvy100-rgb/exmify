"""Profile pictures. Put in E:\\EXMIFY\\backend and run: python add_profile_photo.py"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
SITE = BACKEND.parent
PATHS = {'urls': BACKEND / 'config/urls.py', 'views': BACKEND / 'core/views.py',
         'page': SITE / 'profile.html', 'js': SITE / 'js/profile.js'}

CARD = '''<section class="card">
      <h2>Profile picture</h2>
      <p><label for="photoInput">Choose a JPG or PNG (under 8 MB)</label><br>
        <input id="photoInput" type="file" accept="image/jpeg,image/png"></p>
      <p id="photoMessage" role="status"></p>
      <button class="btn" type="button" id="photoRemove" hidden>Remove picture</button>
    </section>

    '''

JS = """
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
"""

code = {name: path.read_text(encoding='utf-8') for name, path in PATHS.items()}
if 'photoInput' in code['page']:
    sys.exit('Already added. Nothing changed.')
problems = []


def edit(name, old, new):
    if code[name].count(old) != 1:
        problems.append(f'{name}: could not find {old!r}')
    code[name] = code[name].replace(old, new, 1)


if 'views.profile_photo' not in code['urls']:
    anchor = "    path('api/password/', views.change_password),\n"
    edit('urls', anchor, "    path('api/profile/photo/', views.profile_photo),\n"
         "    path('api/profile/photo/delete/', views.profile_photo_delete),\n" + anchor)
if 'student.photo = output.getvalue()' not in code['views']:
    anchor = "    student.save(update_fields=['photo'])"
    edit('views', anchor, "    student.photo = output.getvalue()\n" + anchor)

edit('page', '<img class="avatar big"', '<img id="avatar" style="object-fit:cover" class="avatar big"')
edit('page', '<dl class="stats">', CARD + '<dl class="stats">')
anchor = "$('full_name').value = student.full_name;"
edit('js', anchor, anchor + """
  $('avatar').src = student.has_photo ? `/api/profile/photo/?t=${Date.now()}` : 'assets/images/default-avatar.svg';
  $('photoRemove').hidden = !student.has_photo;""")
code['js'] = code['js'].rstrip() + '\n' + JS

if problems:
    print('Nothing was changed. Send these lines to Claude:')
    sys.exit('\n'.join(problems))
for name, path in PATHS.items():
    path.write_text(code[name], encoding='utf-8')
print('Done.')
