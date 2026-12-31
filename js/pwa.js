// Installable app: registers the service worker and offers an "Install app" button.
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});

window.addEventListener('beforeinstallprompt', (event) => {
  event.preventDefault();
  // Never cover the exam screen with a button.
  if (location.pathname.endsWith('exam.html') || document.getElementById('installApp')) return;
  const button = document.createElement('button');
  button.id = 'installApp';
  button.type = 'button';
  button.textContent = 'Install app';
  button.style.cssText = 'position:fixed;right:16px;bottom:calc(16px + var(--fab-gap, 0px));z-index:9;padding:12px 18px;border:0;border-radius:99px;background:#1188ff;color:#fff;font:600 14px Inter,system-ui,sans-serif;cursor:pointer';
  button.onclick = async () => {
    button.remove();
    await event.prompt();
  };
  document.body.append(button);
});

// "Install app" for every device: the browser's own prompt where it exists, simple steps elsewhere.
(() => {
  const installed = matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;
  const page = location.pathname.split('/').pop();
  if (installed || !['', 'index.html', 'dashboard.html', 'profile.html', 'study.html'].includes(page)) return;
  let prompt = null;
  const ua = navigator.userAgent;
  const steps = /FBAN|FBAV|Instagram|Messenger/.test(ua) ? 'Open this site in Chrome or Safari first, then tap Install app again.'
    : /iphone|ipad|ipod/i.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
      ? 'Tap the Share button, then "Add to Home Screen", then "Add".'
      : /Android/.test(ua) ? 'Open the browser menu (three dots or lines), then "Install app" or "Add to Home screen".'
        : /Firefox/.test(ua) ? 'This browser cannot install sites. Open EXMIFY in Chrome or Edge, or bookmark this page.'
          : /Macintosh/.test(ua) && !/Chrome/.test(ua) ? 'In Safari, open the File menu and choose "Add to Dock".'
            : 'Click the install icon in the address bar, or open the browser menu and choose "Install".';
  const button = document.createElement('button');
  button.id = 'installApp';
  button.type = 'button';
  button.textContent = 'Install app';
  button.style.cssText = 'position:fixed;right:16px;bottom:calc(16px + var(--fab-gap, 0px));z-index:9;padding:12px 18px;border:0;border-radius:99px;background:#1188ff;color:#fff;font:600 14px Inter,system-ui,sans-serif;cursor:pointer';
  button.onclick = async () => {
    if (!prompt) { alert(steps); return; }
    const event = prompt;
    prompt = null;
    await event.prompt();
  };
  window.addEventListener('beforeinstallprompt', (event) => { event.preventDefault(); prompt = event; });
  window.addEventListener('appinstalled', () => button.remove());
  document.body.append(button);
})();
