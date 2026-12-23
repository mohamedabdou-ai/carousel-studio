/* brandbook/firstrun.js · the first-run hint: three short steps, shown until the creator dismisses it, remembered on this device. */

var FIRST_RUN_KEY = "cs-hint-done";
var firstRunClosed = false;   // storage can be blocked: the hint still stays closed for the rest of this page

function FirstRunHint(ctx) {
  var store = CS.ui._.local;
  if (firstRunClosed || store.get(FIRST_RUN_KEY, "") === "1") return null;
  var steps = ["hint.1", "hint.2", "hint.3"];
  var headId = U.uid("hint");
  var el = h("aside", { class: "ui-firstrun", role: "region", "aria-labelledby": headId, dataset: { csHint: "first-run" } });
  function close() {
    var hadFocus = !!(el.contains && document.activeElement && el.contains(document.activeElement));
    firstRunClosed = true;
    store.set(FIRST_RUN_KEY, "1");
    el.className += " is-out";
    setTimeout(function () { if (el.remove) el.remove(); }, 180);
    if (hadFocus) {   // the button that had focus is going away: hand focus to the page heading
      var heading = document.querySelector(".ui-screen:not([hidden]) h1");
      if (heading) { heading.setAttribute("tabindex", "-1"); heading.focus({ preventScroll: true }); }
    }
  }
  el.appendChild(h("div", { class: "ui-firstrun-head" },
    h("h2", { class: "ui-h3", id: headId }, t("hint.title")),
    h("button", { type: "button", class: "ui-btn ui-btn--icon ui-btn--ghost", "aria-label": t("common.close"), onclick: close }, icon("x"))));
  el.appendChild(h("ol", { class: "ui-firstrun-steps" }, steps.map(function (s, i) {
    return h("li", {}, h("span", { class: "ui-firstrun-n", "aria-hidden": "true", dir: "ltr" }, U.uiNumber(i + 1)), h("span", { html: bidi(t(s)) }));
  })));
  el.appendChild(h("button", { type: "button", class: "ui-btn ui-btn--secondary", dataset: { csAction: "dismiss-hint" }, onclick: close }, t("hint.done")));
  return el;
}
