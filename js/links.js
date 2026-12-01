// placemoir.app/links/ (tools/links.py): shows the week from links/links.json whose window
// (data-from up to data-until, UTC timestamps built from US Eastern times) holds the visitor's
// clock, unhides any card inside it whose own data-from has passed, and hides the general
// Suggest a place card the week repeats. Without this script, or when no week is live, only
// the standing links show.
(function () {
  var now = Date.now();
  var current = null;
  Array.prototype.forEach.call(document.querySelectorAll('.links-week[data-from]'), function (week) {
    var from = Date.parse(week.getAttribute('data-from'));
    var until = Date.parse(week.getAttribute('data-until'));
    if (from <= now && now < until) current = week;
  });
  if (!current) return;
  current.hidden = false;
  Array.prototype.forEach.call(current.querySelectorAll('[data-from]'), function (card) {
    card.hidden = now < Date.parse(card.getAttribute('data-from'));
  });
  var fallback = document.querySelector('.links-default');
  if (fallback) fallback.hidden = true;
})();
