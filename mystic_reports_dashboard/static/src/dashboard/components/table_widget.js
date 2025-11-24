/** @odoo-module **/

import {Component} from "@odoo/owl";

export class TableWidget extends Component {
    static template = "mystic_reports_dashboard.TableWidget";
    static props = {
        widget: Object,
        data: Object,
    };

    get tableData() {
        if (!this.props.data) {
            return null;
        }

        const config = this.props.data;
        if (config.error || (!config.type || !['pivot_table', 'simple_table'].includes(config.type))) {
            return null;
        }

        return config;
    }
}
