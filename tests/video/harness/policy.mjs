// The two words of the look-bar policy of the video tests (see the header of tests/video/trust.test.mjs), kept apart so the runner can read them without loading the engine.
/** CS_REQUIRE_HW_VIDEO=1: a machine with a hardware encoder runs the release suite, so a look bar can never pass by skipping. */
export const REQUIRE_HW_VIDEO = process.env.CS_REQUIRE_HW_VIDEO === "1";
/** What run.mjs looks for in a skip reason to list, in its last lines, the tests that did not prove their look. */
export const NO_ENCODER_MARK = "no encoder reaches the bar";
/** What run.mjs also looks for: the tool or the encoder that would measure a look is missing on this machine (no ffmpeg, no H.264 encoder, no hardware encoder). */
export const CANNOT_MEASURE_MARK = "cannot be measured on this machine";
/**
 * The one way a video test gives up because the machine cannot measure its look: a skip that names the reason and is listed in the last lines of run.mjs, and
 * under CS_REQUIRE_HW_VIDEO=1 a failure, so a release run cannot pass with a look nobody measured.
 */
export function cannotMeasure(t, why) {
  const text = `${CANNOT_MEASURE_MARK}: ${why}`;
  if (REQUIRE_HW_VIDEO) t.fail(text + "; CS_REQUIRE_HW_VIDEO=1 does not allow a skip");
  t.skip(text);
}
