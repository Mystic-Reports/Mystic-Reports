/** @odoo-module **/

import {Component} from "@odoo/owl";
import {useWidgetData} from "../hooks/use_widget_data";
import {StatCardWidget} from "./stat_card_widget";

export class StatCardWidgetView extends Component {
    static template = "mystic_reports_dashboard.StatCardWidgetView";
    static components = {StatCardWidget};
    static props = {
        widget: Object,
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }
}
