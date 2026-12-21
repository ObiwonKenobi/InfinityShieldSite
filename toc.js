// Highlights the "On this page" entry for the section being read.
(function () {
  var links = [].slice.call(document.querySelectorAll('.toc a[href^="#"]'));
  var items = links.map(function (a) {
    return { link: a, heading: document.getElementById(a.getAttribute('href').slice(1)) };
  }).filter(function (i) { return i.heading; });
  if (!items.length) return;

  var OFFSET = 120; // just below the sticky header and the headings' scroll margin
  var current = null, queued = false;

  function update() {
    queued = false;
    var view = window.innerHeight;
    var left = document.documentElement.scrollHeight - view - window.scrollY;
    // Over the last screen the reading line slides down the page, so short closing sections get a turn.
    var line = OFFSET + (view - OFFSET) * Math.max(0, 1 - left / view);
    var next = items[0];
    items.forEach(function (i) { if (i.heading.getBoundingClientRect().top <= line) next = i; });
    if (next === current) return;
    if (current) current.link.removeAttribute('aria-current');
    next.link.setAttribute('aria-current', 'location');
    current = next;
  }
  function queue() { if (!queued) { queued = true; requestAnimationFrame(update); } }

  addEventListener('scroll', queue, { passive: true });
  addEventListener('resize', queue);
  addEventListener('load', queue);
  document.addEventListener('toggle', queue, true); // opening a <details> moves the sections below it
  update();
})();
