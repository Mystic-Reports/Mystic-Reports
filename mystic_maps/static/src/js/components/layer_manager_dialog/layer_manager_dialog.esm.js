/** @odoo-module */

import { Component, onWillStart, reactive, useState } from "@odoo/owl";

import { FormViewDialog } from "@web/views/view_dialogs/form_view_dialog";
import { sandboxConfigStore } from "../../stores/sandbox_config_store.esm";
import { useService } from "@web/core/utils/hooks";

// Layer type presets for quick-add
const LAYER_PRESETS = [
    { type: "osm", label: "OpenStreetMap", icon: "fa-map" },
    { type: "satellite_esri", label: "Satellite", icon: "fa-satellite" },
    { type: "dark_cartodb", label: "Dark", icon: "fa-moon" },
    {
        type: "labels_cartodb_light",
        label: "Labels (Light)",
        icon: "fa-tag",
    },
    {
        type: "labels_cartodb_dark",
        label: "Labels (Dark)",
        icon: "fa-tag",
    },
    { type: "terrain_stamen", label: "Terrain", icon: "fa-mountain" },
    { type: "custom_wms", label: "Custom WMS", icon: "fa-server" },
    { type: "custom_wmts", label: "Custom WMTS", icon: "fa-th" },
];

/**
 * Dialog for managing layers: add, edit (via FormViewDialog), delete, reorder.
 *
 * Props:
 *   configService {ConfigService}
 *   configId      {Number}
 *   close         {Function}
 */
export class LayerManagerDialog extends Component {
    static template = "mystic_maps.LayerManagerDialog";
    static props = {
        configService: Object,
        configId: Number,
        close: Function,
    };

    setup() {
        this.dialogService = useService("dialog");
        this.configStore = reactive(sandboxConfigStore, () => this.render());

        this.state = useState({
            showPresets: false,
            busy: false,
        });

        this.layerPresets = LAYER_PRESETS;

        onWillStart(async () => {
            // Ensure fresh data
            await this.props.configService.reloadConfig(this.props.configId);
        });
    }

    /**
     * All layers from the store.
     * @returns {Array}
     */
    get layers() {
        return this.configStore.layers || [];
    }

    /**
     * Toggle the add-presets dropdown.
     */
    togglePresets() {
        this.state.showPresets = !this.state.showPresets;
    }

    /**
     * Add a new layer from a preset type.
     * @param {String} layerType - preset layer type key
     */
    async addLayer(layerType) {
        this.state.busy = true;
        this.state.showPresets = false;
        try {
            const isBase = !["labels_cartodb_light", "labels_cartodb_dark"].includes(
                layerType
            );
            await this.props.configService.createLayer(this.props.configId, {
                layer_type: layerType,
                is_base_layer: isBase,
                is_visible: false,
            });
        } finally {
            this.state.busy = false;
        }
    }

    /**
     * Open Odoo FormViewDialog to edit a layer's full fields.
     * @param {Number} layerId - layer record ID
     */
    editLayer(layerId) {
        this.dialogService.add(FormViewDialog, {
            resModel: "mystic.map.config.layer",
            resId: layerId,
            title: "Edit Layer",
            viewId: false,
            onRecordSaved: async () => {
                await this.props.configService.reloadConfig(
                    this.props.configId
                );
            },
        });
    }

    /**
     * Delete a layer.
     * @param {Number} layerId - layer record ID
     */
    async deleteLayer(layerId) {
        this.state.busy = true;
        try {
            await this.props.configService.unlinkLayer(
                layerId,
                this.props.configId
            );
        } finally {
            this.state.busy = false;
        }
    }

    /**
     * Move a layer up in sequence.
     * @param {Number} index - current index
     */
    async moveUp(index) {
        if (index <= 0) {
            return;
        }
        const layer = this.layers[index];
        const prevLayer = this.layers[index - 1];
        await this._swapSequence(layer, prevLayer);
    }

    /**
     * Move a layer down in sequence.
     * @param {Number} index - current index
     */
    async moveDown(index) {
        if (index >= this.layers.length - 1) {
            return;
        }
        const layer = this.layers[index];
        const nextLayer = this.layers[index + 1];
        await this._swapSequence(layer, nextLayer);
    }

    /**
     * Swap sequence values of two layers.
     * @param {Object} a - first layer
     * @param {Object} b - second layer
     */
    async _swapSequence(a, b) {
        this.state.busy = true;
        try {
            const seqA = a.sequence ?? 10;
            const seqB = b.sequence ?? 10;
            // Write both, then reload once
            await this.props.configService.orm.write(
                "mystic.map.config.layer",
                [a.id],
                { sequence: seqB }
            );
            await this.props.configService.orm.write(
                "mystic.map.config.layer",
                [b.id],
                { sequence: seqA }
            );
            await this.props.configService.reloadConfig(this.props.configId);
        } finally {
            this.state.busy = false;
        }
    }

    /**
     * Get icon for a layer type.
     * @param {String} layerType - layer type key
     * @returns {String} Font Awesome class
     */
    getLayerIcon(layerType) {
        const icons = {
            osm: "fa-map",
            osm_humanitarian: "fa-heart",
            satellite_esri: "fa-satellite",
            terrain_stamen: "fa-mountain",
            dark_cartodb: "fa-moon",
            labels_cartodb_light: "fa-tag",
            labels_cartodb_dark: "fa-tag",
            custom_wms: "fa-server",
            custom_wmts: "fa-th",
        };
        return icons[layerType] || "fa-layer-group";
    }
}
