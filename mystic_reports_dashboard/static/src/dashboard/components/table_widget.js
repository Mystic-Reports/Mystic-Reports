/** @odoo-module **/

import {Component} from "@odoo/owl";
import {PivotTable} from "@mystic_reports_dataviz/components/pivot_table";
import {SimpleTable} from "@mystic_reports_dataviz/components/simple_table";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";

export class TableWidget extends Component {
    static template = "mystic_reports_dashboard.TableWidget";
    static components = {PivotTable, SimpleTable};
    static props = {
        widget: Object,
        data: Object,
        dashboardConfig: {type: Object, optional: true},
    };

    setup() {
        // A pivot's figure opens its records; a preview's widget, not saved
        // yet, is told so instead
        const {_model, id} = this.props.widget;
        this.drilldownService = useDrilldown(_model, id, this.props.dashboardConfig);
    }

    onCellClick(target) {
        return this.drilldownService.drilldown(target);
    }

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
