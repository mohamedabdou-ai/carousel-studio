/* week/index.js · the public surface of CS.week, and how its page starts. */

function weekBlock(id) {
  var node = document.getElementById(id);
  return node ? JSON.parse(node.textContent) : null;
}

/** Read the page's own blocks and draw. */
function startWeek(app) {
  var brand = weekBlock("cs-brand") || {}, config = weekBlock("cs-config") || {};
  loadUiStrings();
  setUiDigits(config.digits);
  setUiDialect(config.uiDialect);
  mountWeek(app, { week: weekBlock("cs-week"), pictures: weekBlock("cs-week-pictures") || {}, live: weekBlock("cs-week-live"), brand: brand });
}

CS.week = {
  start: startWeek,
  _pure: { startAnswers: startAnswers, keptAnswers: keptAnswers, heard: heard, answerOf: answerOf, unsaid: unsaid, tally: tally, summary: summary, replyText: replyText, changesOf: changesOf, newWords: newWords, lengthNow: lengthNow, readNote: readNote, movedParts: movedParts, changeOf: changeOf, withChange: withChange, readAnswer: readAnswer, askText: askText, refusals: refusals, reasonOf: reasonOf, spelledRight: spelledRight, limitsOf: limitsOf, answerStore: answerStore, progress: progress, noteTaker: noteTaker, loadUiStrings: loadUiStrings, setUiDialect: setUiDialect }
};
