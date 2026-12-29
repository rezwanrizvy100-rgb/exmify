"""Run once from the project folder: python install_app.py
Adds a few lines to your pages and urls.py. Nothing else is changed; originals are saved as *.bak."""
import pathlib
import shutil

root = pathlib.Path(__file__).resolve().parent
TAGS = '''<link rel="manifest" href="/manifest.webmanifest">
<meta name="theme-color" content="#1188ff">
<link rel="apple-touch-icon" href="/assets/app/apple-touch-icon.png">
<script defer src="/js/pwa.js"></script>
'''
ROUTES = ''.join(
    f"    path('{name}', serve, {{'document_root': FRONTEND, 'path': '{name}'}}),\n"
    for name in ('manifest.webmanifest', 'sw.js', 'offline.html'))


def patch(file, marker, find, replace):
    text = file.read_bytes().decode('utf-8')
    if marker in text:
        return print('already done:', file.name)
    if find not in text:
        return print('SKIPPED (send me this file):', file.name)
    shutil.copy(file, file.with_name(file.name + '.bak'))
    file.write_bytes(text.replace(find, replace, 1).encode('utf-8'))
    print('updated:', file.name)


urls = root / 'backend' / 'config' / 'urls.py'
if not urls.exists():
    raise SystemExit('Put this file in the main project folder (next to index.html).')

for page in sorted(root.glob('*.html')):
    if page.name != 'offline.html':
        patch(page, 'manifest.webmanifest', '</head>', TAGS + '</head>')

patch(urls, 'manifest.webmanifest', 'urlpatterns = [', "urlpatterns = [\n" + ROUTES.rstrip('\n'))
