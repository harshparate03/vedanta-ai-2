(function (root) {
  'use strict';
  function errors(password, confirmation) {
    return {
      password: Array.from(password).length >= 8 && /\p{Lu}/u.test(password) && /[\p{P}\p{S}]/u.test(password)
        ? '' : 'Password must contain at least 8 characters, one uppercase letter, and one special character.',
      confirmation: password === confirmation ? '' : 'Passwords do not match.'
    };
  }
  if (typeof module !== 'undefined') module.exports = { errors };
  if (!root.document) return;
  const password = root.document.getElementById('password');
  const confirm = root.document.getElementById('confirmPassword');
  if (!password || !confirm) return;
  const translate = text => root.VedantaI18n?.t?.(text) || text;
  function validate() {
    const result = errors(password.value, confirm.value);
    password.setCustomValidity(translate(result.password));
    confirm.setCustomValidity(translate(result.confirmation));
  }
  password.addEventListener('input', validate);
  confirm.addEventListener('input', validate);
  password.form.addEventListener('submit', validate, true);
})(typeof window === 'undefined' ? globalThis : window);
