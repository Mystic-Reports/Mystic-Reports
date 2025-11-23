/** @odoo-module **/

import {Component} from "@odoo/owl";
import {useWidgetData} from "../hooks/use_widget_data";
import {TableWidget} from "./table_widget";

export class TableWidgetView extends Component {
    static template = "mystic_reports_dashboard.TableWidgetView";
    static components = {TableWidget};
    static props = {
        widget: Object,
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }
}
