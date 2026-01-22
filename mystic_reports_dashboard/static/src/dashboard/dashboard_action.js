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
import {deserializeDateTime, serializeDateTime} from "@web/core/l10n/dates";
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
                    let needsCleanup = false;
                    try {
                        const config = JSON.parse(userConfig);
                        this.dashboardConfig.period = config.period || 'this_month';
console.log('config  >>>>>>.', config)
                        // Deserialize DateTime strings back to Luxon DateTime objects
                        // Handle both new format (serialized strings) and gracefully ignore old format
                        try {
                            if (config.period === 'last_from_period' && config.lastFromCurrentDays > 0) {
                                const range = this.buildSerializeDateTimeLastFromPeriodRange(config.lastFromCurrentDays)
 console.log('buildLastFromPeriodRange', { ...range });
 console.log('config >> 2', { ...config });
                                this.dashboardConfig.customStart = range.customStart;
                                this.dashboardConfig.customEnd = range.customEnd;
                                // this.dashboardConfig.customStart = config.customStart;
                                // this.dashboardConfig.customEnd = config.customEnd;
                                this.dashboardConfig.filterType = config.filterType || 'datetime';

                                // this.dashboardConfig.period = 'custom';
                                this.dashboardConfig.period = config.period;
                                return;
                            } else {
                                console.warn('Invalid lastFromCurrentDays or not exist');
                                needsCleanup = true;
                                return null;
                            }
                            this.dashboardConfig.customStart = config.customStart
                                ? deserializeDateTime(config.customStart)
                                : null;
                            this.dashboardConfig.customEnd = config.customEnd
                                ? deserializeDateTime(config.customEnd)
                                : null;

                            // Validate that deserialized DateTimes are actually valid
                            if (this.dashboardConfig.customStart && !this.dashboardConfig.customStart.isValid) {
                                console.warn('Invalid customStart DateTime detected, clearing');
                                this.dashboardConfig.customStart = null;
                                needsCleanup = true;
                            }
                            if (this.dashboardConfig.customEnd && !this.dashboardConfig.customEnd.isValid) {
                                console.warn('Invalid customEnd DateTime detected, clearing');
                                this.dashboardConfig.customEnd = null;
                                needsCleanup = true;
                            }

                            // If either date is invalid and we're in custom mode, reset period
                            if (needsCleanup && this.dashboardConfig.period === 'custom') {
                                this.dashboardConfig.period = 'this_month';
                            }
                        } catch (deserializeError) {
                            // Old format or invalid DateTime strings - ignore and set to null
                            console.warn('Failed to deserialize DateTime values, resetting custom dates:', deserializeError);
                            this.dashboardConfig.customStart = null;
                            this.dashboardConfig.customEnd = null;
                            needsCleanup = true;
                            // If custom period was set, reset to default period
                            if (this.dashboardConfig.period === 'custom') {
                                this.dashboardConfig.period = 'this_month';
                            }
                        }

                        this.dashboardConfig.filterType = config.filterType || 'datetime';

                        // Clean up localStorage if we detected invalid data
                        if (needsCleanup) {
                            console.warn('Cleaning up invalid localStorage entry for dashboard config');
                            localStorage.removeItem(localStorageKey);
                        }
                    } catch (e) {
                        // Invalid JSON in localStorage, fall back to default_config
                        console.warn('Failed to parse dashboard config from localStorage:', e);
                        localStorage.removeItem(localStorageKey);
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

    buildLastFromPeriodRange(days) {
        const dateFrom = new Date();
        dateFrom.setHours(0, 0, 0, 0);

        const dateTo = new Date(dateFrom);
        dateTo.setDate(dateFrom.getDate() - days);

        return ({
            // customStart: dateFrom,
            // customEnd: dateTo,
            // TODO: check here
            customStart: dateTo.toISOString().slice(0, 19).replace("T", " "),
            customEnd: dateFrom.toISOString().slice(0, 19).replace("T", " "),
        });
    }

    buildSerializeDateTimeLastFromPeriodRange(days) {
        const range = this.buildLastFromPeriodRange(days);

        return ({
            customStart: serializeDateTime(range.customStart),
            customEnd: serializeDateTime(range .customEnd),
        });
    }

    /**
     * Load dashboard default configuration from server data.
     */
    _loadDefaultConfig(defaultConfig) {
        if (defaultConfig) {
            this.dashboardConfig.period = defaultConfig.period || 'this_month';

            // Deserialize DateTime strings if present
            // TODO: check here too
            try {
                this.dashboardConfig.customStart = defaultConfig.customStart
                    ? deserializeDateTime(defaultConfig.customStart)
                    : null;
                this.dashboardConfig.customEnd = defaultConfig.customEnd
                    ? deserializeDateTime(defaultConfig.customEnd)
                    : null;
            } catch (e) {
                // Invalid DateTime strings from server - ignore
                console.warn('Failed to deserialize DateTime values from server config:', e);
                this.dashboardConfig.customStart = null;
                this.dashboardConfig.customEnd = null;
            }

            this.dashboardConfig.filterType = defaultConfig.filterType || 'datetime';
        }
    }

    /**
     * Handle configuration panel save from dropdown.
     * Updates dashboard config (reactively updates widgets) and saves to localStorage.
     * This is per-user preference, separate from dashboard default_config (set in form view).
     */
    onConfigSave(config) {
        // Validate DateTime objects before saving
        const validCustomStart = config.customStart && config.customStart.isValid ? config.customStart : null;
        const validCustomEnd = config.customEnd && config.customEnd.isValid ? config.customEnd : null;

        // Update state immediately
        this.dashboardConfig.period = config.period;
        this.dashboardConfig.customStart = validCustomStart;
        this.dashboardConfig.customEnd = validCustomEnd;
        this.dashboardConfig.filterType = config.filterType;

        // Persist to localStorage (per-user preference)
        // Serialize DateTime objects to strings for localStorage
        try {
            let configToStore = {};
            if (config.period === 'last_from_period' && config.lastFromCurrentDays > 0) {
                const range = this.buildLastFromPeriodRange(config.lastFromCurrentDays)
                console.log('range.....', range)
                // this.dashboardConfig.customStart = null;
                const customStart = range.customStart;
                const customEnd = range.customEnd;
                // this.dashboardConfig.customEnd = null;
                // const date_1 = customStart && customStart.isValid ? customStart : null;
                // const date_2 = customEnd && customEnd.isValid ? customEnd : null
                this.dashboardConfig.customStart = customStart;
                this.dashboardConfig.customEnd = customEnd;
                configToStore= {
                    customStart: customStart,
                    customEnd: customEnd,
                    period: config.period,
                    // period: 'custom',
                    filterType: 'date' || config.filterType,
                    lastFromCurrentDays: config.lastFromCurrentDays,



                   // customStart: "2025-12-31 22:00:00",
                   //  customEnd: "2026-01-21 22:00:00",
                   //  period: 'custom',
                   //  filterType: 'date' || config.filterType,
                   //  lastFromCurrentDays: config.lastFromCurrentDays,
                }
            } else {
                configToStore = {
                    period: config.period,
                    customStart: validCustomStart ? serializeDateTime(validCustomStart) : null,
                    customEnd: validCustomEnd ? serializeDateTime(validCustomEnd) : null,
                    filterType: config.filterType,
                };
            }
            debugger;
            const localStorageKey = `dashboard_config_${this.dashboardId}`;
            localStorage.setItem(localStorageKey, JSON.stringify(configToStore));
        } catch (e) {
            console.error('Failed to save dashboard config to localStorage:', e);
            // Continue anyway - state is already updated, just localStorage failed
        }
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
