// Headings and cards rise in once as they come into view. Nothing stays hidden if this fails.
(() => {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches || !window.IntersectionObserver) return;
  if (location.pathname.endsWith('exam.html')) return; // never move things during an exam
  const pick = 'h1, [class*="card"], [data-rise]';
  const seen = new WeakSet();
  const watcher = new IntersectionObserver((entries) => {
    let order = 0;
    entries.filter((e) => e.isIntersecting).forEach(({ target }) => {
      watcher.unobserve(target);
      target.animate([{ opacity: 0, translate: '0 16px' }, { opacity: 1, translate: '0 0' }],
        { duration: 450, delay: Math.min(order++, 6) * 70, easing: 'cubic-bezier(.2,.7,.2,1)', fill: 'backwards' });
    });
  });
  const add = (el) => {
    if (seen.has(el) || el.parentElement?.closest(pick)) return;
    seen.add(el);
    watcher.observe(el);
  };
  const scan = (node) => {
    if (node.matches(pick)) add(node);
    node.querySelectorAll(pick).forEach(add);
  };
  scan(document.body);
  new MutationObserver((list) => list.forEach((m) => m.addedNodes.forEach((n) => n.nodeType === 1 && scan(n))))
    .observe(document.body, { childList: true, subtree: true });
})();
