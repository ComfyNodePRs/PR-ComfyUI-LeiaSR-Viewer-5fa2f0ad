import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

// Copies settings changed with the LeiaSR viewer keys onto the widgets of the node whose content it shows.
const WIDGETS = { fit: "fit", convergence: "convergence", swap: "swap_eyes", depth_strength: "depth_strength", depth_focus: "depth_focus" };
let last = null;

async function poll() {
    if (!app.graph?._nodes?.some((n) => n.comfyClass === "LeiaSRStereoViewer")) {
        last = null;
        return;
    }
    const state = await (await api.fetchApi("/leiasr/state")).json();
    const prev = last;
    last = state.opts ? state : null;
    // Only values that changed in the viewer since the last poll, so edits made on the node are never overwritten.
    if (!last || !prev || prev.node_id !== state.node_id) return;
    const node = app.graph.getNodeById(state.node_id);
    if (!node) return;
    let changed = false;
    for (const [key, name] of Object.entries(WIDGETS)) {
        if (state.opts[key] === prev.opts[key]) continue;
        const widget = node.widgets?.find((w) => w.name === name);
        if (widget && widget.value !== state.opts[key]) {
            widget.value = state.opts[key];
            widget.callback?.(widget.value);
            changed = true;
        }
    }
    if (changed) app.graph.setDirtyCanvas(true, true);
}

app.registerExtension({
    name: "LeiaSR.ViewerSync",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== "LeiaSRStereoViewer") return;
        // Workflows saved before 'output format' existed have 12 widget values; slot in its default (full) after 'input format'.
        const configure = nodeType.prototype.configure;
        nodeType.prototype.configure = function (info) {
            if (info.widgets_values?.length === 12) info.widgets_values.splice(2, 0, false);
            return configure.apply(this, arguments);
        };
    },
    setup() {
        setInterval(() => poll().catch(() => (last = null)), 1000);
    },
});
