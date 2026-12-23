// Run these post-dependent policies inside the normal text gates, before reporting or export.
const coverGate = TEXT_GATES.find(([id]) => id === "C1");
const measureCover = coverGate[1];
coverGate[1] = (ctx, out) => {
  const findings = [];
  measureCover(ctx, findings);
  if (ctx.spec.ext?.source === "creator-script") {
    for (const finding of findings) {
      const severity = ctx.R.checks[finding.rule]?.def.creatorScriptSev;
      if (severity) finding.sev = severity;
    }
  }
  out.push(...findings);
};

function keywordWords(value) {
  return (strip(value || "").toLowerCase().replace(/ـ/g, "").match(/[\p{L}\p{N}]+/gu) || []).join(" ");
}

/** The word without its definite article: the keyword «هوك» is a topic word of a topic that says «الهوك». */
const keywordStem = (word) => (word.startsWith("ال") && word.length > 4 ? word.slice(2) : word);

const callGate = TEXT_GATES.find(([id]) => id === "C4");
const checkCall = callGate[1];
callGate[1] = (ctx, out) => {
  checkCall(ctx, out);
  const asset = ctx.spec.captionPack?.asset || {}, settings = ctx.brand?.ext || {};
  const keyword = keywordWords(asset.keyword), promise = keywordWords(asset.description);
  const topic = keywordWords([ctx.spec.brief?.topic || "", ...ctx.slides.filter(s => !s.cta)
    .flatMap(s => slideFields(s).map(f => f.text))].join(" ")).split(" ");
  for (const slide of ctx.slides.filter(s => s.cta?.kind === "keyword-dm")) {
    const target = { slide: slide.id, el: slide.id + ".cta" };
    if (out.some(f => f.rule === "C4.intent" && f.el === target.el)) continue;
    const copy = " " + keywordWords([slide.title, slide.body, slide.cta.text].join(" ")) + " ";
    // The local validator checks auto-reply setup. On a shared page check only the promise in the post.
    const shared = CS.core.publicPage && CS.core.publicPage.brand === ctx.brand;
    if (active(ctx, "C4.keyword-promise", slide) && !((shared || settings.commentAutoReply === true) && keyword &&
        topic.some(t => keywordStem(t) === keywordStem(keyword)) && copy.includes(" " + keyword + " ") && promise && promise !== keyword && copy.includes(" " + promise + " "))) {
      emit(ctx, out, "C4.keyword-promise", target);
    }
    const repeated = ctx.history.slice().reverse().find(h => keyword &&
      keywordWords(settings.hookHistory?.[h.postId]?.keyword || h.keyword) === keyword);
    if (repeated && active(ctx, "C4.keyword-repeat", slide)) emit(ctx, out, "C4.keyword-repeat", repeated.postId ?
      { ...target, vars: { post: repeated.postId } } :
      { ...target, msg: { ar: "كلمة التعليق دي اتستخدمت في بوست سابق.", en: "This comment keyword was already used on an earlier post." } });
  }
};
