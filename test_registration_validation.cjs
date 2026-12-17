const { test } = require('node:test');
const assert = require('node:assert/strict');
const { errors } = require('./static/js/registration-validation.js');
const { attach, messageFor } = require('./static/js/registration-validation.js');
test('BUG-005: valid password and matching confirmation', () => {
  assert.deepEqual(errors('Blue!7xy', 'Blue!7xy'), { password: '', confirmation: '' });
});

test('BUG-012/013: validation distinguishes missing values, mismatch and invalid email', () => {
  assert.equal(messageFor({ id: 'registerEmail', type: 'email', validity: { typeMismatch: true } }, '', ''), 'Please enter a valid email address.');
  assert.equal(messageFor({ id: 'confirmPassword', type: 'password', validity: {} }, 'Blue!7xy', 'different'), 'Passwords do not match.');
  assert.equal(messageFor({ id: 'confirmPassword', type: 'password', validity: { valueMissing: true } }, 'Blue!7xy', ''), 'Please fill in this field.');
});
for (const language of ['en', 'hi', 'gu']) {
  test(`BUG-012/013: ${language} feedback uses the translated error and clears stale validity`, () => {
    const fields = {}, events = [];
    for (const id of ['fullName', 'registerEmail', 'password', 'confirmPassword']) {
      fields[id] = { id, value: id === 'password' ? 'Blue!7xy' : 'different',
        type: id === 'registerEmail' ? 'email' : 'password', validity: { typeMismatch: id === 'registerEmail' },
        setCustomValidity(value) { this.error = value; }, addEventListener() {},
        form: { addEventListener(name, handler, capture) { events.push({ name, handler, capture }); } } };
      fields[id + 'Feedback'] = { textContent: 'Please fill in this field.' };
    }
    const validate = attach({ getElementById: id => fields[id] }, text => language + ':' + text);
    validate();
    assert.equal(fields.confirmPasswordFeedback.textContent, language + ':Passwords do not match.');
    assert.equal(fields.registerEmailFeedback.textContent, language + ':Please enter a valid email address.');
    fields.confirmPassword.value = 'Blue!7xy'; fields.registerEmail.validity.typeMismatch = false;
    validate();
    assert.equal(fields.confirmPassword.error, ''); assert.equal(fields.registerEmail.error, '');
    assert.equal(events[0].capture, true);
  });
}
test('BUG-005: mismatched and weak passwords rejected', () => {
  assert.ok(errors('Blue!7xy', 'Blue!7xz').confirmation);
  for (const password of ['short!', 'abcdefgh!', 'Abcdefgh', 'Abcdefg\u200b'])
    assert.ok(errors(password, password).password);
});
