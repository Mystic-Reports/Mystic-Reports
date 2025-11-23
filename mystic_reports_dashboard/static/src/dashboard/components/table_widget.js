/** @odoo-module **/

import {Component} from "@odoo/owl";
import {useWidgetData} from "../hooks/use_widget_data";

export class TableWidget extends Component {
    static template = "mystic_reports_dashboard.TableWidget";
    static props = {
        widget: Object,
    };

    get tableData() {
        if (!this.state.data) {
            return null;
        }

        const config = this.state.data;
        if (config.error || (!config.type || !['pivot_table', 'simple_table'].includes(config.type))) {
            return null;
        }

        return config;
    }

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }
}
