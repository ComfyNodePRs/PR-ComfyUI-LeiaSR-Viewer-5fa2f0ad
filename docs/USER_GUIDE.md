# User Guide

The **LeiaSR 3D Display Viewer** node shows ComfyUI images and videos in glasses-free 3D on a LeiaSR lenticular monitor (e.g. Samsung Odyssey 3D G90XF). It can also save the stereo result to disk.

New here? Install first: see [INSTALL.md](INSTALL.md).

## Contents

1. [Quick start](#1-quick-start)
2. [How it works](#2-how-it-works)
3. [Input modes](#3-input-modes)
4. [Node settings](#4-node-settings)
5. [The viewer window and keys](#5-the-viewer-window-and-keys)
6. [Live sync between viewer and node](#6-live-sync-between-viewer-and-node)
7. [Saving the stereo result](#7-saving-the-stereo-result)
8. [Example workflows](#8-example-workflows)
9. [Tips for good 3D](#9-tips-for-good-3d)
10. [Running the viewer on its own](#10-running-the-viewer-on-its-own)
11. [FAQ](#11-faq)

---

## 1. Quick start

1. Add **LeiaSR 3D Display Viewer** (double-click the canvas and search "LeiaSR", category `image/stereo`).
2. Connect a **Load Image** with a side-by-side stereo picture (left eye | right eye) to `image`.
3. Queue the workflow. A window opens on the 3D monitor and shows the picture in 3D.
4. Sit at your normal viewing distance, centered. Adjust depth with `←`/`→` (convergence).
5. Press `Esc` to close the viewer, or just queue another image: it replaces the one shown.

## 2. How it works

- The node prepares the image or video and sends it to a **separate viewer process** (`sr_viewer.py`). If the display driver or LeiaSR runtime has a problem, only the viewer stops; ComfyUI keeps running.
- The viewer draws the left and right views into an OpenGL window. The **LeiaSR runtime** tracks your eyes with the monitor's camera and interlaces ("weaves") the two views for the lenticular lens every frame.
- One viewer is shared by all LeiaSR nodes. Running any of them updates what it shows.
- The node itself returns right away. The viewer keeps running until you close it.

## 3. Input modes

The node picks the mode from what is connected.

### Stereo image

- Connect a stereo picture to `image` and set `layout`:
  - `side-by-side (L|R)`: left view on the left. Most common.
  - `side-by-side crossed (R|L)`: for cross-eyed pictures.
  - `top-bottom (L over R)` / `bottom-top (R over L)`.
- **Half-SBS / half-TB** (each view squeezed to half width or height, common in 3D movies): set `input format` to `half`. Full-size pairs use `full` (the default).
- **Separate views:** connect the left view to `image` and the right view to `right`. `layout` is ignored.
- **Image batches** play as a slideshow / animation at `fps`. Set `fps` to 0 to step through frames by hand with `,` and `.`.

### 2D image + depth map

Turns any ordinary picture into 3D.

- Connect the picture to `image` and a depth map to `depth`, e.g. from Depth Anything V2/V3, MiDaS or Marigold.
- The depth map must be **white = near, black = far**. If yours is the other way round, enable `depth_invert`.
- Alternatively, feed one packed picture with the image on the left and its depth on the right, and set `layout` to `2D + depth side-by-side (image|depth)`.
- The viewer builds both eye views on the GPU by shifting pixels according to depth. Areas revealed behind foreground edges are filled by stretching the background.

Depth settings:

- `depth_strength`: total depth, as % of image width, between the nearest and farthest point. 2–5 is a good range. Higher is more dramatic but shows more stretching at edges.
- `depth_focus` (0–1): which depth sits on the screen surface. Content nearer than that pops out of the screen; farther content goes behind it. 0.5 = middle. Lower values bring more of the scene out of the screen.

### Video

- Connect a `VIDEO` (e.g. from **Load Video**) to `video`. `layout` and `input format` apply to its frames, so it works for SBS/TB 3D movies and for packed `image|depth` videos.
- The viewer streams the file itself, at the file's own frame rate, and loops it. Long or 4K videos don't have to fit in memory.
- The first audio track plays on the default Windows sound device, and the picture follows the audio clock. Set the level with `volume`.
- Videos that were trimmed or generated inside ComfyUI are first written to a temp file, which is removed when the viewer moves on.
- Decoding happens on the CPU. Very high resolutions may drop below the file's frame rate on slower CPUs.

## 4. Node settings

| Setting | What it does |
|---|---|
| `layout` | How the two views (or image + depth) are arranged in the input. |
| `input format` | Format of `image`/`video`. `full`: each view at full size. `half`: each view squeezed to half width/height (half-SBS/half-TB); restores the aspect ratio. |
| `output format` | Format of the saved outputs. `full`: full side-by-side. `half`: half side-by-side, each eye squeezed to half width. |
| `fit` | `contain` shows the whole picture (bars if needed), `cover` fills the window (crops), `stretch` fills and distorts. |
| `convergence` | Horizontal shift between the views, in display pixels. Positive brings the scene toward you; negative pushes it back. |
| `swap_eyes` | Swaps left and right. Use it if the depth looks inside-out. |
| `depth_strength` | 2D + depth only: amount of depth (% of width). |
| `depth_focus` | 2D + depth only: depth placed on the screen plane (0–1). |
| `depth_invert` | 2D + depth only: for depth maps where white = far. |
| `fps` | Playback rate for image batches. 0 = manual stepping. Videos use their own rate. |
| `volume` | Video audio level, 0–100 %. |
| `fullscreen` | Off (default): normal resizable window. On: borderless fullscreen on the chosen monitor. |
| `monitor` | Which display to open on. -1 = primary monitor. Set this if the 3D monitor isn't your primary display. |

## 5. The viewer window and keys

By default the viewer opens as a normal window. You can move and resize it, or drag it between monitors; the 3D effect stays active as long as it is on the 3D monitor. `F11` switches between window and fullscreen.

| Key | Action |
|---|---|
| `Esc` / `Q` | Close the viewer |
| `F11` | Fullscreen ↔ window |
| `S` | Swap eyes |
| `←` / `→` | Convergence −/+ (hold `Shift` for ×5) |
| `0` | Reset convergence |
| `↑` / `↓` | Depth strength ±0.1 (`Shift`: ±1) |
| `PgUp` / `PgDn` | Depth focus |
| `F` | Cycle fit: contain → cover → stretch |
| `Space` | Pause / play |
| `,` / `.` | Previous / next frame |
| `[` / `]` | Seek video −/+ 10 s |
| `Home` | Restart video |
| `M` | Mute / unmute |

## 6. Live sync between viewer and node

Settings you change with keys in the viewer flow back into ComfyUI:

- **Widgets follow the viewer.** While the ComfyUI page is open, the node's `fit`, `convergence`, `swap_eyes`, `depth_strength` and `depth_focus` widgets update within about a second of a key press. The workflow you save then holds the values you actually chose.
- **Your typed values win.** The page only copies values that changed in the viewer, so a value you type on the node is never overwritten. When you run again, the value on the node is used, and the other key-adjusted settings are kept.
- **Re-running uses the key changes.** Queue the workflow after adjusting in the viewer, and the node re-runs with those values, so the saved output matches what you saw.

Limitation: a viewer node inside a subgraph doesn't get its widgets updated (re-running still uses the key changes).

## 7. Saving the stereo result

The node has two outputs. Each is only computed when something is connected to it.

| Output | Contents | Connect to |
|---|---|---|
| `stereo_image` | Side-by-side L\|R frames (`IMAGE`). Half-SBS input is restored to full width; `output format` = `half` squeezes each eye to half width. | **Save Image** |
| `stereo_video` | The same as a video (`VIDEO`), H.264. A video input keeps its frame rate and audio and is converted frame by frame, so long videos don't fill memory. Image batches use `fps`. | **Save Video** |

What is applied: swap eyes and convergence, plus the synthesized eye views for 2D + depth (identical to what the viewer shows), including all adjustments made with the viewer keys.

Notes:

- With a video input, `stereo_image` holds every frame in memory. Prefer `stereo_video` for videos.
- To only view, leave both outputs unconnected.
- The example workflows save to `ComfyUI/output/stereo/`.

## 8. Example workflows

Open them via **Workflow → Browse Templates → ComfyUI-LeiaSR-Viewer**, or load the JSON files from `example_workflows/`. Replace the sample file names in the Load nodes with your own files.

| Workflow | What it shows |
|---|---|
| `LeiaSR_stereo_image` | A side-by-side stereo picture, saved as a PNG. |
| `LeiaSR_2D_plus_depth` | Photo → Depth Anything V2 → 3D, saved as a stereo PNG. |
| `LeiaSR_2D_plus_depth_DA3` | The same with Depth Anything V3 (giant), V2-Style normalization (white = near). |
| `LeiaSR_stereo_video` | A side-by-side 3D video with sound, saved as a stereo MP4. |
| `LeiaSR_2D_video_plus_depth` | Ordinary video → per-frame depth → packed `image\|depth` video with the original audio → 3D. Holds all frames in memory; start with short clips. |

## 9. Tips for good 3D

- **Sit centered** at the monitor's recommended distance, and keep the eye-tracking camera unobstructed.
- **Start with low depth.** For 2D + depth, try `depth_strength` 3 and `depth_focus` 0.5, then adjust live with `↑`/`↓` and `PgUp`/`PgDn`.
- **Pop-out vs. window effect.** Objects in front of the screen plane are striking but tiring if overdone, and look wrong when they touch the picture edge. Placing most of the scene behind the screen (higher `depth_focus`, or negative convergence for stereo) is more comfortable.
- **Inside-out depth** (far things look near): press `S`, or check that the depth map is white = near.
- **Edge stretching** in 2D + depth is normal at strong depth jumps. Lower `depth_strength`, or use a smoother depth model.
- **Higher-resolution depth maps** give cleaner edges. Depth Anything V3 giant gives the most detail.

## 10. Running the viewer on its own

The viewer also works without ComfyUI, using ComfyUI's Python:

```powershell
python sr_viewer.py --image sbs.png
python sr_viewer.py --left left.png --right right.png
python sr_viewer.py --image photo.png --depth depth.png
python sr_viewer.py --video movie_sbs.mp4 --layout sbs
```

`--layout` accepts `sbs`, `sbs_rl`, `tb`, `bt` and `depth`. Add `--windowed` for a window and `--monitor N` to pick the display.

## 11. FAQ

**Do I need the LeiaSR SDK or Unity/Unreal plug-ins?**
No. The node calls the installed LeiaSR runtime directly. Only the runtime (installed with the monitor's software) is needed.

**Does it work on a normal monitor?**
No. The node always opens the viewer, and the viewer needs the LeiaSR runtime and SR Service; without them the node stops with an error ("LeiaSR viewer failed to start").
**Can several nodes show at once?**
There is one viewer. The node that ran last decides what it shows.

**Where is the log?**
`%TEMP%\comfyui_leiasr_viewer.log`.

**Is anything sent over the network?**
No. The node and viewer talk over `127.0.0.1` (port 47823) on your own PC only.
