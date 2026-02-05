/** @odoo-module **/

import {Component} from "@odoo/owl";

import {useMultiWidgetData} from "../hooks/use_multi_widget_data";
import {ChartWidget} from "./chart_widget";
import {DataStateWrapper} from "./data_state_wrapper";

export class MultiChartWidgetView extends Component {
    static template = "mystic_reports_dashboard.MultiChartWidgetView";
    static components = {ChartWidget, DataStateWrapper};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.state = useMultiWidgetData(this.props.widget.id);
    }
}
