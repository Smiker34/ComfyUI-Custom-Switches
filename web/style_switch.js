import { app } from "../../scripts/app.js";

const NODE_NAME = "StyleSwitch";
const MAX_STYLE_PAIRS = 64;

function pad2(i) {
    return String(i).padStart(2, "0");
}

function modelInputName(i) {
    return `model_${pad2(i)}`;
}

function clipInputName(i) {
    return `clip_${pad2(i)}`;
}

function getInputIndexFromName(name) {
    const match = /^(model|clip)_(\d+)$/.exec(name);
    if (!match) return null;
    return Number(match[2]);
}

function findInput(node, name) {
    return node.inputs?.find((input) => input.name === name);
}

function isConnected(input) {
    return input && input.link !== null && input.link !== undefined;
}

function getWidget(node, name) {
    return node.widgets?.find((widget) => widget.name === name);
}

function getStyleNames(node) {
    const widget = getWidget(node, "style_names");
    const raw = widget?.value ?? "";

    const names = String(raw)
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean);

    return names.length ? names : ["Style 1"];
}

function getMaxConnectedPair(node) {
    let max = 0;

    for (let i = 1; i <= MAX_STYLE_PAIRS; i++) {
        const model = findInput(node, modelInputName(i));

        if (isConnected(model)) {
            max = i;
        }
    }

    return max;
}

function getConnectedPairIndices(node) {
    const result = [];

    for (let i = 1; i <= MAX_STYLE_PAIRS; i++) {
        const model = findInput(node, modelInputName(i));

        if (isConnected(model)) {
            result.push(i);
        }
    }

    return result;
}

function hookWidgets(node) {
    if (node.__StyleSwitchHooked) return;

    const styleWidget = getWidget(node, "style");
    const namesWidget = getWidget(node, "style_names");

    if (!styleWidget || !namesWidget) return;

    node.__StyleSwitchHooked = true;

    const oldCallback = namesWidget.callback;

    namesWidget.callback = function () {
        const result = oldCallback?.apply(this, arguments);
        refreshNode(node);
        return result;
    };
}

function refreshNode(node) {
    if (node.__StyleSwitchRefreshing) return;

    node.__StyleSwitchRefreshing = true;

    try {
        hookWidgets(node);

        const maxConnected = getMaxConnectedPair(node);

        const visiblePairs = Math.min(
            MAX_STYLE_PAIRS,
            Math.max(2, maxConnected + 1)
        );

        for (let i = node.inputs.length - 1; i >= 0; i--) {
            const input = node.inputs[i];
            const pairIndex = getInputIndexFromName(input.name);

            if (
                pairIndex !== null &&
                pairIndex > visiblePairs &&
                !isConnected(input)
            ) {
                node.removeInput(i);
            }
        }

        for (let i = 1; i <= visiblePairs; i++) {
            const mName = modelInputName(i);
            const cName = clipInputName(i);

            if (!findInput(node, mName)) {
                node.addInput(mName, "MODEL");
            }

            if (!findInput(node, cName)) {
                node.addInput(cName, "CLIP");
            }
        }

        const names = getStyleNames(node);

        for (let i = 1; i <= visiblePairs; i++) {
            const label = names[i - 1] || `Style ${i}`;

            const model = findInput(node, modelInputName(i));
            const clip = findInput(node, clipInputName(i));

            if (model) {
                model.label = `${label} MODEL`;
            }

            if (clip) {
                clip.label = `${label} CLIP`;
            }
        }

        if (node.widgets) {
            for (let i = node.widgets.length - 1; i >= 0; i--) {
                const widget = node.widgets[i];
                if (widget.name.startsWith("style") && widget.name !== "style_names") {
                    node.widgets.splice(i, 1);
                }
            }
        }

        const connectedIndices = getConnectedPairIndices(node);
        let values = connectedIndices.map(i => names[i - 1]).filter(Boolean);
        if (!values.length) {
            values = [names[0] || "Style 1"];
        }

        const newWidget = node.addWidget(
            "combo",
            "style",
            values[0],
            () => { },
            { values: values }
        );

        const namesWidgetIndex = node.widgets.findIndex(w => w.name === "style_names");
        if (namesWidgetIndex !== -1) {
            node.widgets.splice(namesWidgetIndex + 1, 0, newWidget);
        } else {
            node.widgets.unshift(newWidget);
        }

        const totalWidgets = node.widgets?.length || 0;
        const totalInputs = node.inputs?.length || 0;
        const height = Math.max(150, 50 + totalWidgets * 30 + totalInputs * 20);
        node.setSize([300, height]);

        node.setDirtyCanvas(true, true);
    } finally {
        node.__StyleSwitchRefreshing = false;
    }
}

app.registerExtension({
    name: "custom.StyleSwitch",

    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.name !== NODE_NAME) return;

        const onNodeCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const result = onNodeCreated?.apply(this, arguments);

            setTimeout(() => refreshNode(this), 0);

            return result;
        };

        const onConfigure = nodeType.prototype.onConfigure;
        nodeType.prototype.onConfigure = function () {
            const result = onConfigure?.apply(this, arguments);

            setTimeout(() => refreshNode(this), 0);

            return result;
        };

        const onConnectionsChange = nodeType.prototype.onConnectionsChange;
        nodeType.prototype.onConnectionsChange = function () {
            const result = onConnectionsChange?.apply(this, arguments);

            refreshNode(this);

            return result;
        };
    },
});