const { test } = require('node:test');
const assert = require('node:assert/strict');
const { errors } = require('./static/js/registration-validation.js');
test('BUG-005: valid password and matching confirmation', () => {
  assert.deepEqual(errors('Blue!7xy', 'Blue!7xy'), { password: '', confirmation: '' });
});
test('BUG-005: mismatched and weak passwords rejected', () => {
  assert.ok(errors('Blue!7xy', 'Blue!7xz').confirmation);
  for (const password of ['short!', 'abcdefgh!', 'Abcdefgh', 'Abcdefg\u200b'])
    assert.ok(errors(password, password).password);
});
