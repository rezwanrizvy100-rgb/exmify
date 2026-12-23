export function setupTabs(onChange) {
  const tabs = document.querySelectorAll('.tab');
  tabs.forEach((tab) => tab.addEventListener('click', () => {
    tabs.forEach((t) => t.setAttribute('aria-selected', String(t === tab)));
    onChange(tab.dataset.view);
  }));
}
export const openExam = (id) => { location.href = `exam.html?id=${encodeURIComponent(id)}`; };