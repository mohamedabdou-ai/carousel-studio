/* brandbook/index.js · CS.ui.brandBook (CONTRACT 4.8). */

CS.ui.brandBook = { mount: mountBook };
CS.ui.mountBrandHome = mountBrandHome;
CS.ui._.firstRunHint = FirstRunHint;
CS.ui._pure = CS.ui._pure || {};
CS.ui._pure.motionLabel = motionLabel;
Object.assign(CS.ui._.screens, { preview: PreviewScreen, motion: MotionScreen, copy: CopyScreen, export: ExportScreen, about: AboutScreen });
