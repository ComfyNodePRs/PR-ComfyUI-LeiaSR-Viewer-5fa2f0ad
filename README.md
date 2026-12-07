# ComfyUI LeiaSR 3D Display Viewer

[![Comfy Registry](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fapi.comfy.org%2Fnodes%2Fcomfyui-leiasr-viewer&query=%24.downloads&label=Comfy%20Registry&suffix=%20installs&color=blue)](https://registry.comfy.org/nodes/comfyui-leiasr-viewer)

Shows stereo images and videos, or a 2D image plus a depth map, from ComfyUI in glasses-free 3D on a LeiaSR (Simulated Reality) lenticular monitor, such as the Samsung Odyssey 3D (G90XF).

The node **LeiaSR 3D Display Viewer** (category `image/stereo`) opens a viewer on the display. The installed LeiaSR runtime's eye-tracked weaver interlaces the two eye views every frame. Running the node again replaces the image in the open viewer.

![2D photo + Depth Anything V2 depth map into the LeiaSR viewer, saving the side-by-side result](docs/images/workflow_2d_plus_depth.png)

*The `LeiaSR_2D_plus_depth` example: a photo and its Depth Anything V2 depth map go into the viewer, which shows them in 3D on the monitor and outputs the side-by-side stereo pair for Save Image.*

![The viewer window on a Samsung Odyssey 3D, captured from the screen](docs/images/viewer_window.png)

*The viewer as a window on the 3D monitor, showing the sample test pattern. This is a raw screen capture, so it shows the interlaced picture sent to the lenticular lens, not the 3D effect: the "screen" circle has no disparity and looks sharp, while "behind" and "front" appear doubled. Close up (below, 3× enlarged), the two eye views are woven together in fine slanted stripes that follow the lens and your tracked eye position.*

![Close-up of the interlaced eye views at the edge of the "front" circle](docs/images/viewer_weave_detail.png)

**Docs:** [Install Guide](docs/INSTALL.md) · [User Guide](docs/USER_GUIDE.md)

## Quick install

```powershell
cd <ComfyUI folder>\custom_nodes
git clone https://github.com/slowque-stack/ComfyUI-LeiaSR-Viewer.git
```

Restart ComfyUI. ComfyUI portable already has the Python packages; for other installs run `pip install -r requirements.txt` with ComfyUI's Python. Details in the [Install Guide](docs/INSTALL.md).

## Requirements

- LeiaSR platform runtime installed (`C:\Program Files\LeiaSR\Platform\bin`), with the *Simulated Reality Service* running. You don't need the SDK. The node calls the runtime DLLs directly through ctypes. Set `LEIASR_BIN` if the runtime is installed somewhere else.
- `av`, `numpy`, `opencv-python` and `PyOpenGL` (see `requirements.txt`), which ship with ComfyUI portable.

## Input modes

- **Stereo:** `image` holds both views in the chosen `layout` (side-by-side, crossed, top-bottom or bottom-top). Or connect `right` to use `image` as the left view.
- **2D + depth:** connect a depth map (white = near) to `depth`, or feed a packed `image|depth` picture with layout `2D + depth side-by-side`. The viewer builds both eye views on the GPU. At depth edges it fills revealed areas by stretching the background.
  - `depth_strength`: total disparity between nearest and farthest depth, in % of image width.
  - `depth_focus`: the depth that sits on the screen plane. Nearer content pops out; farther content recedes.
  - `depth_invert`: enable for maps where white = far.
- **Video:** connect a `VIDEO` (e.g. from *Load Video*) to `video`. Its frames use `layout` like `image` does, so SBS/TB 3D movies and packed `image|depth` videos both work. The viewer streams the file itself at its own frame rate and loops it. The first audio track plays on the default Windows output, and the picture is kept in step with it. Trimmed or generated videos are first written to a temp file, which is deleted when the viewer moves on. Decoding is on the CPU: 4K-per-eye H.264 managed about 34 fps here.

Other inputs:

| Input | |
|---|---|
| `input format` | Format of `image`/`video`. `full` (default): each view at full size. `half`: each view squeezed to half width or height (half-SBS or half-TB); restores the aspect ratio. Saved in workflows as `half_resolution`. |
| `output format` | Format of `stereo_image`/`stereo_video`. `full` (default): full side-by-side. `half`: half side-by-side, each eye squeezed to half width. Saved in workflows as `half_output`. |
| `fit` | contain / cover / stretch |
| `convergence` | Horizontal disparity offset in display pixels. Positive values bring the scene forward. |
| `swap_eyes` | Swaps the left and right views. |
| `fps` | Playback rate for image batches. 0 means you step through frames manually. Videos ignore it. |
| `volume` | Video audio volume, 0–100 %. |
| `fullscreen` | Off (default) gives a normal, resizable window. The 3D effect stays active while you move or resize it. |
| `monitor` | Which display to use. -1 means the primary monitor. |

## Outputs

Connect *Save Image* or *Save Video* to keep the result. Each output is only computed when something is connected to it.

- `stereo_image`: side-by-side L|R frames at the source resolution, with half-format input restored to full width. With `output format` = `half`, each eye is then squeezed to half width (half-SBS). Swap eyes and convergence are applied, and for 2D + depth the views are synthesized exactly as the viewer does it. With a video input, this output holds every frame in memory.
- `stereo_video`: the same frames as a video. A video input is converted frame by frame into an H.264 file that keeps its frame rate and audio, so long videos don't fill memory. Image batches use `fps`.

Adjustments made with the viewer keys (fit, convergence, swap, depth strength, depth focus) are included. Queue the workflow again after adjusting and the node re-runs with them. While the ComfyUI page is open, the node's widgets follow the viewer keys within about a second, so the workflow shows, and saves, the values in use. A value you type on the node is never overwritten and wins on the next run.

## Example workflows

In `example_workflows/` (ComfyUI: *Workflow → Browse Templates → ComfyUI-LeiaSR-Viewer*). They point to sample inputs (`leiasr_sample_*`, `bedroom.mp4`) in ComfyUI's `input` folder, which aren't part of this repository; pick your own files in the Load nodes. Each workflow saves its result to `output/stereo`.

- `LeiaSR_stereo_image`: side-by-side stereo picture.
- `LeiaSR_2D_plus_depth`: photo + Depth Anything V2 depth map (`depth_anything_v2_vitl_fp16`).
- `LeiaSR_2D_plus_depth_DA3`: the same with Depth Anything V3 (`da3_giant`, V2-Style normalization = white near).
- `LeiaSR_stereo_video`: side-by-side video with audio.
- `LeiaSR_2D_video_plus_depth`: ordinary video → per-frame Depth Anything V2 depth → packed `image|depth` video with the original audio. Holds every frame in memory, so start with short clips; uses `bedroom.mp4` from `input`.

## Viewer keys

`Esc`/`Q` close · `F11` fullscreen ↔ window · `S` swap eyes · `←`/`→` convergence (hold `Shift` for ×5) · `0` reset convergence · `↑`/`↓` depth strength (±0.1, `Shift` ±1) · `PgUp`/`PgDn` depth focus · `F` cycle fit · `Space` pause · `,`/`.` step frame · `[`/`]` seek video ±10 s · `Home` restart video · `M` mute

The viewer runs as a separate process (`sr_viewer.py`), so a runtime or driver fault can't crash ComfyUI. Its log is written to `%TEMP%\comfyui_leiasr_viewer.log`. You can also run it on its own: `python sr_viewer.py --image sbs.png`, `python sr_viewer.py --image photo.png --depth depth.png`, or `python sr_viewer.py --video movie_sbs.mp4 --layout sbs` (`sbs`, `sbs_rl`, `tb`, `bt`, `depth`).

## License

[MIT](LICENSE). The LeiaSR runtime itself is Leia Inc.'s software and is not included here; it is installed separately under its own license.
