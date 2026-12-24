// Loaded synchronously in <head>. Dark unless chosen otherwise.
// "auto" needs no attribute: CSS follows the device.
(function () {
  var choice = null;
  try {
    choice = localStorage.getItem('foyer.theme');
  } catch {
    // Storage unavailable: keep the default.
  }
  if (choice !== 'auto')
    document.documentElement.dataset.theme = choice === 'light' ? 'light' : 'dark';
})();
