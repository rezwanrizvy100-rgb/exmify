"""Run once from the project folder: python add_study.py  (lets Django show study.html)"""
import pathlib
import shutil

urls = pathlib.Path(__file__).resolve().parent / 'backend' / 'config' / 'urls.py'
if not urls.exists():
    raise SystemExit('Put this file in the main project folder (next to index.html).')
text = urls.read_bytes().decode('utf-8')
if "'study.html'" in text:
    print('Already added.')
elif 'urlpatterns = [' not in text:
    print('Could not add it. Send me backend/config/urls.py.')
else:
    shutil.copy(urls, urls.with_name('urls.py.bak'))
    route = "\n    path('study.html', serve, {'document_root': FRONTEND, 'path': 'study.html'}),"
    urls.write_bytes(text.replace('urlpatterns = [', 'urlpatterns = [' + route, 1).encode('utf-8'))
    print('Done. Open /study.html')
