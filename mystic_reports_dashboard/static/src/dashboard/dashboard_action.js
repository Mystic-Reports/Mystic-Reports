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
import {Component, onWillStart, useEffect, useRef, useState, useSubEnv} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";
import {rpc} from "@web/core/network/rpc";
import {Dashboard} from "./dashboard";
import {DashboardConfigPanel} from "./dashboard_config_panel";
import {FullscreenWrapper} from "../fullscreen_wrapper/fullscreen_wrapper";

export class MysticDashboardAction extends Component {
    static template = "mystic_reports_dashboard.DashboardAction";
    static components = {Layout, Dashboard, DashboardConfigPanel, FullscreenWrapper};

    setup() {
        this.actionService = useService("action");
        this.notification = useService("notification");
        this.contentRef = useRef("content");

        this.state = useState({
            dashboard: null,
            widgets: [],
            loading: true,
            error: null,
            isFullscreen: false,
        });

        // Dashboard configuration (time period, etc.)
        // Passed as PROP to Dashboard component for reactivity
        this.dashboardConfig = useState({
            period: 'this_month',
            customStart: null,
            customEnd: null,
        });

        // Color bindings for consistent chart coloring across widgets
        // Provided via env to avoid prop drilling
        this.colorBindings = {};
        useSubEnv({
            colorBindings: this.colorBindings,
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

        // Track fullscreen state changes
        useEffect(
            () => {
                const handleFullscreenChange = () => {
                    this.state.isFullscreen = Boolean(document.fullscreenElement);
                };

                document.addEventListener('fullscreenchange', handleFullscreenChange);

                return () => {
                    document.removeEventListener('fullscreenchange', handleFullscreenChange);
                };
            },
            () => []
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

    /**
     * Handle configuration panel save.
     * Updates dashboard config which is passed as prop to child widgets.
     */
    onConfigSave(config) {
        this.dashboardConfig.period = config.period;
        this.dashboardConfig.customStart = config.customStart;
        this.dashboardConfig.customEnd = config.customEnd;
    }

    /**
     * Toggle fullscreen mode for the dashboard
     */
    async toggleFullscreen() {
        // Find the fullscreen wrapper element in the DOM
        const wrapperEl = this.contentRef.el?.querySelector('.o_fullscreen_wrapper');
        if (!wrapperEl) return;

        if (!document.fullscreenElement) {
            try {
                await wrapperEl.requestFullscreen();
            } catch (err) {
                console.error('Failed to enter fullscreen:', err);
            }
        } else {
            try {
                await document.exitFullscreen();
            } catch (err) {
                console.error('Failed to exit fullscreen:', err);
            }
        }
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
