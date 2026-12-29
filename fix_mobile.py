"""Run from the project folder: python fix_mobile.py"""
import pathlib

root = pathlib.Path(__file__).resolve().parent
if not (root / 'index.html').exists():
    raise SystemExit('Put this file in the main project folder (next to index.html).')

for page in sorted(root.glob('*.html')):
    old = text = page.read_bytes().decode('utf-8')
    if 'name="viewport"' not in text:
        text = text.replace('<head>', '<head>\n<meta name="viewport" content="width=device-width, initial-scale=1">', 1)
    if page.name == 'index.html' and 'js/home.js' not in text:
        text = text.replace('</head>', '<script src="js/home.js"></script>\n</head>', 1)
    if text != old:
        page.write_bytes(text.encode('utf-8'))
        print('updated:', page.name)
