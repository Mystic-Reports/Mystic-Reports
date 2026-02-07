/** @odoo-module */

import { Component, onWillStart, reactive, useState } from "@odoo/owl";

import { ConfigPanel } from "../components/config_panel/config_panel.esm";
import { ConfigSelector } from "../components/config_selector/config_selector.esm";
import { ConfigService } from "../services/config_service.esm";
import { PreviewMap } from "../components/preview_map/preview_map.esm";
import { loadJS } from "@web/core/assets";
import { registry } from "@web/core/registry";
import { sandboxConfigStore } from "../stores/sandbox_config_store.esm";
import { useService } from "@web/core/utils/hooks";

/**
 * Main client action component for the Map Sandbox.
 * Provides a split-pane interface with configuration on the left
 * and live map preview on the right.
 */
export class MapSandboxAction extends Component {
    static template = "mystic_maps.MapSandboxAction";
    static components = { ConfigPanel, ConfigSelector, PreviewMap };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");

        this.configService = new ConfigService(this.orm);

        this.state = useState({
            loading: true,
            error: null,
            configId: null,
        });

        // Make store reactive for this component
        this.configStore = reactive(sandboxConfigStore, () => {
            this.render();
        });

        onWillStart(async () => {
            // Load OpenLayers from base_geoengine
            await loadJS("/base_geoengine/static/lib/ol-10.5.0/ol.js");

            // Get config_id from action params or use default
            const configId = this.props.action?.params?.config_id;
            await this.loadConfig(configId);
        });
    }

    /**
     * Load configuration from server via ConfigService.
     * @param {Number|null} configId - Configuration ID or null for default
     */
    async loadConfig(configId) {
        try {
            const result = await this.configService.loadConfig(configId);
            this.state.configId = result.configId;
            this.state.loading = false;
        } catch (error) {
            console.error("Failed to load map config:", error);
            this.state.error = error.message;
            this.state.loading = false;
        }
    }

    /**
     * Handle config change from ConfigSelector dropdown.
     * @param {Number} newId - new config ID
     */
    async onConfigChange(newId) {
        this.state.loading = true;
        this.state.error = null;
        await this.loadConfig(newId);
    }
}

// Register the client action
registry
    .category("actions")
    .add("mystic_maps.sandbox_action", MapSandboxAction);
