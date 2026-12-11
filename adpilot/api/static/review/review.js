/* Client review page. The review token is read from the URL fragment (never sent to a
   server in a URL) and sent only in the X-Review-Token header. Every value is put in
   the DOM with textContent; no innerHTML, no eval, no inline handlers. */
(function () {
  "use strict";
  var STR = {
    en: {language: "Language", loading: "Loading…", powered: "Powered by AdPilot", version: "Version",
      st_pending: "Waiting for your review", st_approved: "Approved", st_changes_requested: "Changes requested",
      st_canceled: "Canceled", comments: "Comments", add_comment: "Add a comment", your_name: "Your name",
      send: "Send", pin_hint: "Tip: tap the image to pin your comment to a spot.", at_time: "Comment at the current video time",
      decide: "Your decision", approve: "Approve", request_changes: "Request changes", note: "Note (optional)",
      trail: "History", invalid: "This review link is invalid or has expired. Ask your agency for a new one.",
      done_approved: "Thank you — approved.", done_changes: "Thank you — your change requests were sent.",
      no_comments: "No comments yet.", need_text: "Write a comment first.", failed: "Something went wrong. Please try again.",
      a_requested: "requested review", a_viewed: "viewed", a_commented: "commented", a_approved: "approved",
      a_changes_requested: "requested changes", a_resubmitted: "sent a new version", a_canceled: "canceled",
      a_link_created: "shared a review link", a_link_revoked: "revoked a review link", decided: "Decided"},
    ro: {language: "Limba", loading: "Se încarcă…", powered: "Realizat cu AdPilot", version: "Versiunea",
      st_pending: "Așteaptă revizuirea ta", st_approved: "Aprobat", st_changes_requested: "Modificări solicitate",
      st_canceled: "Anulat", comments: "Comentarii", add_comment: "Adaugă un comentariu", your_name: "Numele tău",
      send: "Trimite", pin_hint: "Sfat: atinge imaginea pentru a fixa comentariul într-un punct.", at_time: "Comentează la momentul curent al videoclipului",
      decide: "Decizia ta", approve: "Aprobă", request_changes: "Solicită modificări", note: "Notă (opțional)",
      trail: "Istoric", invalid: "Acest link de revizuire nu este valid sau a expirat. Cere agenției un link nou.",
      done_approved: "Mulțumim — aprobat.", done_changes: "Mulțumim — solicitările au fost trimise.",
      no_comments: "Niciun comentariu încă.", need_text: "Scrie mai întâi un comentariu.", failed: "Ceva n-a mers. Încearcă din nou.",
      a_requested: "a cerut revizuirea", a_viewed: "a vizualizat", a_commented: "a comentat", a_approved: "a aprobat",
      a_changes_requested: "a cerut modificări", a_resubmitted: "a trimis o versiune nouă", a_canceled: "a anulat",
      a_link_created: "a distribuit un link de revizuire", a_link_revoked: "a revocat un link de revizuire", decided: "Decis"},
    el: {language: "Γλώσσα", loading: "Φόρτωση…", powered: "Με την υποστήριξη του AdPilot", version: "Έκδοση",
      st_pending: "Αναμένει τον έλεγχό σας", st_approved: "Εγκρίθηκε", st_changes_requested: "Ζητήθηκαν αλλαγές",
      st_canceled: "Ακυρώθηκε", comments: "Σχόλια", add_comment: "Προσθέστε σχόλιο", your_name: "Το όνομά σας",
      send: "Αποστολή", pin_hint: "Συμβουλή: πατήστε την εικόνα για να καρφιτσώσετε το σχόλιο σε ένα σημείο.", at_time: "Σχόλιο στο τρέχον σημείο του βίντεο",
      decide: "Η απόφασή σας", approve: "Έγκριση", request_changes: "Αίτημα αλλαγών", note: "Σημείωση (προαιρετικά)",
      trail: "Ιστορικό", invalid: "Ο σύνδεσμος ελέγχου δεν είναι έγκυρος ή έχει λήξει. Ζητήστε νέο από το πρακτορείο σας.",
      done_approved: "Ευχαριστούμε — εγκρίθηκε.", done_changes: "Ευχαριστούμε — τα αιτήματα αλλαγών στάλθηκαν.",
      no_comments: "Δεν υπάρχουν σχόλια ακόμη.", need_text: "Γράψτε πρώτα ένα σχόλιο.", failed: "Κάτι πήγε στραβά. Δοκιμάστε ξανά.",
      a_requested: "ζήτησε έλεγχο", a_viewed: "είδε", a_commented: "σχολίασε", a_approved: "ενέκρινε",
      a_changes_requested: "ζήτησε αλλαγές", a_resubmitted: "έστειλε νέα έκδοση", a_canceled: "ακύρωσε",
      a_link_created: "μοιράστηκε σύνδεσμο ελέγχου", a_link_revoked: "ανακάλεσε σύνδεσμο ελέγχου", decided: "Αποφασίστηκε"},
    fr: {language: "Langue", loading: "Chargement…", powered: "Propulsé par AdPilot", version: "Version",
      st_pending: "En attente de votre avis", st_approved: "Approuvé", st_changes_requested: "Modifications demandées",
      st_canceled: "Annulé", comments: "Commentaires", add_comment: "Ajouter un commentaire", your_name: "Votre nom",
      send: "Envoyer", pin_hint: "Astuce : touchez l'image pour épingler votre commentaire à un endroit.", at_time: "Commenter au moment actuel de la vidéo",
      decide: "Votre décision", approve: "Approuver", request_changes: "Demander des modifications", note: "Note (facultatif)",
      trail: "Historique", invalid: "Ce lien de validation est invalide ou a expiré. Demandez-en un nouveau à votre agence.",
      done_approved: "Merci — approuvé.", done_changes: "Merci — vos demandes ont été envoyées.",
      no_comments: "Aucun commentaire pour l'instant.", need_text: "Écrivez d'abord un commentaire.", failed: "Une erreur est survenue. Réessayez.",
      a_requested: "a demandé une validation", a_viewed: "a consulté", a_commented: "a commenté", a_approved: "a approuvé",
      a_changes_requested: "a demandé des modifications", a_resubmitted: "a envoyé une nouvelle version", a_canceled: "a annulé",
      a_link_created: "a partagé un lien de validation", a_link_revoked: "a révoqué un lien de validation", decided: "Décidé"},
    de: {language: "Sprache", loading: "Wird geladen…", powered: "Bereitgestellt von AdPilot", version: "Version",
      st_pending: "Wartet auf Ihre Prüfung", st_approved: "Freigegeben", st_changes_requested: "Änderungen angefordert",
      st_canceled: "Abgebrochen", comments: "Kommentare", add_comment: "Kommentar hinzufügen", your_name: "Ihr Name",
      send: "Senden", pin_hint: "Tipp: Tippen Sie auf das Bild, um den Kommentar an eine Stelle zu heften.", at_time: "Zur aktuellen Videozeit kommentieren",
      decide: "Ihre Entscheidung", approve: "Freigeben", request_changes: "Änderungen anfordern", note: "Notiz (optional)",
      trail: "Verlauf", invalid: "Dieser Prüflink ist ungültig oder abgelaufen. Bitten Sie Ihre Agentur um einen neuen.",
      done_approved: "Danke — freigegeben.", done_changes: "Danke — Ihre Änderungswünsche wurden gesendet.",
      no_comments: "Noch keine Kommentare.", need_text: "Schreiben Sie zuerst einen Kommentar.", failed: "Etwas ist schiefgelaufen. Bitte erneut versuchen.",
      a_requested: "hat um Prüfung gebeten", a_viewed: "hat angesehen", a_commented: "hat kommentiert", a_approved: "hat freigegeben",
      a_changes_requested: "hat Änderungen angefordert", a_resubmitted: "hat eine neue Version gesendet", a_canceled: "hat abgebrochen",
      a_link_created: "hat einen Prüflink geteilt", a_link_revoked: "hat einen Prüflink widerrufen", decided: "Entschieden"}
  };
  var lang = (navigator.language || "en").slice(0, 2).toLowerCase();
  if (!STR[lang]) lang = "en";
  try { var saved = localStorage.getItem("adpilot.review.lang"); if (saved && STR[saved]) lang = saved; } catch (e) {}
  function t(k) { return (STR[lang] && STR[lang][k]) || STR.en[k] || k; }

  var token = (location.hash || "").replace(/^#/, "");
  // keep the token for reloads in this tab only, and drop it from the address bar
  try {
    if (token) sessionStorage.setItem("adpilot.review.token", token);
    else token = sessionStorage.getItem("adpilot.review.token") || "";
    history.replaceState(null, "", location.pathname);
  } catch (e) {}
  var state = null, draftPins = {}, nameVal = "";
  try { nameVal = sessionStorage.getItem("adpilot.review.name") || ""; } catch (e) {}

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }
  function safeMedia(u) { return (typeof u === "string" && /^\/m\/(image|video)\/[A-Za-z0-9_-]+\?/.test(u)) ? u : ""; }
  function safeColor(c) { return (typeof c === "string" && /^#[0-9a-fA-F]{6}$/.test(c)) ? c : ""; }

  function api(path, body) {
    var opt = {method: body ? "POST" : "GET", headers: {"X-Review-Token": token}, credentials: "omit", cache: "no-store"};
    if (body) { opt.headers["Content-Type"] = "application/json"; opt.body = JSON.stringify(body); }
    return fetch(path, opt).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (d) {
        if (!r.ok) { var e = new Error((d && d.detail) || t("failed")); e.status = r.status; throw e; }
        return d;
      });
    });
  }

  function applyBranding(b) {
    b = b || {};
    var acc = safeColor(b.accent);
    if (acc) document.documentElement.style.setProperty("--accent", acc);
    var ink = safeColor(b.ink);
    if (ink) document.documentElement.style.setProperty("--ink", ink);
    var name = document.getElementById("rv-agency");
    name.textContent = b.name || "";
    if (b.name) document.title = b.name + " — " + (state && state.title ? state.title : "Review");
    var logo = document.getElementById("rv-logo");
    var lu = safeMedia(b.logo_url);
    if (lu) { logo.src = lu; logo.alt = b.name || ""; logo.hidden = false; } else { logo.hidden = true; }
    document.getElementById("rv-powered").hidden = b.poweredBy === false;
  }

  function staticText() {
    document.documentElement.lang = lang;
    var nodes = document.querySelectorAll("[data-i18n]");
    for (var i = 0; i < nodes.length; i++) nodes[i].textContent = t(nodes[i].getAttribute("data-i18n"));
    document.getElementById("rv-lang").value = lang;
  }

  function fmtTime(sec) {
    sec = Math.max(0, Math.round(sec || 0));
    return Math.floor(sec / 60) + ":" + ("0" + (sec % 60)).slice(-2);
  }

  function renderError(msg) {
    var main = document.getElementById("rv-main");
    main.textContent = "";
    var box = el("div", "rv-error");
    box.appendChild(el("p", "", msg));
    main.appendChild(box);
  }

  function commentLine(c, n) {
    var row = el("div", "rv-c");
    row.appendChild(el("b", "", (c.author && c.author.name) || ""));
    var tag = "";
    if (c.pin && typeof c.pin.t === "number") tag = "@" + fmtTime(c.pin.t);
    else if (c.pin && typeof c.pin.x === "number") tag = "#" + n;
    if (tag) row.appendChild(el("span", "rv-at", tag));
    if (c.version) row.appendChild(el("span", "rv-at", "v" + c.version));
    row.appendChild(el("div", "", c.text || ""));
    return row;
  }

  function renderItem(it) {
    var card = el("article", "rv-card");
    var mine = (state.comments || []).filter(function (c) { return c.item === it.index; });
    var img = safeMedia(it.image_url), vid = safeMedia(it.video_url), video = null;
    if (img || vid) {
      var media = el("div", "rv-media");
      if (vid) {
        video = document.createElement("video");
        video.src = vid; video.controls = true; video.preload = "metadata"; video.playsInline = true;
        media.appendChild(video);
      } else {
        var im = document.createElement("img");
        im.src = img; im.alt = it.label || it.headline || "";
        media.appendChild(im);
        var n = 0;
        mine.forEach(function (c) {
          if (c.pin && typeof c.pin.x === "number" && typeof c.pin.y === "number") {
            n += 1;
            var p = el("span", "rv-pin", String(n));
            p.style.left = (c.pin.x * 100) + "%"; p.style.top = (c.pin.y * 100) + "%";
            media.appendChild(p);
          }
        });
        if (state.status === "pending") {
          media.addEventListener("click", function (ev) {
            var r = media.getBoundingClientRect();
            var x = Math.min(1, Math.max(0, (ev.clientX - r.left) / r.width));
            var y = Math.min(1, Math.max(0, (ev.clientY - r.top) / r.height));
            draftPins[it.index] = {x: Math.round(x * 10000) / 10000, y: Math.round(y * 10000) / 10000};
            var old = media.querySelector(".rv-pin.draft");
            if (old) old.parentNode.removeChild(old);
            var d = el("span", "rv-pin draft", "+");
            d.style.left = (x * 100) + "%"; d.style.top = (y * 100) + "%";
            media.appendChild(d);
          });
        }
      }
      card.appendChild(media);
    }
    var body = el("div", "rv-body");
    body.appendChild(el("span", "rv-kind", [it.kind, it.platform].filter(Boolean).join(" · ")));
    if (it.label) body.appendChild(el("h3", "", it.label));
    if (it.headline) body.appendChild(el("h3", "", it.headline));
    if (it.primaryText) body.appendChild(el("p", "", it.primaryText));
    if (it.caption) body.appendChild(el("p", "", it.caption));
    if (it.cta) body.appendChild(el("span", "rv-pill", it.cta));
    if (it.link) body.appendChild(el("span", "rv-hint", it.link));
    card.appendChild(body);

    var cbox = el("div", "rv-comments");
    cbox.appendChild(el("span", "rv-label", t("comments")));
    if (!mine.length) cbox.appendChild(el("span", "rv-hint", t("no_comments")));
    var pinNo = 0;
    mine.forEach(function (c) {
      if (c.pin && typeof c.pin.x === "number") pinNo += 1;
      cbox.appendChild(commentLine(c, pinNo));
    });
    if (state.status === "pending") {
      var form = el("form", "rv-form");
      var ta = document.createElement("textarea");
      ta.placeholder = t("add_comment"); ta.maxLength = 2000; ta.setAttribute("aria-label", t("add_comment"));
      form.appendChild(ta);
      var atTime = null;
      if (video) {
        var lab = el("label", "rv-hint");
        atTime = document.createElement("input"); atTime.type = "checkbox"; atTime.checked = true;
        lab.appendChild(atTime); lab.appendChild(document.createTextNode(" " + t("at_time")));
        form.appendChild(lab);
      } else if (img) {
        form.appendChild(el("span", "rv-hint", t("pin_hint")));
      }
      var row = el("div", "rv-row");
      var send = el("button", "rv-btn", t("send")); send.type = "submit";
      row.appendChild(send);
      form.appendChild(row);
      form.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var text = ta.value.trim();
        if (!text) { ta.focus(); ta.placeholder = t("need_text"); return; }
        var pin = draftPins[it.index] || null;
        if (video && atTime && atTime.checked) pin = {t: Math.round((video.currentTime || 0) * 100) / 100};
        send.disabled = true;
        api("/review/api/comments", {item: it.index, text: text, pin: pin, name: currentName()})
          .then(function () { delete draftPins[it.index]; return load(); })
          .catch(function (e) { send.disabled = false; alert(e.message); });
      });
      cbox.appendChild(form);
    }
    card.appendChild(cbox);
    return card;
  }

  var nameInput = null;
  function currentName() {
    var v = nameInput ? nameInput.value.trim().slice(0, 80) : nameVal;
    nameVal = v;
    try { sessionStorage.setItem("adpilot.review.name", v); } catch (e) {}
    return v;
  }

  function render() {
    var main = document.getElementById("rv-main");
    main.textContent = "";
    var head = el("section", "rv-head");
    head.appendChild(el("h1", "", state.title || ""));
    var meta = el("div", "rv-meta");
    meta.appendChild(el("span", "rv-pill st-" + state.status, t("st_" + state.status)));
    meta.appendChild(el("span", "rv-pill", t("version") + " " + (state.version || 1)));
    if (state.brand) meta.appendChild(el("span", "rv-pill", state.brand));
    head.appendChild(meta);
    if (state.note) head.appendChild(el("p", "rv-note", state.note));
    main.appendChild(head);

    var nameWrap = el("div", "rv-form");
    var nl = el("label", "rv-label", t("your_name"));
    nameInput = document.createElement("input");
    nameInput.id = "rv-name"; nameInput.maxLength = 80; nameInput.value = nameVal || state.reviewer || "";
    nl.setAttribute("for", "rv-name");
    nameWrap.appendChild(nl); nameWrap.appendChild(nameInput);
    if (state.status === "pending") main.appendChild(nameWrap);

    var grid = el("section", "rv-items");
    (state.items || []).forEach(function (it) { grid.appendChild(renderItem(it)); });
    main.appendChild(grid);

    if (state.status === "pending") {
      var dec = el("section", "rv-decide");
      dec.appendChild(el("h2", "", t("decide")));
      var f = el("div", "rv-form");
      var note = document.createElement("textarea");
      note.placeholder = t("note"); note.maxLength = 2000; note.setAttribute("aria-label", t("note"));
      f.appendChild(note);
      var row = el("div", "rv-row");
      var ok = el("button", "rv-btn pri", t("approve")); ok.type = "button";
      var ch = el("button", "rv-btn warn", t("request_changes")); ch.type = "button";
      row.appendChild(ok); row.appendChild(ch);
      f.appendChild(row);
      dec.appendChild(f);
      function decide(kind) {
        ok.disabled = ch.disabled = true;
        api("/review/api/decision", {decision: kind, note: note.value.trim(), name: currentName()})
          .then(function () { return load(kind === "approve" ? t("done_approved") : t("done_changes")); })
          .catch(function (e) { ok.disabled = ch.disabled = false; alert(e.message); });
      }
      ok.addEventListener("click", function () { decide("approve"); });
      ch.addEventListener("click", function () { decide("request_changes"); });
      main.appendChild(dec);
    } else if (state.decidedBy) {
      main.appendChild(el("p", "rv-note", t("decided") + ": " + state.decidedBy + (state.decidedAt ? " · " + state.decidedAt : "")));
    }

    var trail = el("section", "rv-trail");
    trail.appendChild(el("h2", "", t("trail")));
    var ol = el("ol");
    (state.events || []).forEach(function (e) {
      var li = el("li");
      li.appendChild(el("span", "rv-at", (e.ts || "").replace("T", " ").replace("Z", "")));
      li.appendChild(document.createTextNode(((e.actor && e.actor.name) || "") + " " + t("a_" + e.action) +
        (e.version ? " (v" + e.version + ")" : "")));
      ol.appendChild(li);
    });
    trail.appendChild(ol);
    main.appendChild(trail);
  }

  function load(flash) {
    return api("/review/api/session").then(function (d) {
      state = d;
      applyBranding(d.branding);
      render();
      if (flash) {
        var m = el("p", "rv-note", flash);
        var main = document.getElementById("rv-main");
        main.insertBefore(m, main.firstChild);
      }
    }).catch(function (e) {
      renderError(e.status === 401 || e.status === 404 ? t("invalid") : (e.message || t("failed")));
    });
  }

  document.getElementById("rv-lang").addEventListener("change", function (ev) {
    lang = STR[ev.target.value] ? ev.target.value : "en";
    try { localStorage.setItem("adpilot.review.lang", lang); } catch (e) {}
    staticText();
    if (state) render();
  });
  staticText();
  if (!/^rv1\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(token)) { renderError(t("invalid")); return; }
  load();
})();
