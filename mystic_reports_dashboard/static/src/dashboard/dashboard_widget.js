/** @odoo-module **/

import {Component, useState} from "@odoo/owl";
import {FullscreenWrapper} from "../fullscreen_wrapper/fullscreen_wrapper";
import {ChartWidgetView} from "./components/chart_widget_view";
import {StatCardWidgetView} from "./components/stat_card_widget_view";
import {TableWidgetView} from "./components/table_widget_view";

export class DashboardWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardWidget";
    static components = {FullscreenWrapper, ChartWidgetView, StatCardWidgetView, TableWidgetView};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.state = useState({
            hasMismatch: false,
        });
    }

    get widgetTitle() {
        return this.props.widget.name || 'Untitled Widget';
    }

    onMismatchChange(hasMismatch) {
        this.state.hasMismatch = hasMismatch;
    }
}
