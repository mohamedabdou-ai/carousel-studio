/* brandbook/index.js · CS.ui.brandBook (CONTRACT 4.8). */

CS.ui.brandBook = { mount: mountBook };
CS.ui.mountBrandHome = mountBrandHome;
CS.ui._.firstRunHint = FirstRunHint;
CS.ui._pure = CS.ui._pure || {};
CS.ui._pure.motionLabel = motionLabel;
Object.assign(CS.ui._, { looksSection: LooksSection, coverChooser: CoverChooser, chooseCover: chooseCover, toolSheet: ToolSheet, watchKeyboard: watchKeyboard });
Object.assign(CS.ui._pure, {
  sheetNext: sheetNext, keyboardInset: keyboardInset, isEditableEl: isEditableEl, swapHookSpec: swapHookSpec, thumbKey: thumbKey, lookFrame: lookFrame, quickChoices: quickChoices, lookEntries: lookEntries, personalLookOf: personalLookOf, styleForLook: styleForLook,
  galleryModel: galleryModel, tileScheduler: tileScheduler, TILE_LOOPS: TILE_LOOPS,
  lookPreviewSpec: lookPreviewSpec, coverCandidates: coverCandidates, coverOrder: coverOrder, coverPreviewSpec: coverPreviewSpec
});
Object.assign(CS.ui._.screens, { preview: PreviewScreen, motion: MotionScreen, copy: CopyScreen, export: ExportScreen, about: AboutScreen });

Object.assign(CS.ui._, { factsPanel: FactsPanel, presentTeamAdds: presentTeamAdds, revealTeamAdds: revealTeamAdds });
Object.assign(CS.ui._pure, { factsModel: factsModel, factsTexts: factsTexts, teamAddsModel: teamAddsModel });
