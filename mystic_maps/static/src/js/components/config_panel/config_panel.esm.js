/** @odoo-module */

import { Component, reactive } from "@odoo/owl";

import { IconPicker } from "../icon_picker/icon_picker.esm";
import { LayerPicker } from "../layer_picker/layer_picker.esm";
import { PolygonPicker } from "../polygon_picker/polygon_picker.esm";
import { sandboxConfigStore } from "../../stores/sandbox_config_store.esm";

/**
 * Configuration panel component.
 * Contains tabs for different configuration sections.
 *
 * Props:
 *   configService {ConfigService}
 *   configId      {Number}
 */
export class ConfigPanel extends Component {
    static template = "mystic_maps.ConfigPanel";
    static components = { LayerPicker, IconPicker, PolygonPicker };
    static props = {
        configService: Object,
        configId: Number,
    };

    setup() {
        this.configStore = reactive(sandboxConfigStore, () => this.render());
    }

    /**
     * Get current coordinate format.
     * @returns {String}
     */
    get coordFormat() {
        return this.configStore.coordFormat;
    }

    /**
     * Set coordinate display format.
     * @param {String} format - "latlon" or "mgrs"
     */
    setCoordFormat(format) {
        sandboxConfigStore.setCoordFormat(format);
    }
}
