// The video of a page: its picture with a play button until it is pressed,
// then YouTube's player in its place, already playing. Nothing of YouTube
// loads before the press.
//
// The picture is a link to the video on YouTube, and stays one where the
// player cannot work: without scripts, and in a page opened as a file, with
// no server. There YouTube refuses to play ("Error 153"): it wants to know
// the address of the page that shows the player, and a file has none.
(function () {
  if (location.protocol === 'file:') return;

  document.addEventListener('click', function (event) {
    var link = event.target.closest ? event.target.closest('a[data-video]') : null;
    // A press that asks for a new tab or window gets the link as it is.
    if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();

    var frame = document.createElement('iframe');
    frame.src = 'https://www.youtube-nocookie.com/embed/' + link.getAttribute('data-video') +
      '?autoplay=1&rel=0&hl=' + document.documentElement.lang;
    frame.title = link.getAttribute('data-title');
    frame.allow = 'accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';
    frame.referrerPolicy = 'strict-origin-when-cross-origin';
    frame.allowFullscreen = true;

    var player = document.createElement('div');
    player.className = 'video';
    player.appendChild(frame);
    link.parentNode.replaceChild(player, link);
  });
})();
