import asyncio
import os
import subprocess
import sys
import tempfile
import time
from fractions import Fraction
from multiprocessing.connection import Client

import av
import torch
import torch.nn.functional as F
from aiohttp import web
from typing_extensions import override

import comfy.model_management
import comfy.utils
import folder_paths
from comfy_api.latest import ComfyExtension, IO, UI, InputImpl, Types
from server import PromptServer

VIEWER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sr_viewer.py")
LOG = os.path.join(tempfile.gettempdir(), "comfyui_leiasr_viewer.log")
PORT = 47823
AUTHKEY = b"comfyui-leiasr-viewer"

LAYOUTS = ["side-by-side (L|R)", "side-by-side crossed (R|L)", "top-bottom (L over R)", "bottom-top (R over L)",
           "2D + depth side-by-side (image|depth)"]
WEB_DIRECTORY = "./web"
VIDEO_LAYOUTS = dict(zip(LAYOUTS, ["sbs", "sbs_rl", "tb", "bt", "depth"]))


def _send(msg):
    with Client(("127.0.0.1", PORT), authkey=AUTHKEY) as c:
        c.send(msg)
        return c.recv()


def _ping():
    try:
        return _send({"cmd": "ping"})
    except (ConnectionRefusedError, OSError, EOFError):
        return None


def _ensure_viewer(monitor, fullscreen):
    state = _ping()
    if state and state["monitor"] == monitor:
        return  # fullscreen is switched live by the "show" message
    if state:
        _send({"cmd": "close"})
        for _ in range(50):
            if _ping() is None:
                break
            time.sleep(0.1)

    args = [sys.executable, VIEWER, "--port", str(PORT), "--monitor", str(monitor)]
    if not fullscreen:
        args.append("--windowed")
    with open(LOG, "w") as log:
        proc = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(150):
        if proc.poll() is not None:
            with open(LOG, errors="replace") as f:
                tail = [l for l in f.read().splitlines() if "logging.cpp:159" not in l][-15:]
            raise RuntimeError("LeiaSR viewer failed to start:\n" + "\n".join(tail))
        if _ping():
            return
        time.sleep(0.1)
    raise RuntimeError("LeiaSR viewer did not respond, see " + LOG)


def _video_path(video):
    """A file the viewer can stream; trimmed, cropped or in-memory videos are written to a temp file."""
    src = video.get_stream_source()
    if isinstance(src, str) and video.get_active_trim_window() == (0.0, 0.0) and video.get_active_crop_rect() is None:
        return src, False
    fd, path = tempfile.mkstemp(prefix="comfyui_leiasr_", suffix=".mp4")
    os.close(fd)
    video.save_to(path)
    return path, True


def _to_u8(t):
    return (t[..., :3].clamp(0, 1) * 255).round().to(torch.uint8).cpu().numpy()


def _to_u16_depth(t, invert):
    d = t[..., :3].mean(-1).clamp(0, 1)
    if invert:
        d = 1.0 - d
    return (d * 65535).round().to(torch.int32).cpu().numpy().astype("uint16")


def _split(frames, layout, half_resolution):
    """Packed frames -> (a, b, pixel aspect) for the layout; a is the left view or the 2D image."""
    if layout.startswith(("side", "2D")):
        w = frames.shape[2] // 2
        a, b = frames[:, :, :w], frames[:, :, w:2 * w]
        par = (2.0, 1.0) if half_resolution else (1.0, 1.0)
    else:
        h = frames.shape[1] // 2
        a, b = frames[:, :h], frames[:, h:2 * h]
        par = (1.0, 2.0) if half_resolution else (1.0, 1.0)
    if layout in (LAYOUTS[1], LAYOUTS[3]):
        a, b = b, a
    return a, b, par


def _resize(x, size):
    if tuple(x.shape[:2]) == size:
        return x
    return F.interpolate(x.movedim(-1, 0)[None], size, mode="bilinear", align_corners=False)[0].movedim(0, -1)


def _shift(x, dx):
    """Shift an (H, W, C) image right by dx pixels, black fill."""
    if dx == 0:
        return x
    out = torch.zeros_like(x)
    if dx > 0:
        out[:, dx:] = x[:, :-dx]
    else:
        out[:, :dx] = x[:, -dx:]
    return out


