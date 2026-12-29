"""New navbar for Dashboard, Community and Profile. Put in E:\\EXMIFY\\backend and run: python upgrade_navbar.py"""
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent

CSS = '''.xn, .xn *, .xn-tabs, .xn-tabs * { box-sizing: border-box; margin: 0; padding: 0; }
.xn { position: sticky; top: 0; z-index: 50; background: rgba(255,255,255,.82); backdrop-filter: saturate(180%) blur(16px);
  border-bottom: 1px solid #e8edf3; box-shadow: 0 6px 24px rgba(16,24,40,.05); }
.xn-in { max-width: 1120px; height: 68px; margin: 0 auto; padding: 0 20px; display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; }
.xn a { text-decoration: none; }
.xn svg, .xn-tabs svg { width: 20px; height: 20px; flex: none; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.xn-brand { justify-self: start; display: flex; align-items: center; gap: 10px; font: 800 20px/1 'Plus Jakarta Sans', Inter, sans-serif; color: #101828; letter-spacing: -.02em; }
.xn-mark { width: 38px; height: 38px; border-radius: 12px; display: grid; place-items: center; color: #fff;
  background: linear-gradient(135deg, #1789ff, #6c47ff); box-shadow: 0 6px 16px rgba(23,137,255,.35); }
.xn-links { grid-column: 2; display: flex; gap: 4px; padding: 5px; border-radius: 999px; background: #f2f4f7; }
.xn-links a { display: flex; align-items: center; gap: 8px; padding: 9px 18px; border-radius: 999px; color: #667085; font: 600 14px/20px Inter, sans-serif; transition: background .2s, color .2s; }
.xn-links a:hover { color: #101828; }
.xn-links a[aria-current="page"] { background: #fff; color: #1677ff; box-shadow: 0 2px 8px rgba(16,24,40,.1); }
.xn-user { grid-column: 3; justify-self: end; position: relative; }
.xn-btn { display: flex; align-items: center; gap: 10px; padding: 5px 12px 5px 5px; border: 1px solid #e8edf3; border-radius: 999px; background: #fff; cursor: pointer; font: 600 14px/20px Inter, sans-serif; color: #101828; }
.xn-btn:hover { border-color: #b9d6ff; }
.xn-btn img { width: 34px; height: 34px; border-radius: 50%; object-fit: cover; }
.xn-name { max-width: 130px; overflow: hidden; white-space: nowrap; text-overflow: ellipsis; }
.xn-menu { position: absolute; right: 0; top: calc(100% + 10px); width: 232px; padding: 8px; background: #fff; border: 1px solid #e8edf3; border-radius: 16px; box-shadow: 0 18px 40px rgba(16,24,40,.16); }
.xn-menu[hidden] { display: none; }
.xn-id { padding: 8px 12px 12px; border-bottom: 1px solid #f2f4f7; margin-bottom: 6px; font: 500 13px/18px Inter, sans-serif; color: #667085; overflow-wrap: anywhere; }
.xn-menu a, .xn-menu button { display: flex; align-items: center; gap: 10px; width: 100%; padding: 10px 12px; border: 0; border-radius: 10px; background: none; cursor: pointer; text-align: left; font: 600 14px/20px Inter, sans-serif; color: #344054; }
.xn-menu a:hover, .xn-menu button:hover { background: #f4f8ff; }
.xn-menu .xn-out { color: #d92d20; }
.xn-tabs { display: none; }
@media (max-width: 720px) {
  .xn-in { height: 60px; padding: 0 14px; grid-template-columns: 1fr auto; }
  .xn-links, .xn-name, .xn-chev { display: none; }
  .xn-user { grid-column: 2; }
  .xn-btn { padding: 3px; }
  .xn-tabs { display: grid; grid-template-columns: repeat(3, 1fr); position: fixed; left: 0; right: 0; bottom: 0; z-index: 50; background: #fff; border-top: 1px solid #e8edf3; }
  .xn-tabs a { display: flex; flex-direction: column; align-items: center; gap: 3px; padding: 9px 0; color: #667085; font: 600 11px/14px Inter, sans-serif; text-decoration: none; }
  .xn-tabs a[aria-current="page"] { color: #1677ff; }
  body { padding-bottom: 64px; }
}
'''

