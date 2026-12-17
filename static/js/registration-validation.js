(function (root) {
  'use strict';
  function errors(password, confirmation) {
    return {
      password: Array.from(password).length >= 8 && /\p{Lu}/u.test(password) && /[\p{P}\p{S}]/u.test(password)
        ? '' : 'Password must contain at least 8 characters, one uppercase letter, and one special character.',
      confirmation: password === confirmation ? '' : 'Passwords do not match.'
    };
  }
  function messageFor(field, password, confirmation) {
    if (field.validity.valueMissing) return 'Please fill in this field.';
    if (field.type === 'email' && field.validity.typeMismatch) return 'Please enter a valid email address.';
    const result = errors(password, confirmation);
    if (field.id === 'password') return result.password;
    if (field.id === 'confirmPassword') return result.confirmation;
    return '';
  }
  function attach(document, translate) {
    const password = document.getElementById('password');
    const confirm = document.getElementById('confirmPassword');
    if (!password || !confirm) return;
    const fields = ['fullName', 'registerEmail', 'password', 'confirmPassword']
      .map(id => document.getElementById(id)).filter(Boolean);
    function validate() {
      fields.forEach(field => {
        field.setCustomValidity('');
        const message = messageFor(field, password.value, confirm.value);
        field.setCustomValidity(message ? translate(message) : '');
        const feedback = document.getElementById(field.id + 'Feedback') ||
          field.parentElement?.querySelector('.invalid-feedback');
        if (feedback && message) feedback.textContent = translate(message);
      });
    }
    fields.forEach(field => field.addEventListener('input', validate));
    password.form.addEventListener('submit', validate, true);
    return validate;
  }
  if (typeof module !== 'undefined') module.exports = { errors, messageFor, attach };
  if (root.document) attach(root.document, text => root.VedantaI18n?.t?.(text) || text);
})(typeof window === 'undefined' ? globalThis : window);
