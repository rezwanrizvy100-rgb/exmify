// Draws maths ($...$), chemistry ($\ce{...}$) and organic structures ([[smiles:CCO]]).
const CDN = 'https://cdn.jsdelivr.net/npm/';
const load = (path) => new Promise((resolve, reject) => {
  const s = document.createElement('script');
  s.src = CDN + path;
  s.onload = resolve;
  s.onerror = reject;
  document.head.append(s);
});

const css = document.createElement('link');
css.rel = 'stylesheet';
css.href = CDN + 'katex@0.16.11/dist/katex.min.css';
const style = document.createElement('style');
style.textContent = '.typed-page{background:#fff;color:#000;padding:16px;white-space:pre-wrap;overflow-x:auto}';
document.head.append(css, style);

await load('katex@0.16.11/dist/katex.min.js');
await load('katex@0.16.11/dist/contrib/mhchem.min.js');
await load('katex@0.16.11/dist/contrib/auto-render.min.js');
await load('smiles-drawer@2.1.7/dist/smiles-drawer.min.js').catch(() => {});

// AI-written CQ pages arrive as SVG pictures. Show their text as HTML so formulas can be drawn.
async function openPage(img) {
  img.dataset.checked = '1';
  const response = await fetch(img.src);
  if (!response.headers.get('content-type')?.includes('svg')) return;
  const doc = new DOMParser().parseFromString(await response.text(), 'image/svg+xml');
  const box = document.createElement('div');
  box.className = 'typed-page';
  for (const p of doc.getElementsByTagName('p')) {
    box.append(Object.assign(document.createElement('p'), { textContent: p.textContent }));
  }
  (img.closest('a') || img).replaceWith(box);
}

function drawStructures() {
  if (!window.SmilesDrawer) return;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const found = [];
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (node.data.includes('[[smiles:') && !node.parentElement.closest('script,textarea')) found.push(node);
  }
  for (const node of found) {
    const parts = node.data.split(/\[\[smiles:(.+?)\]\]/);
    node.replaceWith(...parts.map((part, i) => {
      if (i % 2 === 0) return part;
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      svg.style.cssText = 'width:220px;height:160px;background:#fff;vertical-align:middle';
      window.SmilesDrawer.parse(part,
        (tree) => new window.SmilesDrawer.SvgDrawer({ width: 220, height: 160 }).draw(tree, svg, 'light'),
        () => svg.replaceWith(part));
      return svg;
    }));
  }
}

const observer = new MutationObserver(() => draw());
function draw() {
  observer.disconnect();
  document.querySelectorAll('img[src*="/api/pages/"]:not([data-checked])')
    .forEach((img) => openPage(img).catch(() => {}));
  drawStructures();
  window.renderMathInElement(document.body, {
    delimiters: [{ left: '$$', right: '$$', display: true }, { left: '$', right: '$', display: false },
      // matrices and the like that the AI wrote without $ around them
      ...['pmatrix', 'bmatrix', 'vmatrix', 'Bmatrix', 'Vmatrix', 'matrix', 'cases', 'aligned']
        .map((env) => ({ left: `\\begin{${env}}`, right: `\\end{${env}}`, display: false }))],
    throwOnError: false,
  });
  observer.observe(document.body, { childList: true, subtree: true, characterData: true });
}
draw();
