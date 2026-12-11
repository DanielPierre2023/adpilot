// Landing page pricing: monthly / annual toggle for the server-rendered plan table.
// Prices come from data-month / data-year on each .pp cell (filled from the catalog
// by the server); this script only swaps textContent. No inline handlers.
(function () {
  var tog = document.querySelector('#pricing .ptog');
  if (!tog) return;
  var note = document.getElementById('pyear');
  function set(interval) {
    tog.querySelectorAll('button[data-int]').forEach(function (b) {
      var on = b.getAttribute('data-int') === interval;
      b.classList.toggle('on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    document.querySelectorAll('#ptable .pp[data-month]').forEach(function (c) {
      c.textContent = c.getAttribute(interval === 'year' ? 'data-year' : 'data-month') || c.textContent;
    });
    if (note) note.hidden = interval !== 'year';
  }
  tog.addEventListener('click', function (e) {
    var b = e.target && e.target.closest ? e.target.closest('button[data-int]') : null;
    if (b) set(b.getAttribute('data-int'));
  });
})();
