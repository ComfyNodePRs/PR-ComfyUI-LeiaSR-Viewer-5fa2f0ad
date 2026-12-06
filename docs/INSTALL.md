# Install Guide

This guide covers installing the **LeiaSR 3D Display Viewer** node for ComfyUI on Windows.

## 1. What you need

| | |
|---|---|
| **OS** | Windows 10 or 11, 64-bit. The LeiaSR runtime is Windows-only. |
| **Display** | A LeiaSR (Simulated Reality) lenticular monitor, e.g. Samsung Odyssey 3D (G90XF), connected and set up with its eye-tracking camera. |
| **LeiaSR runtime** | The LeiaSR / Simulated Reality platform runtime, which the monitor's setup installs. The *SR Service* must be running. You do **not** need the LeiaSR SDK, Unity or Unreal plug-ins, or a C++ compiler. |
| **GPU** | Any GPU with OpenGL 3.3 or newer. The viewer runs on the GPU that drives the 3D monitor. |
| **ComfyUI** | A recent ComfyUI (with the `comfy_api.latest` node API and the `VIDEO` type). ComfyUI portable is easiest. |

## 2. Check the LeiaSR runtime

1. Open **Services** (`services.msc`) and make sure the **Simulated Reality Service** (or *LeiaSR Service*) is running.
2. Check that the runtime DLLs exist:

   ```powershell
   Test-Path "C:\Program Files\LeiaSR\Platform\bin\SimulatedRealityCore.dll"
   ```

   Older installs use `C:\Program Files\Simulated Reality\Platform\bin`. The node checks both.
3. If the runtime is somewhere else, set the `LEIASR_BIN` environment variable to the folder that holds `SimulatedRealityCore.dll` and `SimulatedRealityOpenGL.dll`, then restart ComfyUI:

   ```powershell
   [Environment]::SetEnvironmentVariable("LEIASR_BIN", "D:\LeiaSR\Platform\bin", "User")
   ```

A quick test: any LeiaSR demo app from the monitor's software should show 3D. If it doesn't, fix the runtime or monitor setup first.

## 3. Install the node

### Option A: git clone (recommended)

Open a terminal in ComfyUI's `custom_nodes` folder:

```powershell
cd <ComfyUI folder>\custom_nodes
git clone https://github.com/slowque-stack/ComfyUI-LeiaSR-Viewer.git
```

### Option B: ZIP download

Download the repository as a ZIP from GitHub, extract it into `ComfyUI\custom_nodes`, and rename the folder to `ComfyUI-LeiaSR-Viewer` (remove any `-main` suffix).

The result should be:

```
ComfyUI\custom_nodes\ComfyUI-LeiaSR-Viewer\
    __init__.py
    sr_viewer.py
    requirements.txt
    web\leiasr_viewer.js
    example_workflows\*.json
```

## 4. Python packages

The node needs `av`, `numpy`, `opencv-python(-headless)` and `PyOpenGL`. **ComfyUI portable already includes all of them**, so you can usually skip this step.

For a manual / venv install, or if ComfyUI reports a missing module, install them into the Python that runs ComfyUI.

ComfyUI portable (run from the portable folder, the one containing `python_embeded`):

```powershell
.\python_embeded\python.exe -m pip install -r .\ComfyUI\custom_nodes\ComfyUI-LeiaSR-Viewer\requirements.txt
```

venv / manual install (with the venv activated):

```powershell
pip install -r custom_nodes\ComfyUI-LeiaSR-Viewer\requirements.txt
```

## 5. Restart and check

1. Restart ComfyUI fully (not just the browser tab) and reload the page.
2. The console should load `ComfyUI-LeiaSR-Viewer` without errors.
3. Double-click the canvas and search for **LeiaSR 3D Display Viewer** (category `image/stereo`).
4. Open an example: **Workflow → Browse Templates → ComfyUI-LeiaSR-Viewer**.

## 6. Optional: models and sample files for the examples

| Example | Also needs |
|---|---|
| `LeiaSR_2D_plus_depth`, `LeiaSR_2D_video_plus_depth` | [ComfyUI-DepthAnythingV2](https://github.com/kijai/ComfyUI-DepthAnythingV2). The model downloads on first run. |
| `LeiaSR_2D_plus_depth_DA3` | A Depth Anything V3 node pack providing `DownloadAndLoadDepthAnythingV3Model` / `DepthAnything_V3`, with the `da3_giant` model. |
| All | Your own input files. The examples point to `leiasr_sample_sbs.png`, `leiasr_sample_photo.png`, `leiasr_sample_sbs.mp4` and `bedroom.mp4` in ComfyUI's `input` folder; pick your own files in the Load nodes instead. |

Install missing node packs with ComfyUI-Manager (*Install Missing Custom Nodes*).

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| Node missing after restart | Look for an import error in the ComfyUI console. Usually a missing package: see step 4. |
| *LeiaSR runtime not found* | Install the runtime, or set `LEIASR_BIN` (step 2). |
| Viewer opens but shows a flat 2D picture | The SR Service isn't running, the eye-tracking camera is blocked or covered, or the window is on the wrong monitor (set `monitor`). |
| Viewer doesn't open at all | Read the viewer log at `%TEMP%\comfyui_leiasr_viewer.log`. |
| OpenGL / EGL errors in the log | Another node pack may set `PYOPENGL_PLATFORM`; the viewer clears it, but update to the latest version of this node if you still see it. |
| No sound | Check `volume`, the `M` (mute) key, and the default Windows playback device. |
| Widgets don't follow the viewer keys | Restart ComfyUI and hard-reload the page (`Ctrl+F5`) so `web/leiasr_viewer.js` loads. Nodes inside subgraphs don't sync their widgets. |
| Port 47823 in use | The viewer listens on `127.0.0.1:47823`. Close whatever else uses it, or the old viewer process. |

## Updating and uninstalling

- **Update:** `git pull` in the node folder, then restart ComfyUI.
- **Uninstall:** delete `ComfyUI\custom_nodes\ComfyUI-LeiaSR-Viewer` and restart ComfyUI.
