"""Run from the project folder: python apply_logo.py
Changes only the logo and tab icon. Originals are saved as *.logobak."""
import pathlib
import re
import shutil

root = pathlib.Path(__file__).resolve().parent
WORD = '<img src="/assets/images/exmify-wordmark.svg" alt="EXMIFY" style="height:{}px;width:auto;display:block">'
FAVICON = '<link rel="icon" type="image/svg+xml" href="/assets/images/exmify-icon.svg">'
LOGO = re.compile(r'(<(a|div|span)\b[^>]*\bclass="(?:[^"]*\s)?(?:logo|navbar-brand|brand)(?:\s[^"]*)?"[^>]*>)(.*?)(</\2>)', re.S)
SPLASH = re.compile(r'<span class="logo-icon">\$\{icon\(.*?\)\}</span>\s*<span>EXMIFY</span>', re.S)


def swap(match):
    start, tag, inner, end = match.groups()
    # Spans nested in the logo would cut the match short, so take only complete logos.
    if re.sub(r'<[^>]*>', '', inner).strip() != 'EXMIFY' or len(re.findall(rf'<{tag}\b', inner)):
        return match.group(0)
    return start + WORD.format(20) + end


def save(file, old, new):
    backup = file.with_name(file.name + '.logobak')
    if not backup.exists():
        shutil.copy(file, backup)
    file.write_bytes(new.encode('utf-8'))
    print('updated:', file.relative_to(root))


if not (root / 'index.html').exists():
    raise SystemExit('Put this file in the main project folder (next to index.html).')

for page in sorted(root.glob('*.html')):
    if page.name == 'offline.html':
        continue
    old = page.read_bytes().decode('utf-8')
    new = LOGO.sub(swap, old)
    if 'exmify-wordmark.svg' not in new:
        print('NO LOGO FOUND (send me this file):', page.name)
    if FAVICON not in new:
        new = re.sub(r'<link\b[^>]*\brel="(?:shortcut )?icon"[^>]*>\s*', '', new)
        new = new.replace('</head>', FAVICON + '\n</head>', 1)
    if new != old:
        save(page, old, new)

welcome = root / 'js' / 'welcome.js'
if welcome.exists():
    old = welcome.read_bytes().decode('utf-8')
    new = SPLASH.sub(lambda m: WORD.format(40), old)
    if new != old:
        save(welcome, old, new)
    elif 'exmify-wordmark.svg' not in old:
        print('Opening animation not changed (send me js/welcome.js)')
