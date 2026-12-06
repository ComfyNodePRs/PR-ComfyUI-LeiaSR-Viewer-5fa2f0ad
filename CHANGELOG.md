# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [1.1.0] - 2026-12-06

### Added

- **output format** switch (`full` / `half`) for `stereo_image` and `stereo_video`, right under the format switch, which is now labelled **input format**. `half` saves half side-by-side, each eye squeezed to half width. Defaults to `full`, so results are unchanged. Workflows saved before this get `full` when loaded.

## [1.0.1] - 2026-12-05

### Changed

- The `half_resolution` toggle is now shown as a **format** switch reading `full` / `half`, placed right under `layout`. Saved workflows keep working, because the stored input name and values are unchanged.
- Example workflow notes now say to use `format`, and that viewer key changes are included in the saved output.

## [1.0.0] - 2026-12-05

First release.

### Added

- **LeiaSR 3D Display Viewer** node (`image/stereo`). It shows ComfyUI images and videos in glasses-free 3D on LeiaSR lenticular monitors such as the Samsung Odyssey 3D (G90XF). It uses the installed LeiaSR runtime directly through ctypes, so no SDK, Unity/Unreal plug-in or C++ compiler is needed.
- Viewer runs as a separate process, so a runtime or driver fault can't crash ComfyUI. It talks to the node over `127.0.0.1` only.
- **Stereo input:** side-by-side, crossed, top-bottom and bottom-top layouts; half-SBS/half-TB; separate left/right images; image batches played at `fps` or stepped by hand.
- **2D + depth input:** separate depth map or packed `image|depth` picture. Both eye views are built on the GPU, controlled by `depth_strength`, `depth_focus` and `depth_invert`.
- **Video input:** streams the file at its own frame rate and loops it, with audio played through the default Windows output and the picture kept in step with it. Includes a `volume` setting, mute and seeking.
- **Resizable window** (the default) that keeps the 3D effect while moved or resized, with `F11` switching to fullscreen. Includes a `monitor` setting.
- **Outputs** `stereo_image` and `stereo_video`, for saving the full side-by-side result. Each is computed only when connected. Video output is converted frame by frame to H.264 and keeps the frame rate and audio.
- **Viewer keys** for swap, convergence, depth strength and focus, fit, pause, frame stepping, seeking, restart and mute.
- **Viewer key changes carry into the saved output.** The node re-runs with them when the workflow is queued again.
- **Live widget sync:** the node's widgets follow viewer key changes within about a second, and values typed on the node are never overwritten.
- Five example workflows: stereo image, 2D + depth (Depth Anything V2), 2D + depth (Depth Anything V3), stereo video, and 2D video to depth video.
- Install guide, user guide, `requirements.txt` and MIT license.

[1.1.0]: https://github.com/slowque-stack/ComfyUI-LeiaSR-Viewer/compare/v1.0.1...v1.1.0
[1.0.1]: https://github.com/slowque-stack/ComfyUI-LeiaSR-Viewer/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/slowque-stack/ComfyUI-LeiaSR-Viewer/releases/tag/v1.0.0
