import { app } from "../../scripts/app.js";

app.registerExtension({
    name: "CustomSwitch.MultiPromptExtender",
    async beforeRegisterNodeDef(nodeType, nodeData, app) {
        if (nodeData.name !== "MultiPromptExtender") return;

        const onNodeCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            onNodeCreated?.apply(this, arguments);
            this.properties = this.properties || {};
            this.activeSlots = this.properties.activeSlots || 1;
            this.rebuildWidgets();
        };

        nodeType.prototype.showNextSlot = function () {
            if (this.activeSlots < 8) {
                this.activeSlots++;
                this.rebuildWidgets();
            }
        };

        nodeType.prototype.removeSlotDownTo = function (targetSlot) {
            while (this.activeSlots > targetSlot) {
                this.activeSlots--;
            }
            this.rebuildWidgets();
        };

        nodeType.prototype.rebuildWidgets = function () {
            const toRemove = [];
            for (const w of this.widgets) {
                if (w.name.startsWith("tags_file_") ||
                    w.name.startsWith("mode_") ||
                    w.name.startsWith("enable_") ||
                    w.name.startsWith("remove_btn_") ||
                    w.name === "+ Add Slot") {
                    toRemove.push(w);
                }
            }
            for (const w of toRemove) {
                const idx = this.widgets.indexOf(w);
                if (idx !== -1) this.widgets.splice(idx, 1);
            }

            const allPaths = nodeData.input.optional["tags_file_1"]?.[0] || [];
            for (let i = 1; i <= this.activeSlots; i++) {
                this.addWidget("combo", `tags_file_${i}`, allPaths[0] || "", {
                    values: allPaths
                });
                this.addWidget("combo", `mode_${i}`, "random", {
                    values: ["random", "expand"]
                });
                this.addWidget("toggle", `enable_${i}`, true, () => { });

                if (i > 1) {
                    const btn = this.addWidget("button", `remove_btn_${i}`, null, () => {
                        this.removeSlotDownTo(i - 1);
                    });
                    btn.label = `× Slot ${i}`;
                    btn.color = "#a22";
                }
            }

            if (this.activeSlots < 8) {
                const addBtn = this.addWidget("button", "+ Add Slot", null, () => {
                    this.showNextSlot();
                });
                addBtn.label = "+ Add Slot";
            }

            this.properties = this.properties || {};
            this.properties.activeSlots = this.activeSlots;

            this.setSize(this.computeSize());
        };

        const onConfigure = nodeType.prototype.onConfigure;
        nodeType.prototype.onConfigure = function (info) {
            onConfigure?.apply(this, arguments);
            this.properties = this.properties || {};
            if (this.properties.activeSlots) {
                this.activeSlots = this.properties.activeSlots;
            } else {
                let maxActive = 1;
                for (let i = 1; i <= 8; i++) {
                    const w = this.widgets.find(w => w.name === `tags_file_${i}`);
                    if (w) maxActive = i;
                }
                this.activeSlots = maxActive;
            }
            this.rebuildWidgets();
        };
    }
});