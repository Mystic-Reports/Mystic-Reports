/** @odoo-module */

import { Component, reactive } from "@odoo/owl";
import { sandboxConfigStore } from "../../stores/sandbox_config_store.esm";

/**
 * Layer picker component.
 * Allows selecting the active base layer.
 */
export class LayerPicker extends Component {
    static template = "mystic_maps.LayerPicker";

    setup() {
        this.configStore = reactive(sandboxConfigStore, () => this.render());
    }

    /**
     * Get base layers from the store.
     */
    get baseLayers() {
        return this.configStore.getBaseLayers();
    }

    /**
     * Get the currently active layer index.
     */
    get activeLayerIndex() {
        return this.configStore.activeLayerIndex;
    }

    /**
     * Select a layer as the active base layer.
     * @param {Number} index - Layer index in the store
     */
    selectLayer(index) {
        sandboxConfigStore.setActiveLayer(index);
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
            custom_wms: "fa-server",
            custom_wmts: "fa-th",
        };
        return icons[layerType] || "fa-layer-group";
    }
}
