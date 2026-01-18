/** @odoo-module **/

import {Component} from "@odoo/owl";
import {useWidgetData} from "../../hooks/use_widget_data";
import {MapWidget} from "./map_widget";
import {DataStateWrapper} from "../data_state_wrapper";

export class MapWidgetView extends Component {
    static template = "mystic_reports_dashboard.MapWidgetView";
    static components = {MapWidget, DataStateWrapper};
    static props = {
        widget: Object,
        dashboardConfig: Object,
        onMismatchChange: {type: Function, optional: true},
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }
}
