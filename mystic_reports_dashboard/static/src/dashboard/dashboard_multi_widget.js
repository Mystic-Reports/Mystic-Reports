/** @odoo-module **/

import {Component} from "@odoo/owl";
import {DashboardWidgetFrame} from "./dashboard_widget_frame";
import {MultiChartWidgetView} from "./components/multi_chart_widget_view";
import {_t} from "@web/core/l10n/translation";

export class DashboardMultiWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardMultiWidget";
    static components = {DashboardWidgetFrame, MultiChartWidgetView};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    // Its sources follow the dashboard period, and so do its placeholders
    get placeholders() {
        return this.props.dashboardConfig.placeholders?.dashboard;
    }

    get untitled() {
        return _t("Untitled Multi-Widget");
    }
}
