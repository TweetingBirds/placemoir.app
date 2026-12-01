// placemoir.app/links/ (tools/links.py): shows the week from links/links.json whose window
// (data-from up to data-until, UTC timestamps built from US Eastern times) holds the visitor's
// clock, and inside it each card whose own window has started (a post's link once the post is
// out). Hides the general Suggest a place card while a week is live. Rechecks every minute.
// Without this script, or when no week is live, only the standing links show.
// Shared with quipsapp.com/links/ (js/links.js there): keep the two in step.
(function () {
  function live(el, now) {
    var from = Date.parse(el.getAttribute('data-from') || '');
    var until = Date.parse(el.getAttribute('data-until') || '');
    return (isNaN(from) || from <= now) && (isNaN(until) || now < until);
  }
  function refresh() {
    var now = Date.now();
    var current = null;
    Array.prototype.forEach.call(document.querySelectorAll('.links-week'), function (week) {
      var on = !current && live(week, now);
      if (on) current = week;
      week.hidden = !on;
    });
    var fallback = document.querySelector('.links-default');
    if (fallback) fallback.hidden = !!current;
    if (!current) return;
    Array.prototype.forEach.call(current.querySelectorAll('[data-from], [data-until]'), function (card) {
      card.hidden = !live(card, now);
    });
  }
  refresh();
  setInterval(refresh, 60000);
})();
