// The two words of the look-bar policy of the video tests (see the header of tests/video/trust.test.mjs), kept apart so the runner can read them without loading the engine.
/** CS_REQUIRE_HW_VIDEO=1: a machine with a hardware encoder runs the release suite, so a look bar can never pass by skipping. */
export const REQUIRE_HW_VIDEO = process.env.CS_REQUIRE_HW_VIDEO === "1";
/** What run.mjs looks for in a skip reason to list, in its last lines, the tests that did not prove their look. */
export const NO_ENCODER_MARK = "no encoder reaches the bar";
