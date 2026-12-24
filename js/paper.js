// Uploaded question papers: page viewer, MCQ answer sheet and CQ photo upload.
import { api } from './api.js';

const $ = (id) => document.getElementById(id);

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

// Shrink a phone photo before sending it, to save the student's mobile data.
async function shrink(file) {
  const bitmap = await createImageBitmap(file);
  const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
  const canvas = el('canvas', { width: Math.round(bitmap.width * scale), height: Math.round(bitmap.height * scale) });
  canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('empty'))), 'image/jpeg', 0.75));
}

export function createPaper(paper, { onChoose, onChange, onClosed, notice }) {
  let uploading = 0;
  $('pages').replaceChildren(...paper.pages.map((url, i) =>
    el('a', { href: url, target: '_blank', title: 'Open full size' },
      el('img', { src: url, alt: `Question paper, page ${i + 1}` }))));
  $('paper-side').inert = false;
  if (paper.kind === 'mcq_paper') answerSheet();
  else photoUpload();

  function answerSheet() {
    const rows = paper.questions.map((q) => {
      const buttons = q.options.map((o) => el('button', { type: 'button', textContent: o.text,
        ariaLabel: `Question ${q.id}, option ${o.text}` }));
      const paint = () => buttons.forEach((b, i) => b.setAttribute('aria-pressed', String(q.selected === i)));
      buttons.forEach((b, i) => {
        // Tapping the chosen letter again clears it.
        b.onclick = () => { onChoose(q, q.selected === i ? null : i); paint(); };
      });
      paint();
      return el('li', {}, el('b', { textContent: q.id }), ...buttons);
    });
    $('paper-side').replaceChildren(el('h2', { textContent: 'Answer sheet' }), el('ol', { className: 'bubbles' }, ...rows));
  }

  function photoUpload() {
    const list = el('ol', { className: 'photos' });
    const status = el('p', { className: 'muted', role: 'status' });
    const input = el('input', { type: 'file', accept: 'image/*', multiple: true, hidden: true });
    const add = el('button', { type: 'button', className: 'btn upload', textContent: 'Add answer photos',
      onclick: () => input.click() });

    function draw() {
      list.replaceChildren(...paper.photos.map((photo, i) => el('li', {},
        el('a', { href: photo.url, target: '_blank' }, el('img', { src: photo.url, alt: `Your answer, page ${i + 1}` })),
        el('button', { type: 'button', className: 'btn', textContent: `Remove page ${i + 1}`,
          onclick: () => remove(photo) }))));
      onChange();
    }

    async function remove(photo) {
      try {
        await api(`/api/attempts/${paper.attempt_id}/photos/${photo.id}/delete/`, {});
        paper.photos = paper.photos.filter((p) => p !== photo);
        draw();
      } catch (error) {
        if (error.status === 409 && error.data.status) return onClosed(error.data);
        notice(error.message);
      }
    }

    input.onchange = async () => {
      const files = [...input.files];
      input.value = '';
      uploading += 1;
      add.disabled = true;
      notice('');
      try {
        for (const [i, file] of files.entries()) { // one at a time keeps page order
          status.textContent = `Uploading ${i + 1} of ${files.length}…`;
          const form = new FormData();
          let blob;
          try { blob = await shrink(file); } catch { throw new Error('That photo could not be read. Use JPG or PNG.'); }
          form.append('photo', blob, 'page.jpg');
          paper.photos.push(await api(`/api/attempts/${paper.attempt_id}/photos/`, form));
          draw();
        }
        status.textContent = 'All pages uploaded';
      } catch (error) {
        status.textContent = '';
        if (error.status === 409 && error.data.status) return onClosed(error.data);
        notice(`Upload failed. ${error.message} Add the missing pages again.`);
      } finally {
        uploading -= 1;
        add.disabled = false;
      }
    };

    $('paper-side').replaceChildren(el('h2', { textContent: 'Your answers' }),
      el('p', { className: 'muted', textContent: 'Upload pages in order. Check that each one is readable.' }),
      add, input, status, list);
    draw();
  }

  return {
    busy: () => uploading > 0,
    progress: () => (paper.kind === 'mcq_paper'
      ? `${paper.questions.filter((q) => q.selected !== null).length}/${paper.questions.length} answered`
      : `${paper.photos.length} ${paper.photos.length === 1 ? 'page' : 'pages'} uploaded`),
  };
}
