/* week/base.js · the week page shares the Studio's helpers (../ui) but not its engine: the two things they ask of the engine, when it is not on the page. */

if (!CS.emit) CS.emit = function () {};
if (!CS.core) {
  CS.core = { text: { digits: { convert: function (s, to) {
    var latin = String(s).replace(/[٠-٩]/g, function (d) { return String(d.charCodeAt(0) - 0x660); });
    return to === "arabic-indic" ? latin.replace(/[0-9]/g, function (d) { return String.fromCharCode(0x660 + +d); }) : latin;
  } } } };
}
