(function (root) {
  'use strict';
  function create(options) {
    const { url, fetch, content, error, token, buttons, timer, cancel } = options;
    let inFlight = false, pendingTimer = null, cooldownTimer = null, polls = 0;
    const now = options.now || Date.now;
    let cooldownUntil = 0;
    const labels = new WeakMap();
    function controls() {
      const left = Math.max(0, Math.ceil((cooldownUntil - now()) / 1000));
      buttons().forEach(button => {
        if (!labels.has(button)) labels.set(button, button.textContent || '');
        button.disabled = inFlight || pendingTimer !== null || left > 0;
        button.textContent = labels.get(button) + (left ? ` (${left}s)` : '');
      });
    }
    function cooldown(seconds) {
      if (cooldownTimer !== null) cancel(cooldownTimer);
      const parsed = typeof seconds === 'number' || typeof seconds === 'string' ? Number(seconds) : NaN;
      // Missing/invalid provider durations get a conservative, finite delay.
      const duration = Number.isFinite(parsed) && parsed > 0 && parsed <= Number.MAX_SAFE_INTEGER / 1000
        ? Math.ceil(parsed) : 30;
      cooldownUntil = now() + duration * 1000;
      function update() {
        cooldownTimer = null;
        controls();
        const remaining = cooldownUntil - now();
        if (remaining > 0) cooldownTimer = timer(update, Math.min(1000, remaining));
      }
      update();
    }
    async function load() {
      if (!url || inFlight || pendingTimer !== null || now() < cooldownUntil) return;
      inFlight = true;
      error.classList.add('d-none');
      controls();
      try {
        if (!token()) throw new Error('Missing CSRF token');
        const response = await fetch(url, {
          method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': token() },
          signal: typeof AbortSignal !== 'undefined' && AbortSignal.timeout ? AbortSignal.timeout(90000) : undefined
        });
        if (response.status === 202) {
          if (++polls >= 30) throw new Error('Guidance polling limit reached');
          pendingTimer = timer(() => { pendingTimer = null; load(); }, 2000);
          return;
        }
        if (response.status === 429) cooldown(response.headers?.get('Retry-After'));
        const data = await response.json();
        if (response.status === 429 || data.status === 'unavailable')
          cooldown(data.retry_after ?? response.headers?.get('Retry-After'));
        if ((!response.ok && response.status !== 429) || typeof data.html !== 'string' || !data.html.trim())
          throw new Error('Guidance request failed');
        content.innerHTML = data.html;
        polls = 0;
      } catch (_) {
        // Keep the existing diagnosis and image when guidance fails.
        error.classList.remove('d-none');
      } finally {
        inFlight = false;
        controls();
      }
    }
    function retry() {
      if (inFlight || now() < cooldownUntil || pendingTimer !== null) return;
      polls = 0;
      return load();
    }
    if (Number(options.initialRetryAfter) > 0) cooldown(options.initialRetryAfter);
    return { load, retry };
  }
  if (typeof module !== 'undefined') module.exports = { create };
  if (!root.document) return;
  const doc = root.document;
  function read(id, fallback) {
    try { return JSON.parse(doc.getElementById(id).textContent); } catch (_) { return fallback; }
  }
  const loader = create({
    url: read('guidanceUrl', ''), fetch: root.fetch.bind(root),
    content: doc.getElementById('resultContent'), error: doc.getElementById('guidanceRequestError'),
    token: () => doc.querySelector('#guidanceToken input')?.value,
    buttons: () => doc.querySelectorAll('[data-retry-guidance]'),
    timer: root.setTimeout.bind(root), cancel: root.clearTimeout.bind(root),
    initialRetryAfter: read('guidanceRetryAfter', 0)
  });
  doc.addEventListener('click', event => {
    if (event.target.closest?.('[data-retry-guidance]')) loader.retry();
  });
  if (['pending', 'loading'].includes(read('guidanceSource', '')) || read('guidanceAutoRetry', false)) loader.load();
})(typeof window === 'undefined' ? globalThis : window);
