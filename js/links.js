// placemoir.app/links/ (tools/links.py): shows the week from links/links.json that covers
// today, in the visitor's own time zone, and hides the general Suggest a place card it repeats.
// Without this script, or when no week covers today, only the standing links show.
(function () {
  var now = new Date();
  var pad = function (n) { return (n < 10 ? '0' : '') + n; };
  var today = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate());
  var weeks = Array.prototype.slice.call(document.querySelectorAll('.links-week[data-week]'));
  var current = null;
  weeks.forEach(function (week) {
    var start = week.getAttribute('data-week');
    var parts = start.split('-');
    var end = new Date(+parts[0], +parts[1] - 1, +parts[2] + 7);
    var endText = end.getFullYear() + '-' + pad(end.getMonth() + 1) + '-' + pad(end.getDate());
    if (start <= today && today < endText) current = week;
  });
  if (!current) return;
  current.hidden = false;
  var fallback = document.querySelector('.links-default');
  if (fallback) fallback.hidden = true;
})();
