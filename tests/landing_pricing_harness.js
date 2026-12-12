// Node harness for adpilot/api/static/landing-pricing.js (used by tests/test_landing_pricing.py).
// Reads JSON from stdin: {"script": path, "cases": [...]}. Each case describes the pricing
// section as the server rendered it (attributes of #pricing-app, the price boxes, add-on
// prices, the country options) plus the control state to switch to. The real script runs
// in a fresh vm context against a minimal fake DOM; a "change" event is fired after the
// controls are set, and the texts the script wrote are printed back as JSON.
'use strict';
const fs = require('fs');
const vm = require('vm');

function el(attrs, extra) {
  const e = {
    attrs: Object.assign({}, attrs || {}), textContent: '', listeners: {}, children: {},
    getAttribute(k) { return Object.prototype.hasOwnProperty.call(this.attrs, k) ? String(this.attrs[k]) : null; },
    addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
    querySelector(sel) { return this.children[sel] || null; },
  };
  return Object.assign(e, extra || {});
}

function runCase(src, c) {
  const app = el(c.app);
  const boxes = c.boxes.map((b) => {
    const card = el({ 'data-plan': b.plan });
    const box = el({ 'data-m': b.m, 'data-y': b.y, 'data-ym': b.ym });
    box.children['.pc-amt'] = el();
    box.children['.pc-tax'] = el();
    box.children['.pc-sub'] = el();
    box.children['.pc-sub'].textContent = b.sub;      // server text (the script keeps Free's)
    box.closest = (sel) => (sel === '.pc' ? card : null);
    return box;
  });
  const addons = c.addons.map((n) => el({ 'data-net': n }));
  app.querySelectorAll = (sel) => (sel === '.pc-price' ? boxes : sel === '.ad-price[data-net]' ? addons : []);

  const options = c.options.map((o) => el({ value: o.value, 'data-bp': o.bp, 'data-rate': o.rate, 'data-name': o.name }));
  const select = { options, selectedIndex: c.options.findIndex((o) => o.value === c.country) };
  const radios = ['month', 'year'].map((v) => ({ value: v, checked: v === c.interval }));
  const biz = { checked: c.tax === 'excl' };
  const form = el({}, {
    querySelector(sel) {
      if (sel === 'input[name="billing"]:checked') return radios.find((r) => r.checked) || null;
      if (sel === 'select[name="country"]') return select;
      if (sel === 'input[name="tax"]') return biz;
      return null;
    },
  });
  const status = el();
  const classes = new Set();
  const document = {
    documentElement: { classList: { add: (k) => classes.add(k) } },
    getElementById: (id) => ({ 'pricing-app': app, 'pr-controls': form, 'pr-status': status }[id] || null),
  };
  const window = { document };
  vm.runInNewContext(src, { window, module: undefined, Math, Number, String, parseInt, Object });
  // the visitor changes the controls after load
  if (c.then) {
    select.selectedIndex = c.options.findIndex((o) => o.value === c.then.country);
    radios.forEach((r) => { r.checked = r.value === c.then.interval; });
    biz.checked = c.then.tax === 'excl';
    (form.listeners.change || []).forEach((f) => f({}));
  }
  let prevented = false;
  (form.listeners.submit || []).forEach((f) => f({ preventDefault() { prevented = true; } }));
  return {
    amt: boxes.map((b) => b.children['.pc-amt'].textContent),
    tax: boxes.map((b) => b.children['.pc-tax'].textContent),
    sub: boxes.map((b) => b.children['.pc-sub'].textContent),
    addons: addons.map((a) => a.textContent),
    status: status.textContent,
    js_class: classes.has('pr-js'),
    submit_prevented: prevented,
  };
}

const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const src = fs.readFileSync(input.script, 'utf8');
const out = { cases: input.cases.map((c) => runCase(src, c)) };
if (input.money) {
  const api = require(input.script);
  out.money = input.money.map(([net, bp, lang]) => api.money(api.gross(net, bp), lang));
  out.net = input.money.map(([net, , lang]) => api.money(net, lang));
}
process.stdout.write(JSON.stringify(out));
