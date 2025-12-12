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
import {_t} from "@web/core/l10n/translation";
import {rpc} from "@web/core/network/rpc";
import {Dashboard} from "./dashboard";
import {DashboardConfigPanel} from "./dashboard_config_panel";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";

export class MysticDashboardAction extends Component {
    static template = "mystic_reports_dashboard.DashboardAction";
    static components = {Layout, Dashboard, DashboardConfigPanel, ToggleFullscreenButton};

    setup() {
        this.actionService = useService("action");
        this.notification = useService("notification");
        this.contentRef = useRef("content");
        this.dashboardWrapperRef = useRef("dashboardWrapper");

        this.state = useState({
            dashboard: null,
            widgets: [],
            loading: true,
            error: null,
        });

        // Dashboard configuration (time period, etc.)
        // Passed as PROP to Dashboard component for reactivity
        // Initialized with defaults, will be overridden by server data
        this.dashboardConfig = useState({
            period: 'this_month',
            customStart: null,
            customEnd: null,
            filterType: 'datetime',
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
            displayName: this.state.dashboard?.name || _t("Dashboard"),
        };
    }

    async loadDashboard() {
        try {
            const dashboardId = this.props.action.context.active_id || this.props.action.params?.dashboard_id;

            if (!dashboardId) {
                this.state.error = _t("No dashboard selected");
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

                // Load dashboard configuration with priority:
                // 1. User's session preference (localStorage)
                // 2. Dashboard default_config (from DB)
                // 3. Hardcoded fallback
                const localStorageKey = `dashboard_config_${this.dashboardId}`;
                const userConfig = localStorage.getItem(localStorageKey);

                if (userConfig) {
                    // User has a saved preference - use it
                    try {
                        const config = JSON.parse(userConfig);
                        this.dashboardConfig.period = config.period || 'this_month';
                        this.dashboardConfig.customStart = config.customStart || null;
                        this.dashboardConfig.customEnd = config.customEnd || null;
                        this.dashboardConfig.filterType = config.filterType || 'datetime';
                    } catch (e) {
                        // Invalid JSON in localStorage, fall back to default_config
                        this._loadDefaultConfig(data.dashboard.default_config);
                    }
                } else {
                    // No user preference, use dashboard default
                    this._loadDefaultConfig(data.dashboard.default_config);
                }
            }
        } catch (error) {
            this.state.error = `Failed to load dashboard: ${error.message}`;
        } finally {
            this.state.loading = false;
        }
    }

    /**
     * Load dashboard default configuration from server data.
     */
    _loadDefaultConfig(defaultConfig) {
        if (defaultConfig) {
            this.dashboardConfig.period = defaultConfig.period || 'this_month';
            this.dashboardConfig.customStart = defaultConfig.customStart || null;
            this.dashboardConfig.customEnd = defaultConfig.customEnd || null;
            this.dashboardConfig.filterType = defaultConfig.filterType || 'datetime';
        }
    }

    /**
     * Handle configuration panel save from dropdown.
     * Updates dashboard config (reactively updates widgets) and saves to localStorage.
     * This is per-user preference, separate from dashboard default_config (set in form view).
     */
    onConfigSave(config) {
        // Update state immediately
        this.dashboardConfig.period = config.period;
        this.dashboardConfig.customStart = config.customStart;
        this.dashboardConfig.customEnd = config.customEnd;
        this.dashboardConfig.filterType = config.filterType;

        // Persist to localStorage (per-user preference)
        const localStorageKey = `dashboard_config_${this.dashboardId}`;
        localStorage.setItem(localStorageKey, JSON.stringify(config));
    }

    /**
     * PHASE 1: Quick Print
     * Opens browser's native print dialog.
     * Print layout is handled by @media print CSS.
     */
    async printDashboard() {
        if (!this.dashboardId) {
            this.notification.add(_t("No dashboard loaded"), {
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
            this.notification.add(_t("Failed to open print dialog: %s", error.message), {
                type: "danger",
            });
        }
    }
}

registry.category("actions").add("mystic_dashboard.dashboard_action", MysticDashboardAction);
