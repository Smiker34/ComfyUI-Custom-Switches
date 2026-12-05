import { app } from "../../scripts/app.js";

const NODE_NAME = "LatentesSwitch";
const MAX_SLOTS = 32;

function pad2(i) { return String(i).padStart(2, "0"); }
function inputName(i) { return `latent_${pad2(i)}`; }

function getInputIndexFromName(name) {
    const match = /^latent_(\d+)$/.exec(name);
    if (!match) return null;
    return Number(match[1]);
}

function findInput(node, name) { return node.inputs?.find((i) => i.name === name); }
function isConnected(input) { return input && input.link !== null && input.link !== undefined; }
function getWidget(node, name) { return node.widgets?.find((w) => w.name === name); }

function getNames(node) {
    const widget = getWidget(node, "latent_names");
    const raw = widget?.value ?? "";
    const names = String(raw)
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean);
    return names.length ? names : ["Latent 1"];
}

function getMaxConnected(node) {
    let max = 0;
    for (let i = 1; i <= MAX_SLOTS; i++) {
        if (isConnected(findInput(node, inputName(i)))) max = i;
    }
    return max;
}

function getConnectedIndices(node) {
    const result = [];
    for (let i = 1; i <= MAX_SLOTS; i++) {
        if (isConnected(findInput(node, inputName(i)))) result.push(i);
    }
    return result;
}

function hookWidgets(node) {
    if (node.__latentesHooked) return;
    const namesWidget = getWidget(node, "latent_names");
    if (!namesWidget) return;
    node.__latentesHooked = true;
    const oldCallback = namesWidget.callback;
    namesWidget.callback = function () {
        const result = oldCallback?.apply(this, arguments);
        refreshNode(node);
        return result;
    };
}

function refreshNode(node) {
    if (node.__refreshing) return;
    node.__refreshing = true;
    try {
        hookWidgets(node);

        const maxConnected = getMaxConnected(node);
        const visibleSlots = Math.min(MAX_SLOTS, Math.max(2, maxConnected + 1));

        for (let i = node.inputs.length - 1; i >= 0; i--) {
            const input = node.inputs[i];
            const idx = getInputIndexFromName(input.name);
            if (idx !== null && idx > visibleSlots && !isConnected(input)) {
                node.removeInput(i);
            }
        }

        for (let i = 1; i <= visibleSlots; i++) {
            if (!findInput(node, inputName(i))) {
                node.addInput(inputName(i), "LATENT");
            }
        }

        const names = getNames(node);
        for (let i = 1; i <= visibleSlots; i++) {
            const label = names[i - 1] || `Latent ${i}`;
            const input = findInput(node, inputName(i));
            if (input) input.label = label;
        }

        if (node.widgets) {
            for (let i = node.widgets.length - 1; i >= 0; i--) {
                const w = node.widgets[i];
                if (w.name === "latent_name") {
                    node.widgets.splice(i, 1);
                }
            }
        }

        const connectedIndices = getConnectedIndices(node);
        let values = connectedIndices.map(i => names[i - 1]).filter(Boolean);
        if (!values.length) values = [names[0] || "Latent 1"];

        const newWidget = node.addWidget(
            "combo",
            "latent_name",
            values[0],
            () => { },
            { values: values }
        );

        const namesIdx = node.widgets.findIndex(w => w.name === "latent_names");
        if (namesIdx !== -1) {
            node.widgets.splice(namesIdx + 1, 0, newWidget);
        } else {
            node.widgets.unshift(newWidget);
        }

        const totalWidgets = node.widgets?.length || 0;
        const totalInputs = node.inputs?.length || 0;
        const height = Math.max(150, 50 + totalWidgets * 30 + totalInputs * 20);
        node.setSize([300, height]);
        node.setDirtyCanvas(true, true);
    } finally {
        node.__refreshing = false;
    }
}

app.registerExtension({
    name: "custom.LatentesSwitch",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== NODE_NAME) return;

        const onCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const r = onCreated?.apply(this, arguments);
            setTimeout(() => refreshNode(this), 0);
            return r;
        };

        const onConfigure = nodeType.prototype.onConfigure;
        nodeType.prototype.onConfigure = function () {
            const r = onConfigure?.apply(this, arguments);
            setTimeout(() => refreshNode(this), 0);
            return r;
        };

        const onConn = nodeType.prototype.onConnectionsChange;
        nodeType.prototype.onConnectionsChange = function () {
            const r = onConn?.apply(this, arguments);
            refreshNode(this);
            return r;
        };
    },
});