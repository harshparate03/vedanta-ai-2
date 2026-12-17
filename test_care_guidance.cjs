const { test } = require('node:test');
const assert = require('node:assert/strict');
const { create } = require('./static/js/care-guidance.js');

function setup(fetch) {
  const content = { innerHTML: 'saved diagnosis' };
  const classes = new Set(['d-none']);
  const error = { classList: { add: value => classes.add(value), remove: value => classes.delete(value) } };
  const buttons = [{ disabled: false }], timers = new Map();
  let nextId = 0;
  const loader = create({ url: '/user/result/1/guidance/', fetch, content, error,
    token: () => 'csrf-test', buttons: () => buttons,
    timer(fn, delay) { const id = ++nextId; timers.set(id, { fn, delay }); return id; },
    cancel: id => timers.delete(id) });
  async function tick() {
    const [id, entry] = timers.entries().next().value;
    timers.delete(id); entry.fn();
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
  await state.tick();
  assert.equal(calls, 1);
  assert.equal(state.buttons[0].disabled, false);
});
