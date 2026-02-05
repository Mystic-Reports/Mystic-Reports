/** @odoo-module **/

import {Component} from "@odoo/owl";
import {DashboardMapWidget} from "./dashboard_map_widget";
import {DashboardMultiWidget} from "./dashboard_multi_widget";
import {DashboardPageBreakWidget} from "./dashboard_page_break_widget";
import {DashboardTextWidget} from "./dashboard_text_widget";
import {DashboardWidget} from "./dashboard_widget";

/**
 * Dashboard component for rendering widget grid.
 *
 * Handles widget layout and type dispatch.
 * Parent component is responsible for data loading and actions.
 */
export class Dashboard extends Component {
    static template = "mystic_reports_dashboard.Dashboard";
    static components = {DashboardWidget, DashboardMultiWidget, DashboardTextWidget, DashboardPageBreakWidget, DashboardMapWidget};
    static props = {
        dashboard: Object,
        widgets: Array,
        dashboardConfig: Object,
    };

    /**
     * Get Bootstrap grid class for widget size.
     * Maps size values (1-4) to column widths (25%-100%).
     * @param {Number} size - Widget size (1-4)
     * @returns {String} Bootstrap column class
     */
    getWidgetSizeClass(size) {
        const sizeMap = {
            '1': 'col-3',
            '2': 'col-6',
            '3': 'col-9',
            '4': 'col-12',
        };
        return sizeMap[size] || 'col-6';
    }
}
