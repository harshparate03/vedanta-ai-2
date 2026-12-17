(function (root) {
  'use strict';
  function fallback(image, translate = text => text) {
    if (!image || image.tagName !== 'IMG' || !image.hasAttribute('data-scan-image') || image.dataset.fallbackApplied) return false;
    image.dataset.fallbackApplied = 'true';
    image.src = '/static/images/leaf-placeholder.svg';
    image.alt = translate('Annotated image unavailable.');
    return true;
  }
  if (typeof module !== 'undefined') module.exports = { fallback };
  if (!root.document) return;
  const translate = text => root.VedantaI18n?.t?.(text) || text;
  root.document.addEventListener('error', event => fallback(event.target, translate), true);
  root.document.querySelectorAll('img[data-scan-image]').forEach(image => {
    if (image.complete && image.naturalWidth === 0) fallback(image, translate);
  });
})(typeof window === 'undefined' ? globalThis : window);
