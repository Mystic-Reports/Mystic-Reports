/** @odoo-module **/

import {registry} from "@web/core/registry";
import {Layout} from "@web/search/layout";
import {Component, onWillStart, useRef, useState} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";
import {rpc} from "@web/core/network/rpc";
import {standardActionServiceProps} from "@web/webclient/actions/action_service";
import {DashboardWidget} from "./dashboard_widget";
import {exportDashboardToPDF} from "./pdf_export";

export class DashboardPreviewAction extends Component {
    static template = "mystic_reports_dashboard.DashboardPreviewAction";
    static components = {Layout, DashboardWidget};
    static props = {...standardActionServiceProps};

    setup() {
        this.actionService = useService("action");
        this.notification = useService("notification");
        this.contentRef = useRef("content");

        this.state = useState({
            dashboard: null,
            widgets: [],
            loading: true,
            error: null,
            exporting: false,
        });

        onWillStart(async () => {
            await this.loadDashboard();
        });
    }

    get display() {
        return {
            controlPanel: {},
        };
    }

    async loadDashboard() {
        try {
            const dashboardId = this.props.action.context.dashboard_id;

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
            }
        } catch (error) {
            this.state.error = `Failed to load dashboard: ${error.message}`;
        } finally {
            this.state.loading = false;
        }
    }

    async onPrintPDF() {
        if (this.state.exporting) {
            return;
        }

        try {
            this.state.exporting = true;

            this.notification.add('Preparing PDF export...', {
                type: 'info',
            });

            // Wait for all charts to finish rendering
            await this._waitForChartsReady();

            // Get the dashboard content element
            const dashboardElement = this.contentRef.el;
            if (!dashboardElement) {
                throw new Error('Dashboard content not found');
            }

            // Export to PDF (will load html2pdf.js from CDN if needed)
            await exportDashboardToPDF(
                dashboardElement,
                this.state.dashboard?.name || 'dashboard'
            );

            this.notification.add('PDF exported successfully', {
                type: 'success',
            });
        } catch (error) {
            console.error('PDF export error:', error);
            this.notification.add('Failed to export PDF: ' + error.message, {
                type: 'danger',
            });
        } finally {
            this.state.exporting = false;
        }
    }

    /**
     * Wait for all charts to finish rendering before PDF export
     * Polls the dashboard for chart readiness with timeout
     * @returns {Promise<void>}
     */
    async _waitForChartsReady() {
        const maxWaitTime = 5000; // 5 seconds max
        const pollInterval = 100; // Check every 100ms
        const startTime = Date.now();

        while (Date.now() - startTime < maxWaitTime) {
            const canvases = this.contentRef.el.querySelectorAll('.o_dashboard_widget_chart canvas');

            if (canvases.length === 0) {
                // No charts in dashboard, we're ready
                return;
            }

            // Check if all canvases have been rendered (non-zero dimensions)
            const allChartsReady = Array.from(canvases).every(canvas => {
                return canvas.width > 0 && canvas.height > 0;
            });

            if (allChartsReady) {
                // Give extra time for any animations to complete
                await new Promise(resolve => setTimeout(resolve, 300));
                return;
            }

            // Wait before checking again
            await new Promise(resolve => setTimeout(resolve, pollInterval));
        }

        // Timeout reached, proceed anyway but log warning
        console.warn('Chart readiness timeout reached, proceeding with export');
    }
}

registry.category("actions").add("mystic_dashboard.preview_action", DashboardPreviewAction);
