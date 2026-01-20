/** @odoo-module **/

import {Component} from "@odoo/owl";
import {TabulatorTable} from "@mystic_reports_dataviz/components/tabulator_table";

export class TableWidget extends Component {
    static template = "mystic_reports_dashboard.TableWidget";
    static components = {TabulatorTable};
    static props = {
        widget: Object,
        data: Object,
        dashboardConfig: {type: Object, optional: true},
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
