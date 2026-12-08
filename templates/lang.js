// The language of the site. English is the page at the root, every other
// language has a folder named by its code ("ru/"). A visitor of the root
// page gets the language they picked here before, else the first language
// of their browser that the site has, else English. A page opened by its own
// address ("/ru/") stays as it is: the link said which language was wanted.
//
// A search robot is never sent on: it asked for the address it wants to
// read, and every language has an address of its own.
//
// build.py puts this script into the head of every page, so that the root
// page sends a visitor on before anything else loads. The codes of the
// languages come from the page (data-languages of the script's tag):
// build.py writes them from the files in texts/.
(function () {
  var LANGUAGES = (document.currentScript.getAttribute('data-languages') || 'en').split(' ');
  var ROOT = 'en';
  var KEY = 'drivondo.lang';
  var ROBOT = /bot|crawl|spider|slurp|preview|inspection|lighthouse/i.test(navigator.userAgent);
  // Opened as a file, with no server, a folder shows a list of its files,
  // not its page: there the links name the page itself.
  var PAGE = location.protocol === 'file:' ? 'index.html' : '';

  function saved() {
    try { return localStorage.getItem(KEY); } catch (e) { return null; }
  }

  // "pt" for "pt-PT", "ru" for "ru-RU", "id" for the old "in" of Indonesian;
  // none for a language the site does not speak.
  function ofBrowser() {
    var tags = navigator.languages && navigator.languages.length
      ? navigator.languages : [navigator.language || ''];
    for (var i = 0; i < tags.length; i++) {
      var code = String(tags[i]).toLowerCase().split('-')[0];
      if (code === 'in') code = 'id';
      if (LANGUAGES.indexOf(code) >= 0) return code;
    }
    return null;
  }

  document.addEventListener('click', function (event) {
    // A language picked by hand is remembered: the root page obeys it.
    var link = event.target.closest ? event.target.closest('a[data-lang]') : null;
    if (link) {
      try { localStorage.setItem(KEY, link.getAttribute('data-lang')); } catch (e) {}
    }
    // The list of languages closes at a press outside it.
    var list = document.querySelector('details.langs[open]');
    if (list && !list.contains(event.target)) list.removeAttribute('open');
  });
  document.addEventListener('keydown', function (event) {
    var list = event.key === 'Escape' && document.querySelector('details.langs[open]');
    if (list) list.removeAttribute('open');
  });

  if (PAGE) document.addEventListener('DOMContentLoaded', function () {
    var links = document.querySelectorAll('a[data-lang], a.brand');
    for (var i = 0; i < links.length; i++)
      links[i].setAttribute('href', links[i].getAttribute('href') + PAGE);
  });

  if (document.documentElement.lang !== ROOT || ROBOT) return;
  var wanted = saved();
  if (LANGUAGES.indexOf(wanted) < 0) wanted = ofBrowser() || ROOT;
  // The query and the anchor go along: a tagged link keeps its tags.
  if (wanted !== ROOT) location.replace(wanted + '/' + PAGE + location.search + location.hash);
})();
