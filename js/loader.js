// Opening loader for each page, and a thin top bar while data is loading.
(() => {
  if (location.pathname.endsWith('exam.html')) return; // the exam page stays still
  const make = (cls, inner = '') => {
    const el = document.createElement('div');
    el.className = cls;
    el.setAttribute('aria-hidden', 'true');
    el.innerHTML = inner;
    return el;
  };

  const loader = make('x-loader', '<span><i></i><i></i><i></i></span>');
  document.documentElement.append(loader);
  const start = performance.now();
  let closed = false;
  const close = () => {
    if (closed) return;
    closed = true;
    setTimeout(() => {
      loader.classList.add('done');
      setTimeout(() => loader.remove(), 300);
    }, Math.max(0, 500 - (performance.now() - start)));
  };
  addEventListener('load', close);
  setTimeout(close, 4000); // a slow font or image never traps the page

  const bar = make('x-progress');
  document.documentElement.append(bar);
  let pending = 0;
  const realFetch = window.fetch.bind(window);
  window.fetch = (...args) => {
    pending += 1;
    bar.classList.add('on');
    return realFetch(...args).finally(() => {
      pending -= 1;
      if (!pending) bar.classList.remove('on');
    });
  };
})();
