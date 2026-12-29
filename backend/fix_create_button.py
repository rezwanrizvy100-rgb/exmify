"""Moves "Create exam" next to "Previous". Put in E:\\EXMIFY\\backend and run: python fix_create_button.py"""
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
page, script = SITE / 'dashboard.html', SITE / 'js/create.js'
html, js = page.read_text(encoding='utf-8'), script.read_text(encoding='utf-8')

old = re.compile(r'\n?[ \t]*<p><button[^>]*id="createBtn">Create exam</button></p>')
previous = re.compile(r'(<button[^>]*data-view="previous"[^>]*>Previous</button>)')
if 'href="#" id="createBtn"' in html:
    sys.exit('Already done. Nothing changed.')
if len(old.findall(html)) != 1 or len(previous.findall(html)) != 1:
    sys.exit('Nothing changed: the dashboard looks different than expected.')

# A link, not a button, so the tab code does not treat it as a fourth tab.
link = '\n    <a href="#" id="createBtn">Create exam</a>'
html = previous.sub(lambda m: m.group(1) + link, old.sub('', html))

js = js.replace("$('createBtn').addEventListener('click', async () => {\n",
                "$('createBtn').addEventListener('click', async (event) => {\n  event.preventDefault();\n")
js += '''
// Look exactly like the tabs that are not selected.
const tabStyle = getComputedStyle(document.querySelector('[data-view="previous"]'));
for (const name of ['font', 'color', 'padding', 'margin', 'line-height', 'background-color',
  'border-top', 'border-right', 'border-bottom', 'border-left']) {
  $('createBtn').style.setProperty(name, tabStyle.getPropertyValue(name));
}
$('createBtn').style.textDecoration = 'none';
'''
page.write_text(html, encoding='utf-8')
script.write_text(js, encoding='utf-8')
print('Done.')
