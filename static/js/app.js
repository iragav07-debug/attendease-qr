document.addEventListener('DOMContentLoaded', () => {
  const t = document.getElementById('sidebarToggle');
  const s = document.getElementById('sidebar');
  if (t && s) t.addEventListener('click', () => s.classList.toggle('open'));
});
