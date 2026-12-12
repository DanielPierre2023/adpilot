// Sample studio extension: a "Copy caption" action on every generated creative.
// Extensions run after the core studio script, each in its own scope (see
// /app/extensions.js). Use only the window.AdPilot API documented in ARCHITECTURE.md.
(function (AP) {
  if (!AP) return;
  AP.i18n.add('en', { 'ext.copyCaption': 'Copy caption', 'ext.copied': 'Caption copied' });
  AP.i18n.add('ro', { 'ext.copyCaption': 'Copiază textul', 'ext.copied': 'Text copiat' });
  AP.i18n.add('el', { 'ext.copyCaption': 'Αντιγραφή κειμένου', 'ext.copied': 'Το κείμενο αντιγράφηκε' });
  AP.i18n.add('fr', { 'ext.copyCaption': 'Copier le texte', 'ext.copied': 'Texte copié' });
  AP.i18n.add('de', { 'ext.copyCaption': 'Text kopieren', 'ext.copied': 'Text kopiert' });

  function caption(variant) {
    var c = (variant && variant.ad_copy) || {};
    var x = c.extra || {};
    var parts = [c.headline, c.primary_text, x.link, (x.hashtags || []).join(' ')];
    return parts.filter(function (p) { return p; }).join('\n\n');
  }

  AP.registerCardAction({
    id: 'copy-caption',
    label: 'ext.copyCaption',
    order: 10,
    onClick: function (variant) {
      var text = caption(variant);
      if (!text) return;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { AP.toast(AP.t('ext.copied')); });
      }
    }
  });
})(window.AdPilot);
