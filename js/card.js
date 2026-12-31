// Turns a buddy's short lines into a picture. The browser draws it, so Bangla works too.
const WIDTH = 720;
const PAD = 48;

function wrap(pen, line) {
  const rows = [''];
  for (const word of line.split(/\s+/)) {
    const next = rows.at(-1) ? `${rows.at(-1)} ${word}` : word;
    if (rows.at(-1) && pen.measureText(next).width > WIDTH - PAD * 2) rows.push(word);
    else rows[rows.length - 1] = next;
  }
  return rows;
}

export function picture(text, name) {
  const canvas = document.createElement('canvas');
  const pen = canvas.getContext('2d');
  const font = (i) => `${i ? '500 30px' : '800 40px'} Inter, "Hind Siliguri", sans-serif`;
  const rows = text.split('\n').filter((line) => line.trim()).flatMap((line, i) => {
    pen.font = font(i);
    return wrap(pen, line.trim()).map((row) => ({ row, i }));
  });
  canvas.width = WIDTH;
  canvas.height = PAD * 2 + rows.length * 52 + 40;
  pen.fillStyle = '#fff';
  pen.fillRect(0, 0, WIDTH, canvas.height);
  pen.fillStyle = '#1188ff';
  pen.fillRect(0, 0, WIDTH, 14);
  rows.forEach(({ row, i }, n) => {
    pen.font = font(i);
    pen.fillStyle = i ? '#172033' : '#1188ff';
    pen.fillText(row, PAD, PAD + 40 + n * 52);
  });
  pen.font = '600 22px Inter, sans-serif';
  pen.fillStyle = '#667085';
  pen.fillText(`${name} (AI) · EXMIFY`, PAD, canvas.height - 24);

  const url = canvas.toDataURL('image/png');
  const box = document.createElement('div');
  box.className = 'pic-card';
  const image = Object.assign(document.createElement('img'), { src: url, alt: text });
  image.onload = () => { const log = image.closest('#log'); if (log) log.scrollTop = log.scrollHeight; };
  box.append(image, Object.assign(document.createElement('a'), { href: url, download: 'exmify-card.png', textContent: 'Save picture' }));
  return box;
}
