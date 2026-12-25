/* week/index.js · the public surface of CS.week, and how its page starts. */

function weekBlock(id) {
  var node = document.getElementById(id);
  return node ? JSON.parse(node.textContent) : null;
}

/** Read the page's own blocks and draw. `show(post, slide, alt)`, when given, draws a slide that has no ready picture. */
function startWeek(app, show) {
  var brand = weekBlock("cs-brand") || {}, config = weekBlock("cs-config") || {};
  loadUiStrings();
  setUiDigits(config.digits);
  setUiDialect(config.uiDialect);
  mountWeek(app, { week: weekBlock("cs-week"), pictures: weekBlock("cs-week-pictures") || {}, brand: brand, show: show });
}

CS.week = {
  start: startWeek,
  _pure: { startAnswers: startAnswers, keptAnswers: keptAnswers, answerOf: answerOf, tally: tally, summary: summary, replyText: replyText, changesOf: changesOf, newWords: newWords, loadUiStrings: loadUiStrings, setUiDialect: setUiDialect }
};
