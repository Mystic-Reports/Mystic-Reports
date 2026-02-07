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

import {Component, markRaw, onWillStart, useEffect, useRef, useState} from "@odoo/owl";
import {deserializeDateTime, serializeDateTime} from "@web/core/l10n/dates";
import {Dashboard} from "./dashboard";
import {DashboardConfigPanel} from "./dashboard_config_panel";
import {Layout} from "@web/search/layout";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";
import {_t} from "@web/core/l10n/translation";
import {registry} from "@web/core/registry";
import {rpc} from "@web/core/network/rpc";
import {useService} from "@web/core/utils/hooks";

/**
 * @param {DateTime|null} dt
 * @returns {DateTime|null}
 */
function rawDT(dt) {
    return dt ? markRaw(dt) : null;
}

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

                        // Deserialize DateTime strings back to Luxon DateTime objects
                        // Handle both new format (serialized strings) and gracefully ignore old format
                        try {
                            this.dashboardConfig.customStart = rawDT(
                                config.customStart ? deserializeDateTime(config.customStart) : null
                            );
                            this.dashboardConfig.customEnd = rawDT(
                                config.customEnd ? deserializeDateTime(config.customEnd) : null
                            );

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
                            console.warn('Failed to deserialize DateTime values, resetting:', deserializeError);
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

    /**
     * Load dashboard default configuration from server data.
     * @param {Object} defaultConfig - Default config from server
     */
    _loadDefaultConfig(defaultConfig) {
        if (defaultConfig) {
            this.dashboardConfig.period = defaultConfig.period || 'this_month';

            // Deserialize DateTime strings if present
            try {
                this.dashboardConfig.customStart = rawDT(
                    defaultConfig.customStart ? deserializeDateTime(defaultConfig.customStart) : null
                );
                this.dashboardConfig.customEnd = rawDT(
                    defaultConfig.customEnd ? deserializeDateTime(defaultConfig.customEnd) : null
                );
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
     * @param {Object} config - Configuration object
     */
    onConfigSave(config) {
        // Validate DateTime objects before saving
        const validCustomStart = config.customStart && config.customStart.isValid ? config.customStart : null;
        const validCustomEnd = config.customEnd && config.customEnd.isValid ? config.customEnd : null;

        // Update state immediately
        this.dashboardConfig.period = config.period;
        this.dashboardConfig.customStart = rawDT(validCustomStart);
        this.dashboardConfig.customEnd = rawDT(validCustomEnd);
        this.dashboardConfig.filterType = config.filterType;

        // Persist to localStorage (per-user preference)
        // Serialize DateTime objects to strings for localStorage
        try {
            const configToStore = {
                period: config.period,
                customStart: validCustomStart ? serializeDateTime(validCustomStart) : null,
                customEnd: validCustomEnd ? serializeDateTime(validCustomEnd) : null,
                filterType: config.filterType,
            };
            const localStorageKey = `dashboard_config_${this.dashboardId}`;
            localStorage.setItem(localStorageKey, JSON.stringify(configToStore));
        } catch (e) {
            console.error('Failed to save dashboard config to localStorage:', e);
            // Continue anyway - state is already updated, just localStorage failed
        }
    }

    /**
     * Opens browser print dialog with auto-detected orientation.
     * Wide tables (8+ columns marked with .print-landscape) trigger landscape mode.
     */
    async printDashboard() {
        if (!this.dashboardId) {
            this.notification.add(_t("No dashboard loaded"), {type: "danger"});
            return;
        }

        // Allow Chart.js canvases to fully render
        await new Promise(resolve => setTimeout(resolve, 500));

        const landscape = this._hasWideTable();
        this._setPrintOrientation(landscape);
        window.print();
    }

    /**
     * Check if any table has 8+ columns (landscape threshold).
     * @returns {Boolean} True if wide table found
     */
    _hasWideTable() {
        const tables = document.querySelectorAll('.o_dashboard_widget_table table');
        for (const table of tables) {
            const headerCells = table.querySelectorAll('thead tr:last-child th');
            if (headerCells.length >= 8) return true;
        }
        return false;
    }

    /**
     * Inject @page rule for print orientation.
     * Appended to body to cascade after Odoo's default @page rules.
     * @param {Boolean} landscape - Use landscape orientation
     */
    _setPrintOrientation(landscape) {
        const STYLE_ID = 'mystic-print-orientation';
        document.getElementById(STYLE_ID)?.remove();

        const style = document.createElement('style');
        style.id = STYLE_ID;
        style.textContent = landscape
            ? '@page { size: A4 landscape; margin: 12mm 15mm; }'
            : '@page { size: A4 portrait; margin: 15mm 12mm; }';
        document.body.appendChild(style);
    }
}

registry.category("actions").add("mystic_dashboard.dashboard_action", MysticDashboardAction);
