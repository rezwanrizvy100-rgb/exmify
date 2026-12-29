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
  button.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:9;padding:12px 18px;border:0;border-radius:99px;background:#1188ff;color:#fff;font:600 14px Inter,system-ui,sans-serif;cursor:pointer';
  button.onclick = async () => {
    button.remove();
    await event.prompt();
  };
  document.body.append(button);
});
if (location.pathname.endsWith("dashboard.html")) { const a = document.createElement("a"); a.href = "study.html"; a.textContent = "Study plan"; a.style.cssText = "position:fixed;left:16px;bottom:16px;z-index:9;padding:12px 18px;border-radius:99px;background:#172033;color:#fff;font:600 14px Inter,sans-serif;text-decoration:none"; document.body.append(a); }
