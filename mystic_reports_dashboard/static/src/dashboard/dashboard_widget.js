/** @odoo-module **/

import { Component } from "@odoo/owl";
import { FullscreenWrapper } from "../fullscreen_wrapper/fullscreen_wrapper";
import { ChartWidget } from "./components/chart_widget";
import { StatCardWidget } from "./components/stat_card_widget";
import { TableWidget } from "./components/table_widget";

export class DashboardWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardWidget";
    static components = { FullscreenWrapper, ChartWidget, StatCardWidget, TableWidget };
    static props = {
        widget: Object,
    };

    get widgetTitle() {
        return this.props.widget.name || 'Untitled Widget';
    }
}
