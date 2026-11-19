/** @odoo-module **/

import {Component} from "@odoo/owl";

export class DashboardPageBreakWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardPageBreakWidget";
    static props = {
        widget: Object,
        dashboardConfig: {type: Object, optional: true},
    };
}
