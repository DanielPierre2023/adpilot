// Minimal DOM + window.AdPilot stand-ins for running studio extensions under node in
// tests (no jsdom dependency). Supports what the extensions use: createElement,
// text nodes, attributes, classList, dataset, listeners with bubbling, and a few
// selector helpers. Not a browser: just enough to execute the UI code paths.
'use strict';

function makeDom() {
  const listeners = new WeakMap();
  function on(node, type, fn, capture) {
    let m = listeners.get(node); if (!m) { m = []; listeners.set(node, m); }
    m.push({ type, fn, capture: !!capture });
  }
  function off(node, type, fn) {
    const m = listeners.get(node) || [];
    listeners.set(node, m.filter(l => !(l.type === type && l.fn === fn)));
  }
  class Node {
    constructor(tag) {
      this.tagName = tag ? tag.toUpperCase() : '#text';
      this.childNodes = []; this.parentNode = null; this.attributes = {};
      this.dataset = {}; this.style = {}; this._text = '';
      this.value = ''; this.checked = false; this.disabled = false; this.selected = false;
      const self = this;
      this.classList = {
        add: (...c) => { const s = new Set(self.className.split(/\s+/).filter(Boolean)); c.forEach(x => s.add(x)); self.className = [...s].join(' '); },
        remove: (...c) => { self.className = self.className.split(/\s+/).filter(x => x && c.indexOf(x) < 0).join(' '); },
        contains: (c) => self.className.split(/\s+/).indexOf(c) >= 0,
        toggle: (c, f) => { (f === undefined ? !self.classList.contains(c) : f) ? self.classList.add(c) : self.classList.remove(c); },
      };
      this.className = '';
    }
    get firstChild() { return this.childNodes[0] || null; }
    contains(o) { while (o) { if (o === this) return true; o = o.parentNode; } return false; }
    focus() { doc.activeElement = this; }
    get isConnected() { let n = this; while (n.parentNode) n = n.parentNode; return n === doc.documentElement; }
    appendChild(c) { if (c.parentNode) c.parentNode.removeChild(c); c.parentNode = this; this.childNodes.push(c); return c; }
    removeChild(c) { const i = this.childNodes.indexOf(c); if (i >= 0) this.childNodes.splice(i, 1); c.parentNode = null; return c; }
    setAttribute(k, v) {
      this.attributes[k] = String(v);
      if (k === 'value') this.value = String(v);
      if (k === 'disabled') this.disabled = true;
      if (k === 'checked') this.checked = true;
    }
    getAttribute(k) { return k in this.attributes ? this.attributes[k] : null; }
    get textContent() { return this.tagName === '#text' ? this._text : this.childNodes.map(c => c.textContent).join(''); }
    set textContent(v) { if (this.tagName === '#text') { this._text = String(v); return; } this.childNodes = []; if (v !== '') this.appendChild(textNode(String(v))); }
    addEventListener(type, fn, capture) { on(this, type, fn, capture); }
    removeEventListener(type, fn) { off(this, type, fn); }
    matchesSimple(s) {
      if (s[0] === '#') return this.attributes.id === s.slice(1);
      if (s[0] === '.') return this.classList.contains(s.slice(1));
      return this.tagName === s.toUpperCase();
    }
    matches(sel) {                     // simple selectors and the descendant combinator
      return sel.split(',').some(group => {
        const parts = group.trim().split(/\s+/);
        if (!this.matchesSimple(parts.pop())) return false;
        let n = this.parentNode;
        while (parts.length && n && n.matchesSimple) { if (n.matchesSimple(parts[parts.length - 1])) parts.pop(); n = n.parentNode; }
        return parts.length === 0;
      });
    }
    closest(sel) { let n = this; while (n && n.tagName !== '#text') { if (n.matches && n.matches(sel)) return n; n = n.parentNode; } return null; }
    all() { const out = []; (function walk(n) { n.childNodes.forEach(c => { if (c.tagName !== '#text') { out.push(c); walk(c); } }); })(this); return out; }
    querySelectorAll(sel) { return this.all().filter(n => n.matches(sel)); }
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
    dispatch(type, extra) {
      const ev = Object.assign({ type, target: this, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; },
        dataTransfer: { data: {}, setData(k, v) { this.data[k] = v; }, getData(k) { return this.data[k]; } } }, extra || {});
      const path = []; let n = this; while (n) { path.push(n); n = n.parentNode; }
      if (doc.documentElement && path[path.length - 1] === doc.documentElement) path.push(doc);
      path.slice().reverse().forEach(p => (listeners.get(p) || []).filter(l => l.type === type && l.capture).forEach(l => l.fn(ev)));
      path.forEach(p => (listeners.get(p) || []).filter(l => l.type === type && !l.capture).forEach(l => l.fn(ev)));
      if (type === 'click' && this.tagName === 'INPUT' && this.attributes.type === 'checkbox') { /* handled by caller */ }
      return ev;
    }
    click() { return this.dispatch('click'); }
  }
  function textNode(s) { const n = new Node(null); n._text = s; return n; }
  const doc = {
    documentElement: new Node('html'),
    activeElement: null,
    contains(o) { return doc.documentElement.contains(o); },
    createElement: (tag) => new Node(tag),
    createTextNode: textNode,
    addEventListener(type, fn, capture) { on(doc, type, fn, capture); },
    removeEventListener(type, fn) { off(doc, type, fn); },
    querySelectorAll: (sel) => doc.documentElement.querySelectorAll(sel),
    querySelector: (sel) => doc.documentElement.querySelector(sel),
  };
  doc.head = doc.documentElement.appendChild(new Node('head'));
  doc.body = doc.documentElement.appendChild(new Node('body'));
  return doc;
}

function byText(root, text) {
  return root.all().filter(n => n.textContent === text && n.childNodes.every(c => c.tagName === '#text'));
}

module.exports = { makeDom, byText };
