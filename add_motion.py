"""Run from the project folder: python add_motion.py
Gives index.html a new first page and adds animations to every page."""
import pathlib
import re

root = pathlib.Path(__file__).resolve().parent


def icon(paths):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true">{paths}</svg>'


CARDS = [
    ('', 'Timed MCQ exams', 'A server timer and autosave keep your answers safe.',
     '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l3 2M9 2h6"/>'),
    ('', 'CQ by photo', 'Write on paper, then upload photos of your answers.',
     '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3"/>'),
    ('', 'Answer sheets', 'Get the answer sheet when your teacher releases it.',
     '<path d="M6 3h9l4 4v14H6zM14 3v5h5M9 14l2 2 4-4"/>'),
    ('study.html', 'Study plan', 'Know which chapter to recall, and when.',
     '<rect x="4" y="5" width="16" height="16" rx="2"/><path d="M8 3v4M16 3v4M4 10h16"/>'),
]
cards = ''.join(
    (f'<a class="xh-card" href="{href}">' if href else '<div class="xh-card">')
    + f'{icon(paths)}<h3>{title}</h3><span>{text}</span>' + ('</a>' if href else '</div>')
    for href, title, text, paths in CARDS)
options = ''.join(
    f'<div class="xh-opt{" right" if letter == "B" else ""}"><b>{letter}</b>{text}</div>'
    for letter, text in zip('ABCD', ('Joule', 'Newton', 'Watt', 'Pascal')))
steps = ''.join(
    f'<div class="xh-step"><strong>{title}</strong><span>{text}</span></div>'
    for title, text in (('1. Sign up', 'Make your Student ID and password.'),
                        ('2. Take the exam', 'Open a live exam from your dashboard.'),
                        ('3. Check and recall', 'See your result, then revise on schedule.')))

MAIN = f'''<main class="xh">
  <div class="xh-top"><img src="/assets/images/exmify-wordmark.svg" alt="EXMIFY"><a href="login.html">Log in</a></div>
  <section class="xh-hero">
    <div data-rise>
      <div class="xh-tag">HSC 2028 &middot; WEEKLY EXAMS</div>
      <h1>Prepare smarter.<br>Perform <span>better.</span></h1>
      <p class="xh-lead">Take a syllabus-based exam every week, see where you stand and revise before you forget.</p>
      <div class="xh-actions">
        <a class="xh-btn main" href="dashboard.html">Go to Exam Dashboard {icon('<path d="M5 12h14m-7-7 7 7-7 7"/>')}</a>
        <a class="xh-btn" href="register.html">Create account</a>
      </div>
    </div>
    <div class="xh-demo" data-rise aria-label="Sample question">
      <div class="xh-demo-head"><span>SAMPLE QUESTION</span><span>PHYSICS</span></div>
      <div class="xh-bar"><i></i></div>
      <p>What is the SI unit of force?</p>{options}
    </div>
  </section>
  <h2>Everything in one place</h2>
  <div class="xh-grid">{cards}</div>
  <h2>How it works</h2>
  <div class="xh-steps" data-rise>{steps}</div>
</main>'''

pages = [p for p in sorted(root.glob('*.html')) if p.name != 'offline.html']
if not (root / 'index.html') in pages:
    raise SystemExit('Put this file in the main project folder (next to index.html).')

for page in pages:
    old = text = page.read_bytes().decode('utf-8')
    if page.name == 'index.html':
        text, found = re.subn(r'<main\b.*?</main>', lambda m: MAIN, text, count=1, flags=re.S)
        if not found:
            print('NO <main> in index.html (send me this file)')
        if 'css/landing-new.css' not in text:
            text = text.replace('</head>', '<link rel="stylesheet" href="css/landing-new.css">\n</head>', 1)
    if 'js/motion.js' not in text:
        text = text.replace('</head>', '<link rel="stylesheet" href="css/motion.css">\n'
                            '<script defer src="js/motion.js"></script>\n</head>', 1)
    if text != old:
        page.write_bytes(text.encode('utf-8'))
        print('updated:', page.name)
