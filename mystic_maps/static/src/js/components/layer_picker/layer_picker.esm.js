/** @odoo-module */

import { Component, reactive, useState } from "@odoo/owl";

import { LayerManagerDialog } from "../layer_manager_dialog/layer_manager_dialog.esm";
import { sandboxConfigStore } from "../../stores/sandbox_config_store.esm";

/**
 * Layer tab component.
 * Compact read-only list with radio buttons for base layers,
 * checkboxes for overlay visibility, and a "Manage Layers" button
 * that opens the LayerManagerDialog.
 *
 * Props:
 *   configService {ConfigService}
 *   configId      {Number}
 */
export class LayerPicker extends Component {
    static template = "mystic_maps.LayerPicker";
    static components = { LayerManagerDialog };
    static props = {
        configService: Object,
        configId: Number,
    };

    setup() {
        this.configStore = reactive(sandboxConfigStore, () => this.render());
        this.state = useState({ showManager: false });
    }

    /**
     * Get base layers from the store.
     * @returns {Array}
     */
    get baseLayers() {
        return this.configStore.getBaseLayers();
    }

    /**
     * Get overlay (non-base) layers from the store.
     * @returns {Array}
     */
    get overlayLayers() {
        return this.configStore.layers.filter((l) => !l.isBaseLayer);
    }

    /**
     * Get the currently active layer index.
     * @returns {Number}
     */
    get activeLayerIndex() {
        return this.configStore.activeLayerIndex;
    }

    /**
     * Select a layer as the active base layer.
     * Persists visibility for ALL base layers so the server
     * state matches the local toggle (only one base visible).
     * @param {Number} index - Layer index in the store
     */
    async selectLayer(index) {
        sandboxConfigStore.setActiveLayer(index);
        const selected = this.configStore.layers[index];
        if (!selected) {
            return;
        }
        // Hide all other base layers on server first
        const otherBaseIds = this.configStore.layers
            .filter((l) => l.isBaseLayer && l.id !== selected.id)
            .map((l) => l.id);
        if (otherBaseIds.length) {
            await this.props.configService.orm.write(
                "mystic.map.config.layer",
                otherBaseIds,
                { is_visible: false }
            );
        }
        // Set selected visible + reload once
        await this.props.configService.writeLayer(
            selected.id,
            { is_visible: true },
            this.props.configId
        );
    }

    /**
     * Toggle overlay layer visibility.
     * @param {Object} layer - overlay layer object
     */
    async toggleOverlay(layer) {
        await this.props.configService.writeLayer(
            layer.id,
            { is_visible: !layer.isVisible },
            this.props.configId
        );
    }

    /**
     * Open the layer manager dialog.
     */
    openManager() {
        this.state.showManager = true;
    }

    /**
     * Close the layer manager dialog.
     */
    closeManager() {
        this.state.showManager = false;
    }

    /**
     * Get layer icon based on type.
     * @param {String} layerType - Layer type
     * @returns {String} Font Awesome icon class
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
