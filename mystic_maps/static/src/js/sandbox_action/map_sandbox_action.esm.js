/** @odoo-module */

import { Component, onWillStart, reactive, useState } from "@odoo/owl";
import { loadJS } from "@web/core/assets";
import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

import { ConfigPanel } from "../components/config_panel/config_panel.esm";
import { PreviewMap } from "../components/preview_map/preview_map.esm";
import { sandboxConfigStore } from "../stores/sandbox_config_store.esm";

/**
 * Main client action component for the Map Sandbox.
 * Provides a split-pane interface with configuration on the left
 * and live map preview on the right.
 */
export class MapSandboxAction extends Component {
    static template = "mystic_maps.MapSandboxAction";
    static components = { ConfigPanel, PreviewMap };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.action = useService("action");

        this.state = useState({
            loading: true,
            error: null,
            configId: null,
        });

        // Make store reactive for this component
        this.configStore = reactive(sandboxConfigStore, () => {
            // Force re-render when store changes
            this.render();
        });

        onWillStart(async () => {
            // Load OpenLayers from base_geoengine
            await loadJS("/base_geoengine/static/lib/ol-10.5.0/ol.js");

            // Get config_id from action params or use default
            const configId = this.props.action?.params?.config_id;
            this.state.configId = configId;

            await this.loadConfig(configId);
        });
    }

    /**
     * Load configuration from server.
     * @param {Number|null} configId - Configuration ID or null for default
     */
    async loadConfig(configId) {
        try {
            let config = null;
            if (configId) {
                // Load specific configuration
                const [data] = await this.orm.read(
                    "mystic.map.config",
                    [configId],
                    ["name", "config_json", "default_center_lon", "default_center_lat", "default_zoom"]
                );
                config = JSON.parse(data.config_json);
            } else {
                // Load default configuration
                const configs = await this.orm.searchRead(
                    "mystic.map.config",
                    [["active", "=", true]],
                    ["name", "config_json"],
                    { limit: 1, order: "sequence" }
                );
                if (configs.length > 0) {
                    config = JSON.parse(configs[0].config_json);
                    this.state.configId = configs[0].id;
                } else {
                    // No config found, create minimal default
                    config = {
                        name: "Default",
                        layers: [
                            {
                                id: 0,
                                name: "OpenStreetMap",
                                layerType: "osm",
                                sourceType: "OSM",
                                isBaseLayer: true,
                                isVisible: true,
                                opacity: 1.0,
                            }
                        ],
                        defaultCenter: [35, 49],
                        defaultZoom: 6,
                    };
                }
            }

            sandboxConfigStore.setConfig(config);
            this.state.loading = false;
        } catch (error) {
            console.error("Failed to load map config:", error);
            this.state.error = error.message;
            this.state.loading = false;
        }
    }

    /**
     * Save current configuration to server.
     */
    async saveConfig() {
        if (!this.state.configId) {
            this.notification.add("No configuration to save", { type: "warning" });
            return;
        }

        try {
            const result = await rpc("/mystic_maps/save_config", {
                config_id: this.state.configId,
                layers: sandboxConfigStore.layers,
                default_center: sandboxConfigStore.config.defaultCenter,
                default_zoom: sandboxConfigStore.config.defaultZoom,
            });

            if (result.error) {
                this.notification.add(result.error, { type: "danger" });
            } else {
                this.notification.add("Configuration saved!", { type: "success" });
            }
        } catch (error) {
            this.notification.add(`Save failed: ${error.message}`, { type: "danger" });
        }
    }

    /**
     * Open configuration form in a new tab.
     */
    openConfigForm() {
        if (this.state.configId) {
            this.action.doAction({
                type: "ir.actions.act_window",
                res_model: "mystic.map.config",
                res_id: this.state.configId,
                views: [[false, "form"]],
                target: "current",
            });
        }
    }
}

// Register the client action
registry.category("actions").add("mystic_maps.sandbox_action", MapSandboxAction);
