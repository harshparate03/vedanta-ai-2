(function (root) {
  'use strict';
  function create(options) {
    const { url, fetch, content, error, token, buttons, timer, cancel } = options;
    let inFlight = false, pendingTimer = null, cooldownTimer = null, polls = 0;
    function controls() {
      buttons().forEach(button => { button.disabled = inFlight || pendingTimer !== null || cooldownTimer !== null; });
    }
    function cooldown(seconds) {
      if (cooldownTimer !== null) cancel(cooldownTimer);
      if (seconds > 0) cooldownTimer = timer(() => { cooldownTimer = null; controls(); }, Math.min(seconds, 60) * 1000);
    }
    async function load() {
      if (!url || inFlight || cooldownTimer !== null) return;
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
        const data = await response.json();
        if ((!response.ok && response.status !== 429) || typeof data.html !== 'string' || !data.html.trim())
          throw new Error('Guidance request failed');
        content.innerHTML = data.html;
        polls = 0;
        if (data.status === 'unavailable') cooldown(Number(data.retry_after) || 0);
      } catch (_) {
        // Keep the existing diagnosis and image when guidance fails.
        error.classList.remove('d-none');
      } finally {
        inFlight = false;
        controls();
      }
    }
    function retry() {
      if (inFlight || cooldownTimer !== null || pendingTimer !== null) return;
      polls = 0;
      return load();
    }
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
    timer: root.setTimeout.bind(root), cancel: root.clearTimeout.bind(root)
  });
  doc.addEventListener('click', event => {
    if (event.target.closest?.('[data-retry-guidance]')) loader.retry();
  });
  if (['pending', 'loading'].includes(read('guidanceSource', '')) || read('guidanceAutoRetry', false)) loader.load();
})(typeof window === 'undefined' ? globalThis : window);
