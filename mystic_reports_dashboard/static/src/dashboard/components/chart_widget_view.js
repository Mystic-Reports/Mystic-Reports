/** @odoo-module **/

import {Component} from "@odoo/owl";
import {useWidgetData} from "../hooks/use_widget_data";
import {ChartWidget} from "./chart_widget";

export class ChartWidgetView extends Component {
    static template = "mystic_reports_dashboard.ChartWidgetView";
    static components = {ChartWidget};
    static props = {
        widget: Object,
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }
}
