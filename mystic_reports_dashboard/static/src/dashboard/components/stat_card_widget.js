/** @odoo-module **/

import {Component} from "@odoo/owl";
import {useWidgetData} from "../hooks/use_widget_data";

export class StatCardWidget extends Component {
    static template = "mystic_reports_dashboard.StatCardWidget";
    static props = {
        widget: Object,
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }
}
