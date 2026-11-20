/** @odoo-module **/

import {Component} from "@odoo/owl";
import {DataStateWrapper} from "./data_state_wrapper";
import {StatCardWidget} from "./stat_card_widget";
import {useWidgetData} from "../hooks/use_widget_data";

export class StatCardWidgetView extends Component {
    static template = "mystic_reports_dashboard.StatCardWidgetView";
    static components = {StatCardWidget, DataStateWrapper};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }
}
