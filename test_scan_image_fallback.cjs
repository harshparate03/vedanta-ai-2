const { test } = require('node:test');
const assert = require('node:assert/strict');
const { fallback } = require('./static/js/scan-image-fallback.js');
test('missing saved image uses placeholder once without a retry loop', () => {
  const image = { tagName: 'IMG', hasAttribute: () => true, dataset: {}, src: '/scan-images/annotated/missing.png' };
  assert.equal(fallback(image), true);
  assert.equal(image.src, '/static/images/leaf-placeholder.svg');
  assert.equal(fallback(image), false);
});
test('unrelated images and non-image elements are unchanged', () => {
  const image = { tagName: 'IMG', hasAttribute: () => false, dataset: {}, src: '/logo.svg' };
  assert.equal(fallback(image), false);
  assert.equal(image.src, '/logo.svg');
  assert.equal(fallback({ tagName: 'DIV' }), false);
});