JS = '''import { api } from './api.js';

const button = document.getElementById('xnButton');
const menu = document.getElementById('xnMenu');
const show = (open) => {
  menu.hidden = !open;
  button.setAttribute('aria-expanded', open);
};
button.onclick = () => show(menu.hidden);
document.addEventListener('click', (event) => { if (!event.target.closest('.xn-user')) show(false); });
document.addEventListener('keydown', (event) => { if (event.key === 'Escape') show(false); });

document.getElementById('xnLogout').onclick = async () => {
  try {
    await api('/api/logout/', {});
  } finally {
    location.replace('login.html');
  }
};

try {
  const me = await api('/api/profile/');
  document.getElementById('xnName').textContent = me.full_name.split(' ')[0];
  document.getElementById('xnId').textContent = `${me.full_name} · ID ${me.student_id}`;
  if (me.has_photo) document.getElementById('xnPhoto').src = `/api/profile/photo/?t=${Date.now()}`;
} catch { /* the page itself sends signed-out visitors to the login page */ }
'''


def icon(path):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{path}</svg>'


HOME = icon('<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>')
PEOPLE = icon('<circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0M16 4a4 4 0 0 1 0 8M18 14a6 6 0 0 1 4 7"/>')
PERSON = icon('<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>')
BOOK = icon('<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z"/><path d="m9 9 2 2 4-4"/>')
OUT = icon('<path d="M9 21H4V3h5M16 17l5-5-5-5M21 12H9"/>')
CHEVRON = '<svg class="xn-chev" viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>'


def links(current, items):
    return ''.join(f'<a href="{href}"{" aria-current=\"page\"" if href == current else ""}>{svg}<span>{label}</span></a>'
                   for href, svg, label in items)


def navbar(current):
    main = [('dashboard.html', HOME, 'Dashboard'), ('community.html', PEOPLE, 'Community')]
    return f'''<header class="xn">
  <div class="xn-in">
    <a class="xn-brand" href="index.html"><span class="xn-mark">{BOOK}</span>EXMIFY</a>
    <nav class="xn-links" aria-label="Main">{links(current, main)}</nav>
    <div class="xn-user">
      <button class="xn-btn" id="xnButton" type="button" aria-expanded="false" aria-label="Account menu">
        <img id="xnPhoto" src="assets/images/default-avatar.svg" alt=""><span class="xn-name" id="xnName">Account</span>{CHEVRON}
      </button>
      <div class="xn-menu" id="xnMenu" hidden>
        <p class="xn-id" id="xnId"></p>
        <a href="profile.html">{PERSON}Profile and settings</a>
        <button class="xn-out" id="xnLogout" type="button">{OUT}Log out</button>
      </div>
    </div>
  </div>
</header>
<nav class="xn-tabs" aria-label="Main">{links(current, main + [('profile.html', PERSON, 'Profile')])}</nav>'''


pages = {}
for name in ('dashboard.html', 'community.html', 'profile.html'):
    html = (SITE / name).read_text(encoding='utf-8')
    if 'css/navbar.css' in html:
        sys.exit('Already added. Nothing changed.')
    html, found = re.subn(r'<header class="navbar">.*?</header>', lambda m: navbar(name) + f'\n<div style="display:none">{m.group(0)}</div>', html, count=1, flags=re.S)
    if not found or '</head>' not in html or '</body>' not in html:
        sys.exit(f'Nothing changed: could not find the navbar in {name}. Send this line to Claude.')
    html = html.replace('</head>', '<link rel="stylesheet" href="css/navbar.css">\n</head>', 1)
    pages[name] = html.replace('</body>', '<script type="module" src="js/navbar.js"></script>\n</body>', 1)

for name, html in pages.items():
    (SITE / name).write_text(html, encoding='utf-8')
(SITE / 'css/navbar.css').write_text(CSS, encoding='utf-8')
(SITE / 'js/navbar.js').write_text(JS, encoding='utf-8')
print('Done.')
