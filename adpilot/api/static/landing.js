/* AdPilot landing page behaviour: phone menu sheet and the cookie notice.
   External same-origin file (strict CSP, no inline handlers); no innerHTML. */
(function () {
  "use strict";
  var root = document.documentElement;
  root.classList.add("js");

  // ---- phone menu: a button that opens a sheet of the same links ----
  var btn = document.getElementById("menu-btn");
  var sheet = document.getElementById("sheet");
  if (btn && sheet) {
    var label = btn.querySelector(".menu-t");
    var setOpen = function (open, restoreFocus) {
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      sheet.hidden = !open;
      if (label) label.textContent = btn.getAttribute(open ? "data-close" : "data-open") || "";
      if (open) {
        var first = sheet.querySelector("a");
        if (first) first.focus();
      } else if (restoreFocus) {
        btn.focus();
      }
    };
    btn.addEventListener("click", function () {
      setOpen(btn.getAttribute("aria-expanded") !== "true", false);
    });
    sheet.addEventListener("click", function (e) {
      var t = e.target;
      if (t && t.closest && t.closest("a")) setOpen(false, false);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && btn.getAttribute("aria-expanded") === "true") setOpen(false, true);
    });
    // widening the window past the phone layout closes the sheet
    if (window.matchMedia) {
      var wide = window.matchMedia("(min-width: 66.01rem)");
      var onWide = function () { if (wide.matches) setOpen(false, false); };
      if (wide.addEventListener) wide.addEventListener("change", onWide);
      else if (wide.addListener) wide.addListener(onWide);
    }
  }

  // ---- cookie notice: informational only (essential storage), dismissible ----
  var KEY = "ap_cookie_ack";
  var box = document.getElementById("cookie");
  var ok = document.getElementById("cookie-ok");
  var acked = false;
  try { acked = window.localStorage.getItem(KEY) === "1"; } catch (err) { acked = false; }
  if (box && !acked) {
    box.hidden = false;
    if (ok) {
      ok.addEventListener("click", function () {
        try { window.localStorage.setItem(KEY, "1"); } catch (err) { /* private mode: hide for this view only */ }
        box.hidden = true;
      });
    }
  }
})();
