/** @odoo-module **/

import {ChartWidget} from "./chart_widget";
import {Component} from "@odoo/owl";
import {DataStateWrapper} from "./data_state_wrapper";
import {useWidgetData} from "../hooks/use_widget_data";

export class ChartWidgetView extends Component {
    static template = "mystic_reports_dashboard.ChartWidgetView";
    static components = {ChartWidget, DataStateWrapper};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }
}
