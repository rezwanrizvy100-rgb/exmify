const opts = { throwOnError: false, delimiters: [
  { left: '$$', right: '$$', display: true },
  { left: '$', right: '$', display: false } ] };
const watcher = new MutationObserver(render);
function render() {
  watcher.disconnect();
  renderMathInElement(document.body, opts);
  watcher.observe(document.body, { childList: true, subtree: true, characterData: true });
}
render();
