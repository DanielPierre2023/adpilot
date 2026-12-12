// Landing page pricing (adpilot/payments/pricing_html.py renders the initial state).
// Recomputes the shown prices in place when the visitor changes the billing period,
// the country (VAT rate) or the business-customer toggle. Net amounts in cents come
// from data-* attributes filled from the catalog; VAT rates from each <option>'s
// data-bp (hundredths of a percent). The arithmetic and number formatting mirror
// pricing_html.money / fmt_int and vat_rates.gross exactly (tests compare both).
// Display only: Stripe Tax computes what is charged. textContent only, no innerHTML,
// no inline handlers, no eval.
(function (root) {
  'use strict';

  var GROUP = { en: ',', ro: '.', el: '.', fr: ' ', de: '.' };
  var DEC = { en: '.', ro: ',', el: ',', fr: ',', de: ',' };

  function lang(l) { return Object.prototype.hasOwnProperty.call(GROUP, l) ? l : 'en'; }

  function fmtInt(n, l) {
    l = lang(l);
    n = Math.trunc(Number(n) || 0);
    var s = String(Math.abs(n)), parts = [];
    while (s.length > 3) { parts.unshift(s.slice(-3)); s = s.slice(0, -3); }
    parts.unshift(s);
    return (n < 0 ? '-' : '') + parts.join(GROUP[l]);
  }

  function money(cents, l) {
    l = lang(l);
    var c = Math.trunc(Number(cents) || 0), a = Math.abs(c);
    var whole = Math.floor(a / 100), rest = a % 100;
    var num = fmtInt(whole, l) + (rest ? DEC[l] + (rest < 10 ? '0' : '') + rest : '');
    var sign = c < 0 ? '-' : '';
    return l === 'en' ? sign + '€' + num : sign + num + ' €';
  }

  // VAT half-up to the cent on a net amount; bp = rate in hundredths of a percent
  function vat(net, bp) {
    var n = Math.trunc(Number(net) || 0), sign = n < 0 ? -1 : 1;
    return sign * Math.floor((Math.abs(n) * bp + 5000) / 10000);
  }
  function gross(net, bp) {
    var n = Math.trunc(Number(net) || 0), sign = n < 0 ? -1 : 1;
    return sign * (Math.abs(n) + vat(Math.abs(n), bp));
  }

  var api = { fmtInt: fmtInt, money: money, vat: vat, gross: gross };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (!root || !root.document) return;

  var doc = root.document;
  var app = doc.getElementById('pricing-app');
  var form = doc.getElementById('pr-controls');
  if (!app || !form) return;
  var L = lang(app.getAttribute('data-lang'));
  var tpl = function (k) { return app.getAttribute('data-t-' + k) || ''; };

  function state() {
    var iv = form.querySelector('input[name="billing"]:checked');
    var sel = form.querySelector('select[name="country"]');
    var opt = sel && sel.options[sel.selectedIndex];
    var biz = form.querySelector('input[name="tax"]');
    return {
      year: !!iv && iv.value === 'year',
      excl: !!biz && biz.checked,
      bp: opt ? parseInt(opt.getAttribute('data-bp'), 10) || 0 : 0,
      rate: opt ? opt.getAttribute('data-rate') || '' : '',
      name: opt ? opt.getAttribute('data-name') || '' : ''
    };
  }

  function shown(net, st) { return st.excl ? Math.trunc(net) : gross(net, st.bp); }
  function setText(el, s) { if (el && el.textContent !== s) el.textContent = s; }

  function update() {
    var st = state();
    app.querySelectorAll('.pc-price').forEach(function (box) {
      var m = +box.getAttribute('data-m') || 0, y = +box.getAttribute('data-y') || 0,
        ym = +box.getAttribute('data-ym') || 0;
      setText(box.querySelector('.pc-amt'), money(shown(st.year ? ym : m, st), L));
      setText(box.querySelector('.pc-tax'), st.excl ? tpl('texcl') : tpl('tincl'));
      var card = box.closest ? box.closest('.pc') : null;
      if (card && card.getAttribute('data-plan') !== 'free') {
        setText(box.querySelector('.pc-sub'),
          st.year ? tpl('year').replace('{amount}', money(shown(y, st), L)) : tpl('month'));
      }
    });
    app.querySelectorAll('.ad-price[data-net]').forEach(function (el) {
      setText(el, money(shown(+el.getAttribute('data-net') || 0, st), L));
    });
    var status = st.excl ? tpl('excl') : tpl('incl').replace('{rate}', st.rate).replace('{country}', st.name);
    setText(doc.getElementById('pr-status'), status + ' ' + tpl('checkout'));
  }

  doc.documentElement.classList.add('pr-js');
  form.addEventListener('change', update);
  form.addEventListener('submit', function (e) { e.preventDefault(); update(); });
  update();
})(typeof window !== 'undefined' ? window : null);
