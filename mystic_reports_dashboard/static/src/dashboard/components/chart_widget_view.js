/** @odoo-module **/

import {Component} from "@odoo/owl";
import {useWidgetData} from "../hooks/use_widget_data";
import {ChartWidget} from "./chart_widget";
import {DataStateWrapper} from "./data_state_wrapper";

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
