// Public, synthetic artwork keeps these portable fixtures independent of anyone's personal brand library.
const bust = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 500">
<defs><linearGradient id="coat" x2=".7" y2="1" gradientUnits="objectBoundingBox"><stop stop-color="#bd5b35"/><stop offset="1" stop-color="#381c25"/></linearGradient></defs>
<path fill="url(#coat)" d="M12 500c2-82 22-141 88-173l56-26 61-3 64 26c41 15 63 46 78 83l41 93z"/>
<path fill="#f4b481" d="m149 309 8-56 64 1 9 52-14 37c-24 11-50 5-67-34z"/>
<path fill="#c88164" d="m155 272 64-21 5 32c-20 21-46 30-71 24z"/>
<path fill="#f6bf91" d="M122 155c0-56 121-68 126-9l-3 68c-2 37-30 65-60 63-37-3-58-37-62-68-21 1-29-27-16-36 4-4 10-4 17 2z"/>
<path fill="#30232b" d="M122 198c-14-27-20-56-10-79-7-29 10-41 30-37 7-13 23-25 45-18 19-6 31-1 41 9 24-3 32 19 28 35 12 17 4 32-10 45l-3 28-10-1-1-32c-21 2-36-13-39-29-18 15-38 22-59 18l-3 58z"/>
<path fill="none" stroke="#71483c" stroke-linecap="round" stroke-width="4" d="m151 177 15-3m33 0 15 4m-32 4-4 24 9 1m-21 22c10 9 27 9 37-2"/>
<path fill="#352b30" d="M136 174c13-6 30-8 40-1l6 3 8-3c13-7 30-4 44 1v5l-5 1c-4 19-15 26-30 19-7-4-10-10-12-17h-9c-1 12-12 24-29 19-9-3-14-11-16-21l-6-2v-4z"/>
<path fill="#d49e83" d="M139 178c12-5 25-5 34-1-1 12-9 21-20 19-9-2-13-8-14-18zm55-1c10-4 24-4 33 1-2 11-9 19-19 18-7-1-13-9-14-19z"/>
<path fill="#272933" d="m143 321 37 35 52-37-13 181H133z"/>
<path fill="none" stroke="#ed9c69" stroke-width="5" d="m125 328-13 40 27 17-13 40m119-95 13 39-27 18 11 37"/>
<path fill="#f4b481" d="m286 443 41-25-5-11-20 6 13-24c2-5 8-10 12-13l32-21c7-4 12 0 8 6l-21 17 30-16c9-4 12 2 5 7l-28 18 29-12c9-3 12 4 3 9l-27 14 20-4c9-1 10 6 3 10l-43 21-36 40z"/>
<path fill="#aa513d" d="m246 500 17-57 32-20 25 31-27 46z"/>
</svg>`;
const presenter = {
  id: "demo-presenter", kind: "image", mime: "image/svg+xml", width: 400, height: 500,
  alt: "An illustrated presenter wearing glasses and gesturing with an open hand.",
  ref: "data:image/svg+xml;base64," + Buffer.from(bust).toString("base64"), aiGenerated: false,
};

const english = {
  cover: { headline: "5 ideas for a\n==stronger cover==", sub: "A writing guide" },
  rehook: { headline: "Start with the ==first line==", sub: "Show what the reader will learn.", bridge: "Try it on your next slide" },
  item: { title: "Lead with the result", body: "Tell readers what they can do by the end.", bridge: "Now make it concrete" },
  step: { title: "Give each slide one job", body: "If you need two ideas, give each a slide.", bridge: "Look at the example" },
  stat: { title: "read the first two slides", body: "Give the second slide a reason to stay.", bridge: "Compare the two versions" },
  compare: { title: "Before and after", sides: [{ label: "Before", text: "A title that names a topic" }, { label: "After", text: "A title with a clear benefit" }], bridge: "Test the assumption" },
  "myth-fact": { title: "Myth or fact?", sides: [{ label: "Myth", text: "More slides always get more saves" }, { label: "Fact", text: "Readers keep advice they can use" }], bridge: "A writer puts it this way" },
  quote: { body: "Give the reader one idea to carry away.", attribution: "A writing workshop note", bridge: "Here is an example" },
  "story-beat": { title: "One line changed", body: "We rewrote the opening and watched the saves for a week.", bridge: "See what happened" },
  proof: { title: "The same topic, retold", body: "One new opening. Compare the two weeks in the sample chart.", bridge: "Check it before posting" },
  checklist: { title: "Before you publish", bullets: ["Promise a clear result", "Read it on a phone", "Put value on slide two", "End with one action"], bridge: "Keep the short version" },
  summary: { title: "The short version", bullets: ["Start with the result", "One idea per slide", "Make the opening specific"] },
  setup: { title: "What you need", bullets: ["A phone or laptop", "Ten quiet minutes", "Your draft"], bridge: "You are ready to start" },
  grid: { title: "A cover in four parts", bridge: "Put them in order" },
  timeline: { title: "From idea to post", bridge: "Start with the first step" },
  testimonial: { body: "A clearer opening helped readers find the bit they wanted to save.", attribution: "A workshop participant", bridge: "Try the template" },
  offer: { title: "The writing template", bullets: ["12 editable slides", "Worked examples"], cta: { kind: "keyword-dm", text: "Send the word TEMPLATE" } },
  share: { headline: "Send this to a writer", sub: "Give someone a starting point." },
  poster: { kicker: "Writing guide", headline: "Lead with ==value==", sub: "Show the benefit.", bullets: ["One opening line", "One example", "One action"], cta: { kind: "save", text: "Save for later" } },
  cta: { title: "Keep this for later", body: "Use it for your next draft.", cta: { kind: "save", text: "Save this guide" } },
};

// A synthetic pose library: the fixture figure in five colours, three with cut-outs for both fade edges and two as framed portraits only.
const POSES = { presenting: ["#bd5b35", true], pointing: ["#3a7bd5", true], thinking: ["#2f9e6f", false], "arms-crossed": ["#8e5bd5", true], talking: ["#d5a83a", false] };
function poseAsset(id, color) {
  const svg = bust.replace("#bd5b35", color);
  return { id, kind: "image", mime: "image/svg+xml", width: 400, height: 500, alt: "A synthetic presenter pose.",
    ref: "data:image/svg+xml;base64," + Buffer.from(svg).toString("base64"), aiGenerated: false };
}
export function presenceLibrary() {
  const assets = [], poses = {};
  for (const [name, [color, cutout]] of Object.entries(POSES)) {
    const id = "demo-pose-" + name;
    assets.push(poseAsset(id, color));
    poses[name] = cutout ? { cutoutByFadeEdge: { left: id, right: id } } : { portraitAssetId: id };
  }
  return { assets, presenter: { version: 1, frequency: "every-fitting", poses } };
}

export function presenceCatalog(showcase, { library = false } = {}) {
  const spec = structuredClone(showcase);
  const en = spec.locale.dialect === "en";
  spec.assets.push(presenter);
  if (library) spec.assets.push(...presenceLibrary().assets);
  spec.cover.presenter = { assetId: presenter.id, treatment: "cutout" };
  spec.style.metaLabel = en ? "Writing guide" : "دليل الكتابة";
  const sourceLabel = en ? "Illustrative data · Oct 2026" : "بيانات توضيحية · أكتوبر 2026";
  spec.sources.forEach(s => Object.assign(s, { ref: sourceLabel, shortLabel: sourceLabel }));
  const grid = en ? ["Promise", "Example", "Type", "Action"] : ["الوعد", "المثال", "الخط", "الدعوة"];
  const timeline = en ? ["Draft", "Edit", "Publish"] : ["اكتب", "راجع", "انشر"];
  for (const slide of spec.slides) {
    if (en) Object.assign(slide, english[slide.type]);
    if (slide.type === "cover") {
      delete slide.kicker;
      if (!en) Object.assign(slide, { headline: "5 أفكار\n==لغلاف أقوى==", sub: "ابدأ من هنا" });
    }
    if (slide.type === "stat" || slide.type === "proof") slide.attribution = sourceLabel;
    if (slide.type === "cover" && spec.assets.some(a => a.id === "a1")) slide.media = { slot: "screenshot", assetId: "a1" };
    if (slide.type === "grid" || slide.type === "timeline")
      slide.items = (slide.type === "grid" ? grid : timeline).map(title => ({ title }));
  }
  return spec;
}
