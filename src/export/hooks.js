// Slide captions travel in loose and zipped kits. Keep repost copy in its own labelled section.
const slideCaptions = X.text.slideCaptions;
X.text.slideCaptions = function (spec) {
  const file = slideCaptions(spec);
  const alternatives = spec.hook?.alternates;
  if (!alternatives?.length) return file;
  const covers = alternatives.map(a => CS.core.text.parseMarkup(a.cover || "").plain.replace(/\s+/g, " ").trim()).filter(Boolean);
  if (!covers.length) return file;
  const heading = spec.locale?.dialect === "en" ? "Alternate covers" : "أغلفة بديلة";
  const section = "\n\n" + heading + "\n" + covers.map((cover, i) => (i + 1) + ". " + cover).join("\n") + "\n";
  return textFile(file.path, new TextDecoder().decode(file.bytes).trimEnd() + section);
};
