"""Run from the project folder, after add_motion.py: python add_art.py"""
import pathlib
import re

root = pathlib.Path(__file__).resolve().parent
index = root / 'index.html'
if not index.exists() or 'class="xh"' not in index.read_text(encoding='utf-8'):
    raise SystemExit('Run add_motion.py first, from the main project folder.')

HERO = ('<div data-rise><img class="xh-art" src="assets/images/ill-hero.svg" '
        'alt="Exam paper with a stopwatch, pencil and books"></div>')

for page in sorted(root.glob('*.html')):
    if page.name == 'offline.html':
        continue
    old = text = page.read_bytes().decode('utf-8')
    if page == index:
        text = re.sub(r'<div class="xh-demo".*?(?=\s*</section>)', lambda m: HERO, text, count=1, flags=re.S)
        for number, name in (('1', 'signup'), ('2', 'exam'), ('3', 'result')):
            picture = f'<img src="assets/images/ill-{name}.svg" alt="">'
            if picture not in text:
                text = text.replace(f'<div class="xh-step"><strong>{number}.',
                                    f'<div class="xh-step">{picture}<strong>{number}.')
    if 'js/loader.js' not in text:
        text = text.replace('</head>', '<script src="js/loader.js"></script>\n</head>', 1)
    if text != old:
        page.write_bytes(text.encode('utf-8'))
        print('updated:', page.name)
