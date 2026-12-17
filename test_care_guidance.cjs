const { test } = require('node:test');
const assert = require('node:assert/strict');
const { create } = require('./static/js/care-guidance.js');

function setup(fetch, options = {}) {
  const content = { innerHTML: 'saved diagnosis' };
  const classes = new Set(['d-none']);
  const error = { classList: { add: value => classes.add(value), remove: value => classes.delete(value) } };
  const buttons = [{ disabled: false, textContent: 'Retry guidance' }], timers = new Map();
  let nextId = 0, elapsed = 0;
  const loader = create({ url: '/user/result/1/guidance/', fetch, content, error,
    token: () => 'csrf-test', buttons: () => buttons,
    timer(fn, delay) { const id = ++nextId; timers.set(id, { fn, delay }); return id; },
    cancel: id => timers.delete(id), now: () => elapsed, ...options });
  async function tick() {
    const [id, entry] = timers.entries().next().value;
    timers.delete(id); elapsed += entry.delay; entry.fn();
    await new Promise(resolve => setImmediate(resolve));
  }
  return { loader, content, buttons, timers, tick, classes };
}
const reply = (status, data) => ({ status, ok: status >= 200 && status < 300, json: async () => data });

test('BUG-014: retry sends POST and CSRF, then replaces guidance', async () => {
  let request;
  const state = setup(async (url, options) => { request = { url, options }; return reply(200, { status: 'gemini_vision', html: 'provider guidance' }); });
  await state.loader.retry();
  assert.equal(request.options.method, 'POST');
  assert.equal(request.options.credentials, 'same-origin');
  assert.equal(request.options.headers['X-CSRFToken'], 'csrf-test');
  assert.equal(state.content.innerHTML, 'provider guidance');
  assert.equal(state.buttons[0].disabled, false);
});
test('BUG-014: transport failure retains diagnosis and enables manual retry', async () => {
  const state = setup(async () => { throw new Error('network'); });
  await state.loader.load();
  assert.equal(state.content.innerHTML, 'saved diagnosis');
  assert.equal(state.classes.has('d-none'), false);
  assert.equal(state.buttons[0].disabled, false);
});
test('BUG-014: concurrent clicks make only one network request', async () => {
  let calls = 0, finish;
  const state = setup(() => { calls++; return new Promise(resolve => { finish = resolve; }); });
  const pending = state.loader.load();
  await state.loader.retry();
  assert.equal(calls, 1);
  finish(reply(200, { status: 'gemini_vision', html: 'guidance' }));
  await pending;
});
test('BUG-014: polling has a finite limit and preserves diagnosis', async () => {
  let calls = 0;
  const state = setup(async () => { calls++; return reply(202, { status: 'loading' }); });
  await state.loader.load();
  while (state.timers.size) await state.tick();
  assert.equal(calls, 30);
  assert.equal(state.content.innerHTML, 'saved diagnosis');
  assert.equal(state.classes.has('d-none'), false);
  assert.equal(state.buttons[0].disabled, false);
});
test('BUG-014: provider cooldown blocks repeated requests without automatic generation', async () => {
  let calls = 0;
  const state = setup(async () => { calls++; return reply(429, { status: 'unavailable', retry_after: 30, html: 'diagnosis and provider notice' }); });
  await state.loader.load();
  assert.equal(state.buttons[0].disabled, true);
  await state.loader.retry();
  assert.equal(calls, 1);
  while (state.timers.size) await state.tick();
  assert.equal(calls, 1);
  assert.equal(state.buttons[0].disabled, false);
});

for (const seconds of [30, 60, 120, 300]) {
  test(`BUG-015: full ${seconds}s countdown blocks every premature request`, async () => {
    let calls = 0;
    const state = setup(async () => { calls++; return reply(429, {
      status: 'unavailable', retry_after: seconds, html: 'saved diagnosis'
    }); });
    await state.loader.load();
    assert.equal(state.buttons[0].textContent, `Retry guidance (${seconds}s)`);
    for (let left = seconds; left > 0; left--) {
      assert.equal(state.buttons[0].disabled, true);
      await Promise.all([state.loader.retry(), state.loader.load()]);
      assert.equal(calls, 1);
      await state.tick();
      assert.equal(state.buttons[0].textContent, left > 1 ? `Retry guidance (${left - 1}s)` : 'Retry guidance');
    }
    assert.equal(state.buttons[0].disabled, false);
    await state.loader.retry();
    assert.equal(calls, 2);
  });
}

for (const duration of [undefined, null, '', 'bad', -1, 0, Infinity, NaN, {}, true, 1e30]) {
  test(`BUG-015: invalid duration ${String(duration)} uses a safe cooldown`, async () => {
    const state = setup(async () => reply(429, { status: 'unavailable', retry_after: duration, html: 'diagnosis' }));
    await state.loader.load();
    assert.equal(state.buttons[0].textContent, 'Retry guidance (30s)');
    while (state.timers.size) await state.tick();
    assert.equal(state.buttons[0].disabled, false);
  });
}

test('BUG-015: persisted cooldown applies immediately after reload', async () => {
  let calls = 0;
  const state = setup(async () => { calls++; }, { initialRetryAfter: 120 });
  assert.equal(state.buttons[0].textContent, 'Retry guidance (120s)');
  await state.loader.load();
  await state.loader.retry();
  assert.equal(calls, 0);
});

test('pending poll blocks direct duplicate loads', async () => {
  let calls = 0;
  const state = setup(async () => { calls++; return reply(202, {}); });
  await state.loader.load();
  await state.loader.load();
  assert.equal(calls, 1);
});

test('malformed 429 body still enforces Retry-After header', async () => {
  let calls = 0;
  const state = setup(async () => {
    calls++;
    return { status: 429, headers: { get: () => '120' }, json: async () => { throw new Error('invalid JSON'); } };
  });
  await state.loader.load();
  assert.equal(state.content.innerHTML, 'saved diagnosis');
  assert.equal(state.buttons[0].textContent, 'Retry guidance (120s)');
  await state.loader.retry();
  assert.equal(calls, 1);
});

test('countdown follows elapsed time when browser timers are delayed', async () => {
  let clock = 0, calls = 0;
  const state = setup(async () => { calls++; return reply(200, { status: 'gemini_vision', html: 'guidance' }); },
    { now: () => clock, initialRetryAfter: 120 });
  clock = 119001;
  await state.tick();
  assert.equal(state.buttons[0].textContent, 'Retry guidance (1s)');
  await state.loader.retry();
  assert.equal(calls, 0);
  clock = 120000;
  await state.tick();
  assert.equal(state.buttons[0].textContent, 'Retry guidance');
  await state.loader.retry();
  assert.equal(calls, 1);
});
