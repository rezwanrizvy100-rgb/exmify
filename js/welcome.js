// First visit only: a short opening animation, then a four-step guide.
// Loaded at the top of <body> (not as a module) so the opening covers the page before it paints.
(() => {
  const KEY = 'exmify:welcomed';
  try { if (localStorage.getItem(KEY)) return; } catch { return; } // no storage: never nag on every visit

  const steps = [
    ['Create your account', 'Choose a Student ID and password. You will use them every time you log in.',
      '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'],
    ['Find your exam', 'The dashboard shows exams that are live now, upcoming and previous.',
      '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 11h18"/>'],
    ['Take it on time', 'The timer starts when you confirm and cannot be paused. Your answers save automatically.',
      '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'],
    ['See your score', 'Submit when you finish. Your score appears right away and stays on your dashboard.',
      '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>'],
  ];
  const icon = (paths) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${paths}</svg>`;

  function guide() {
    let step = 0;
    const box = document.createElement('dialog');
    box.className = 'guide';
    box.setAttribute('aria-labelledby', 'guide-title');
    box.innerHTML = `<p class="guide-count"></p>
      <div class="guide-body" aria-live="polite"></div>
      <div class="guide-dots" aria-hidden="true">${'<span></span>'.repeat(steps.length)}</div>
      <div class="guide-actions">
        <button type="button" class="btn" data-skip>Skip</button>
        <button type="button" class="btn btn-primary" data-next></button>
      </div>`;
    const next = box.querySelector('[data-next]');

    function show() {
      const [title, text, paths] = steps[step];
      box.querySelector('.guide-count').textContent = `Step ${step + 1} of ${steps.length}`;
      const content = document.createElement('div');
      content.innerHTML = `<span class="guide-icon">${icon(paths)}</span><h2 id="guide-title">${title}</h2><p>${text}</p>`;
      box.querySelector('.guide-body').replaceChildren(content); // a new node replays the animation
      box.querySelectorAll('.guide-dots span').forEach((dot, i) => dot.classList.toggle('on', i === step));
      next.textContent = step === steps.length - 1 ? 'Get started' : 'Next';
    }

    next.onclick = () => {
      if (step === steps.length - 1) return box.close();
      step += 1;
      show();
    };
    box.querySelector('[data-skip]').onclick = () => box.close();
    box.addEventListener('close', () => { // also fires for the Esc key
      try { localStorage.setItem(KEY, '1'); } catch { /* shown again next time */ }
      box.remove();
    });
    document.body.append(box);
    show();
    box.showModal();
    next.focus();
  }

  const ready = () => {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', guide);
    else guide();
  };
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return ready();

  const splash = document.createElement('div');
  splash.className = 'splash';
  splash.setAttribute('aria-hidden', 'true');
  splash.innerHTML = `<div class="splash-logo"><span class="logo-icon">${icon('<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2Z"/><path d="m9 8 2 2 4-4"/>')}</span><span>EXMIFY</span></div><div class="splash-line"></div>`;
  document.body.prepend(splash);
  setTimeout(() => splash.classList.add('leave'), 1300);
  setTimeout(() => { splash.remove(); ready(); }, 1650);
})();
