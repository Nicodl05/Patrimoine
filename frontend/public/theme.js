// Loaded synchronously in <head>. "auto" needs no attribute: CSS follows the device.
(function () {
  try {
    var choice = localStorage.getItem('foyer.theme');
    if (choice === 'light' || choice === 'dark') document.documentElement.dataset.theme = choice;
  } catch {
    // Storage unavailable: stay on "auto".
  }
})();
