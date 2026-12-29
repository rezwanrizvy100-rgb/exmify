"""Group on profile + group filter on dashboard. Put in E:\\EXMIFY\\backend and run: python add_group_filter.py"""
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
SITE = BACKEND.parent
PATHS = {'views': BACKEND / 'core/views.py', 'dashboard': SITE / 'dashboard.html',
         'app': SITE / 'js/app.js', 'profile': SITE / 'profile.html', 'profilejs': SITE / 'js/profile.js'}

SELECT = '''<p><label for="groupFilter">Group</label>
    <select id="groupFilter" style="padding:8px">
      <option value="">All groups</option>
      <option value="science">Science</option>
      <option value="arts">Arts</option>
      <option value="commerce">Commerce</option>
    </select></p>
  '''

FILTER = """// Subjects that belong to one group. Everything else (Bangla, English, ICT...) is for all.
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

"""

PROFILE_SELECT = '''
        <label for="group">Group</label>
        <select id="group" name="group">
          <option value="">Not selected</option>
          <option value="science">Science</option>
          <option value="arts">Arts</option>
          <option value="commerce">Commerce</option>
        </select>'''

code = {name: path.read_text(encoding='utf-8') for name, path in PATHS.items()}
if 'id="groupFilter"' in code['dashboard']:
    sys.exit('Already added. Nothing changed.')
problems = []


def edit(name, old, new):
    if code[name].count(old) != 1:
        problems.append(f'{name}: could not find {old!r}')
    code[name] = code[name].replace(old, new, 1)


# The server now sends every group's exams; the dashboard does the filtering.
hide = "        if hidden_for(request.user, exam.subject.name):\n            continue\n"
if hide in code['views']:
    edit('views', hide, '')
edit('dashboard', '<div class="tabs" role="tablist">', SELECT + '<div class="tabs" role="tablist">')
edit('app', "statusOf(e) === view)", "statusOf(e) === view && matchesGroup(e))")
edit('app', 'setupTabs((next)', FILTER + 'setupTabs((next)')
if "from './api.js'" not in code['app']:
    code['app'] = "import { api } from './api.js';\n" + code['app']

# Add the profile choice only if it is not there yet.
if 'id="group"' not in code['profile']:
    anchor = 'maxlength="120" required>'
    edit('profile', anchor, anchor + PROFILE_SELECT)
if "$('group').value" not in code['profilejs']:
    anchor = "$('full_name').value = student.full_name;"
    edit('profilejs', anchor, anchor + "\n  $('group').value = student.group;")

if problems:
    print('Nothing was changed. Send these lines to Claude:')
    sys.exit('\n'.join(problems))
for name, path in PATHS.items():
    path.write_text(code[name], encoding='utf-8')
print('Done.')
