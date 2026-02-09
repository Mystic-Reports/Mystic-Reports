/** @odoo-module */

import { Component, onWillStart, useState } from "@odoo/owl";

/**
 * Dropdown for selecting the active map configuration.
 *
 * Props:
 *   configService {ConfigService}
 *   configId      {Number|null}  — currently loaded config ID
 *   onConfigChange {Function}    — callback(newId)
 */
export class ConfigSelector extends Component {
    static template = "mystic_maps.ConfigSelector";
    static props = {
        configService: Object,
        configId: { type: Number, optional: true },
        onConfigChange: Function,
    };

    setup() {
        this.state = useState({ configs: [] });

        onWillStart(async () => {
            await this.loadConfigs();
        });
    }

    /**
     * Fetch all active configs for the dropdown.
     */
    async loadConfigs() {
        this.state.configs = await this.props.configService.listConfigs();
    }

    /**
     * Handle dropdown change.
     * @param {Event} ev - change event
     */
    onChange(ev) {
        const newId = parseInt(ev.target.value, 10);
        if (newId && newId !== this.props.configId) {
            this.props.onConfigChange(newId);
        }
    }
}