def _synth_eye(img, dep, sgn, k, focus, n=64):
    """One eye view of img (H, W, 3) from dep (H, W), white = near. Same search as the viewer's FRAG shader."""
    h, w = dep.shape
    dev = dep.device
    px = (torch.arange(w, device=dev, dtype=torch.float32) + 0.5) / w
    py = (torch.arange(h, device=dev, dtype=torch.float32) + 0.5) / h
    reach = k * max(focus, 1.0 - focus) + 1e-6
    stp = 2.0 * reach / n
    cx = px[:, None] - reach + stp * torch.arange(n + 1, device=dev, dtype=torch.float32)
    idx = (cx * w).floor().long().clamp(0, w - 1)  # nearest depth texel, clamp to edge
    edge = 3.0 / w
    bx = torch.empty(h, w, device=dev)
    rows = max(1, (1 << 24) // (w * (n + 1)))
    for r0 in range(0, h, rows):
        d = dep[r0:r0 + rows][:, idx]
        e = cx + sgn * k * (d - focus) - px[:, None]
        pd, cd, pe, ce = d[..., :-1], d[..., 1:], e[..., :-1], e[..., 1:]
        rank = torch.where(pe * ce <= 0, torch.minimum(pd, cd), -1.0)
        best, i = rank.max(-1)  # first maximum, as the shader's strict ">"
        i = i[..., None]
        pd, cd, pe, ce = (t.gather(-1, i)[..., 0] for t in (pd, cd, pe, ce))
        c1 = px - reach + stp * (i[..., 0] + 1).float()
        at_edge = torch.where(pd < cd, c1 - stp - edge, c1 + edge)
        lerp = c1 - stp + stp * pe / (pe - ce + (pe == ce).float())
        bx[r0:r0 + rows] = torch.where(best >= 0, torch.where((pd - cd).abs() * k > 2.0 * stp, at_edge, lerp), px)
    grid = torch.stack([bx * 2 - 1, (py * 2 - 1)[:, None].expand(h, w)], -1)
    out = F.grid_sample(img.movedim(-1, 0)[None], grid[None], mode="bilinear", align_corners=False)[0].movedim(0, -1)
    return out * ((bx >= 0) & (bx <= 1)).float()[..., None]


class _StereoRenderer:
    """Builds full side-by-side L|R frames as the viewer shows them, for the stereo outputs."""

    def __init__(self, h, w, depth_mode, par, convergence, swap, depth_strength, depth_focus, depth_invert, fit, eye_size, half_output, even=False):
        self.dev = comfy.model_management.get_torch_device()
        self.h, self.w = h, w
        oh, ow = round(h * par[1]), round(w * par[0])
        cw, ch = eye_size
        s = cw / ow if fit == "stretch" else (min if fit == "contain" else max)(cw / ow, ch / oh)
        self.c = round(convergence / 2.0 / s)  # display pixels -> output pixels
        if half_output:  # half-SBS: each eye squeezed to half width
            ow, self.c = ow // 2, round(self.c / 2)
        self.size = (oh // 2 * 2, ow // 2 * 2) if even else (oh, ow)  # yuv420 needs even sizes
        self.k = 0.5 * depth_strength / 100.0
        self.sgn = -1.0 if swap else 1.0
        self.depth_mode, self.focus, self.invert = depth_mode, depth_focus, depth_invert

    def frame(self, l, r):
        l = l.to(self.dev, torch.float32)[..., :3]
        r = r.to(self.dev, torch.float32)[..., :3]
        if self.depth_mode:
            d = r.mean(-1).clamp(0, 1)
            if self.invert:
                d = 1.0 - d
            d = F.interpolate(d[None, None], (self.h, self.w), mode="nearest-exact")[0, 0]
            l, r = _synth_eye(l, d, self.sgn, self.k, self.focus), _synth_eye(l, d, -self.sgn, self.k, self.focus)
        elif self.sgn < 0:
            l, r = r, l
        return torch.cat([_shift(_resize(l, self.size), self.c), _shift(_resize(r, self.size), -self.c)], 1).clamp(0, 1)


def _stereo_images(a, b, renderer):
    n = max(a.shape[0], b.shape[0])
    out = torch.empty((n, renderer.size[0], renderer.size[1] * 2, 3), device=comfy.model_management.intermediate_device())
    pbar = comfy.utils.ProgressBar(n)
    for i in range(n):
        out[i] = renderer.frame(a[min(i, a.shape[0] - 1)], b[min(i, b.shape[0] - 1)]).to(out.device)
        pbar.update(1)
    return out


def _stereo_video(path, layout, half_resolution, depth_mode, render_args):
    """Stream a video through the renderer into an H.264 file, one frame at a time, keeping its audio."""
    fd, out_path = tempfile.mkstemp(prefix="LeiaSR_stereo_", suffix=".mp4", dir=folder_paths.get_temp_directory())
    os.close(fd)
    with av.open(path) as src, av.open(out_path, "w") as dst:
        vin = src.streams.video[0]
        vin.thread_type = "AUTO"
        ain = src.streams.audio[0] if src.streams.audio else None
        # Every stream must exist before the first mux writes the header, so size the output from the stream itself.
        a, _, par = _split(torch.empty(1, vin.codec_context.height, vin.codec_context.width, 1), layout, half_resolution)
        renderer = _StereoRenderer(a.shape[1], a.shape[2], depth_mode, par, *render_args, even=True)
        vout = dst.add_stream("libx264", rate=vin.average_rate or 30)
        vout.width, vout.height = renderer.size[1] * 2, renderer.size[0]
        vout.pix_fmt, vout.options = "yuv420p", {"crf": "18"}
        vout.time_base = vin.time_base
        aout = resampler = None
        if ain is not None:
            aout = dst.add_stream("aac", rate=ain.rate or 48000)
            aout.layout = ain.layout.name if ain.layout else "stereo"
            resampler = av.AudioResampler(format="fltp", layout=aout.layout, rate=aout.rate)
        pbar = comfy.utils.ProgressBar(vin.frames or 1)
        for packet in src.demux(vin, ain) if ain is not None else src.demux(vin):
            for frame in packet.decode():
                if packet.stream is ain:
                    for f in resampler.resample(frame):
                        dst.mux(aout.encode(f))
                    continue
                rgb = torch.from_numpy(frame.to_ndarray(format="rgb24"))[None].float() / 255.0
                a, b, _ = _split(rgb, layout, half_resolution)
                sbs = (renderer.frame(a[0], b[0]) * 255).round().to(torch.uint8).cpu().numpy()
                vf = av.VideoFrame.from_ndarray(sbs, format="rgb24")
                vf.pts, vf.time_base = frame.pts, frame.time_base
                dst.mux(vout.encode(vf))
                pbar.update(1)
        dst.mux(vout.encode())
        if aout is not None:
            dst.mux(aout.encode())
    return out_path


LIVE_OPTS = ("fit", "convergence", "swap", "depth_strength", "depth_focus")


def _key_changes(state):
    """Settings changed with the viewer keys since the node last sent its values."""
    if not state:
        return {}
    sent, live = state["node_opts"], state["opts"]
    return {k: live[k] for k in LIVE_OPTS if k in sent and live[k] != sent[k]}


def _used_outputs(prompt, unique_id):
    if prompt is None:
        return {0, 1}
    return {v[1] for node in prompt.values() for v in node.get("inputs", {}).values()
            if isinstance(v, list) and len(v) == 2 and str(v[0]) == str(unique_id)}


class LeiaSRStereoViewer(IO.ComfyNode):
    @classmethod
    def define_schema(cls):
        return IO.Schema(
            node_id="LeiaSRStereoViewer",
            display_name="LeiaSR 3D Display Viewer",
            category="image/stereo",
            description="Shows a stereo pair, or a 2D image + depth map, on a LeiaSR lenticular display (e.g. Samsung Odyssey 3D) "
                        "with eye-tracked weaving. Viewer keys: Esc close, F11 fullscreen/window, S swap eyes, Left/Right convergence, "
                        "Up/Down depth strength, PgUp/PgDn depth focus, F fit, Space pause, [ ] seek video, M mute.",
            inputs=[
                IO.Image.Input("image", optional=True, tooltip="Stereo image in the chosen layout; the left view when 'right' is connected; the 2D image when 'depth' is connected."),
                IO.Combo.Input("layout", options=LAYOUTS, tooltip="Frame layout of 'image' or 'video'. Ignored when 'right' or 'depth' is connected."),
                IO.Boolean.Input("half_resolution", display_name="input format", default=False, label_on="half", label_off="full",
                                 tooltip="Format of 'image' or 'video'. full = each view at full size (full SBS/TB). half = each view squeezed to half width/height (half SBS/TB, common for 3D movies); restores the aspect ratio."),
                IO.Boolean.Input("half_output", display_name="output format", default=False, label_on="half", label_off="full",
                                 tooltip="Format of stereo_image and stereo_video. full = full side-by-side, each eye at full width. half = half side-by-side, each eye squeezed to half width (same frame size as one eye)."),
                IO.Combo.Input("fit", options=["contain", "cover", "stretch"]),
                IO.Int.Input("convergence", default=0, min=-1000, max=1000, tooltip="Horizontal disparity offset in display pixels; positive brings the scene forward."),
                IO.Boolean.Input("swap_eyes", default=False),
                IO.Float.Input("depth_strength", default=3.0, min=0.0, max=20.0, step=0.1, tooltip="2D + depth: total disparity between nearest and farthest depth, in % of image width."),
                IO.Float.Input("depth_focus", default=0.5, min=0.0, max=1.0, step=0.01, tooltip="2D + depth: depth value that sits on the screen plane; nearer pops out, farther recedes."),
                IO.Boolean.Input("depth_invert", default=False, tooltip="2D + depth: enable when the map is white = far."),
                IO.Float.Input("fps", default=12.0, min=0.0, max=120.0, step=0.5, tooltip="Playback rate for image batches; 0 = step manually with , and . keys. Videos play at their own rate."),
                IO.Int.Input("volume", default=100, min=0, max=100, tooltip="Video audio volume in %. M mutes in the viewer."),
                IO.Boolean.Input("fullscreen", default=False, tooltip="Off = resizable window (the lenticular effect stays active). F11 toggles in the viewer."),
                IO.Int.Input("monitor", default=-1, min=-1, max=15, tooltip="-1 = primary monitor."),
                IO.Image.Input("right", optional=True, tooltip="Right view. When connected, 'image' is the left view."),
                IO.Image.Input("depth", optional=True, tooltip="Depth map (white = near) for 'image'. When connected, the viewer synthesizes both eye views."),
                IO.Video.Input("video", optional=True, tooltip="Video in the chosen layout, streamed and looped by the viewer with its audio. Used instead of 'image'."),
            ],
            outputs=[
                IO.Image.Output("stereo_image", tooltip="Side-by-side L|R frames in the chosen output format with swap, convergence and (for 2D + depth) the synthesized views applied, including changes made with the viewer keys."),
                IO.Video.Output("stereo_video", tooltip="The same frames as a video: a video input keeps its frame rate and audio; image batches use 'fps'."),
            ],
            hidden=[IO.Hidden.prompt, IO.Hidden.unique_id],
            is_output_node=True,
        )

    @classmethod
    def _viewer_opts(cls, node_opts, monitor, fullscreen):
        """Start the viewer if needed; the node's values with the viewer key changes kept on top, plus the eye size."""
        _ensure_viewer(monitor, fullscreen)
        state = _ping()
        keys = {k: v for k, v in _key_changes(state).items() if state["node_opts"][k] == node_opts[k]}  # a changed node value wins
        return {**node_opts, **keys, "node_opts": node_opts, "node_id": cls.hidden.unique_id, "fullscreen": fullscreen}, state["eye"]

    @classmethod
    def fingerprint_inputs(cls, **kwargs):
        return sorted(_key_changes(_ping()).items())  # a viewer key change re-runs the node so its outputs follow

    @classmethod
    def execute(cls, layout, half_resolution, half_output, fit, convergence, swap_eyes, depth_strength, depth_focus, depth_invert,
                fps, volume, fullscreen, monitor, image=None, right=None, depth=None, video=None) -> IO.NodeOutput:
        node_opts = {"fit": fit, "convergence": convergence, "swap": swap_eyes, "depth_strength": depth_strength,
                     "depth_focus": depth_focus}
        used = _used_outputs(cls.hidden.prompt, cls.hidden.unique_id)
        if video is not None:
            depth_mode = layout == LAYOUTS[4]
            par = ((2.0, 1.0) if layout.startswith(("side", "2D")) else (1.0, 2.0)) if half_resolution else (1.0, 1.0)
            path, temp = _video_path(video)
            opts, eye = cls._viewer_opts(node_opts, monitor, fullscreen)
            _send({"cmd": "show", "mode": "depth" if depth_mode else "stereo", "video": path, "temp": temp,
                   "layout": VIDEO_LAYOUTS[layout], "depth_invert": depth_invert, "par": par, "volume": volume / 100.0, **opts})
            if not used:
                return IO.NodeOutput(None, None)
            if 0 in used:
                a, b, par = _split(video.get_components().images, layout, half_resolution)
            ui = None
        else:
            if image is None:
                raise ValueError("Connect 'image' or 'video'.")
            if depth is not None or right is not None:
                a, b, par = image, depth if depth is not None else right, (1.0, 1.0)
            else:
                a, b, par = _split(image, layout, half_resolution)
            depth_mode = depth is not None or (right is None and layout == LAYOUTS[4])

            n = max(a.shape[0], b.shape[0])
            pick = lambda t, i: t[min(i, t.shape[0] - 1)]
            if depth_mode:
                frames = [(_to_u8(pick(a, i)), _to_u16_depth(pick(b, i), depth_invert)) for i in range(n)]
            else:
                frames = [(_to_u8(pick(a, i)), _to_u8(pick(b, i))) for i in range(n)]

            opts, eye = cls._viewer_opts(node_opts, monitor, fullscreen)
            _send({"cmd": "show", "mode": "depth" if depth_mode else "stereo", "frames": frames, "fps": fps, "par": par, **opts})
            frame_rate = Fraction(fps).limit_denominator(1001) if fps > 0 else Fraction(1)
            ui = UI.PreviewImage(image[:1], cls=cls)
            if not used:
                return IO.NodeOutput(None, None, ui=ui)

        render_args = (opts["convergence"], opts["swap"], opts["depth_strength"], opts["depth_focus"], depth_invert, opts["fit"], eye, half_output)
        sbs = stereo_video = None
        if 0 in used:
            sbs = _stereo_images(a, b, _StereoRenderer(a.shape[1], a.shape[2], depth_mode, par, *render_args))
        if 1 in used:
            if video is not None:
                src, temp = _video_path(video)
                try:
                    stereo_video = InputImpl.VideoFromFile(_stereo_video(src, layout, half_resolution, depth_mode, render_args))
                finally:
                    if temp:
                        os.remove(src)
            else:
                frames = sbs if sbs is not None else _stereo_images(a, b, _StereoRenderer(a.shape[1], a.shape[2], depth_mode, par, *render_args))
                stereo_video = InputImpl.VideoFromComponents(Types.VideoComponents(images=frames, frame_rate=frame_rate))
        return IO.NodeOutput(sbs, stereo_video, ui=ui)


@PromptServer.instance.routes.get("/leiasr/state")
async def _viewer_state(request):
    """Live viewer settings for web/leiasr_viewer.js, which copies key changes onto the node's widgets."""
    state = await asyncio.to_thread(_ping)
    if not state:
        return web.json_response({})
    return web.json_response({"node_id": state["node_id"], "opts": {k: state["opts"][k] for k in LIVE_OPTS}})


class LeiaSRExtension(ComfyExtension):
    @override
    async def get_node_list(self) -> list[type[IO.ComfyNode]]:
        return [LeiaSRStereoViewer]


async def comfy_entrypoint() -> LeiaSRExtension:
    return LeiaSRExtension()
