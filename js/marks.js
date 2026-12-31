// Bar chart of the last eight graded exams.
import { getExams } from './exams.js';

const note = document.getElementById('marksNote');
try {
  const graded = (await getExams()).filter((e) => e.score !== null && e.score !== undefined)
    .sort((a, b) => a.opens - b.opens).slice(-8);
  const top = Math.max(1, ...graded.map((e) => Number(e.score)));
  note.textContent = graded.length ? 'Marks in your latest graded exams' : 'Your marks show here after your first graded exam.';
  document.getElementById('marksBars').replaceChildren(...graded.map((exam) => {
    const link = document.createElement('a');
    link.href = `exam.html?id=${encodeURIComponent(exam.id)}`;
    link.title = `${exam.title}: ${exam.score}`;
    link.setAttribute('aria-label', link.title);
    const value = document.createElement('span');
    value.textContent = Number(exam.score);
    const bar = document.createElement('i');
    bar.style.height = `${Math.max(3, 100 * Number(exam.score) / top)}%`;
    link.append(value, bar);
    return link;
  }));
} catch {
  note.textContent = 'Could not load your marks.';
}
