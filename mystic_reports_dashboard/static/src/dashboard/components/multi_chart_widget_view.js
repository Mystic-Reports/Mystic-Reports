/** @odoo-module **/

import {Component} from "@odoo/owl";

import {ChartWidget} from "./chart_widget";
import {DataStateWrapper} from "./data_state_wrapper";
import {useMultiWidgetData} from "../hooks/use_multi_widget_data";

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
