/* brandbook/css.js · the way to the Brand Book's stylesheet.
 *
 * The stylesheet itself (about 9 KB) is src/bookcss/bookcss.js, part of cs-export.js, which loads before this chunk: cs-brandbook.js has no room for it.
 * It is read once, at load. A page without cs-export.js gets a clear E_DEP_LOAD when the book is mounted or printed, never an unstyled book. */

var BB_CSS_TEXT = CS.export && CS.export._bookCss;

function bookCss() {
  var text = BB_CSS_TEXT || (CS.export && CS.export._bookCss);
  if (typeof text !== "string" || !text) throw new CS.CSError("E_DEP_LOAD", "The Brand Book styles are not loaded (cs-export.js).");
  return text;
}
