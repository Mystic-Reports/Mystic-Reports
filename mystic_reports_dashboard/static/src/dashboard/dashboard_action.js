/** @odoo-module **/
//
// =============================================================================
// MYSTIC DASHBOARD ACTION
// =============================================================================
//
// Architecture Overview:
// ----------------------
// This component supports three phases of dashboard printing:
//
// PHASE 1 (CURRENT): Quick Print
//   - Direct browser print dialog (window.print())
//   - Uses @print CSS for layout
//   - No preview mode needed
//
// PHASE 2 (FUTURE): Report Entity
//   - Separate action for report generation
//   - Server-side PDF rendering
//   - Custom report templates
//
// PHASE 3 (FUTURE): Canvas Builder
//   - Drag-and-drop report designer
//   - Layout customization
//   - Multiple export formats
//
// =============================================================================

import {registry} from "@web/core/registry";
import {Layout} from "@web/search/layout";
import {Component, onWillStart, useEffect, useRef, useState} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";
import {rpc} from "@web/core/network/rpc";
import {DashboardWidget} from "./dashboard_widget";
import {DashboardTextWidget} from "./dashboard_text_widget";
import {DashboardPageBreakWidget} from "./dashboard_page_break_widget";
import {FullscreenWrapper} from "../fullscreen_wrapper/fullscreen_wrapper";

export class MysticDashboardAction extends Component {
    static template = "mystic_reports_dashboard.DashboardAction";
    static components = {Layout, DashboardWidget, DashboardTextWidget, DashboardPageBreakWidget, FullscreenWrapper};

    setup() {
        this.actionService = useService("action");
        this.notification = useService("notification");
        this.contentRef = useRef("content");

        this.state = useState({
            dashboard: null,
            widgets: [],
            loading: true,
            error: null,
        });

        onWillStart(async () => {
            await this.loadDashboard();
        });

        useEffect(
            () => {
                if (!this.state.loading && this.contentRef.el) {
                    this.contentRef.el.scrollTop = 0;
                }
            },
            () => [this.state.loading]
        );
    }

    get display() {
        return {
            controlPanel: {},
        };
    }

    async loadDashboard() {
        try {
            const dashboardId = this.props.action.context.active_id || this.props.action.params?.dashboard_id;

            if (!dashboardId) {
                this.state.error = "No dashboard selected";
                this.state.loading = false;
                return;
            }

            const data = await rpc('/mystic_dashboard/load', {
                dashboard_id: dashboardId
            });

            if (data.error) {
                this.state.error = data.error;
            } else {
                this.state.dashboard = data.dashboard;
                this.state.widgets = data.widgets;
                this.dashboardId = data.dashboard.id;
            }
        } catch (error) {
            this.state.error = `Failed to load dashboard: ${error.message}`;
        } finally {
            this.state.loading = false;
        }
    }

    getWidgetSizeClass(size) {
        const sizeMap = {
            '1': 'col-3',
            '2': 'col-6',
            '3': 'col-9',
            '4': 'col-12',
        };
        return sizeMap[size] || 'col-6';
    }

    /**
     * PHASE 1: Quick Print
     * Opens browser's native print dialog.
     * Print layout is handled by @media print CSS.
     */
    async printDashboard() {
        if (!this.dashboardId) {
            this.notification.add("No dashboard loaded", {
                type: "danger",
            });
            return;
        }

        try {
            // Give Chart.js charts time to fully render before printing
            // This ensures Chart.js canvas elements are properly rendered
            const CHART_RENDER_DELAY = 500; // Ms
            await new Promise(resolve => setTimeout(resolve, CHART_RENDER_DELAY));

            // Open native browser print dialog
            // Print layout is controlled by @media print CSS
            window.print();
        } catch (error) {
            this.notification.add(`Failed to open print dialog: ${error.message}`, {
                type: "danger",
            });
        }
    }
}

registry.category("actions").add("mystic_dashboard.dashboard_action", MysticDashboardAction);
