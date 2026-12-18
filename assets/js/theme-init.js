(function () {
  var root = document.documentElement;
  var choice = 'system';
  root.classList.add('js');
  try { choice = window.localStorage.getItem('theme') || 'system'; } catch (e) { choice = 'system'; }
  if (choice !== 'light' && choice !== 'dark') { choice = 'system'; }
  root.setAttribute('data-theme-choice', choice);
  if (choice !== 'system') { root.setAttribute('data-theme', choice); }
}());
