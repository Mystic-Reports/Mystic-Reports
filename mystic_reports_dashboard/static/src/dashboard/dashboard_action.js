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

/** Auto-refresh interval options (seconds) */
const AUTO_REFRESH_INTERVALS = [
    {value: 30, label: _t("30 sec")},
    {value: 60, label: _t("1 min")},
    {value: 300, label: _t("5 min")},
    {value: 600, label: _t("10 min")},
    {value: 900, label: _t("15 min")},
];
/** Default auto-refresh interval in seconds */
const DEFAULT_AUTO_REFRESH_SECONDS = 30;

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
        this.orm = useService("orm");
        this.contentRef = useRef("content");
        this.dashboardWrapperRef = useRef("dashboardWrapper");
        this._refreshTimer = null;
        this._refreshInProgress = false;
        this._pendingWidgetLoads = new Map();
        this.autoRefreshIntervals = AUTO_REFRESH_INTERVALS;

        this._layoutSaveTimer = null;
        this._dirtyPlacements = new Set();
        // Layout edits run one after another: a create that overtakes a
        // delete would trip the one-placement-per-item rule
        this._layoutQueue = Promise.resolve();

        this.state = useState({
            dashboard: null,
            widgets: [],
            // Absent until a dashboard is laid out; the view flows its widgets
            // by sequence and size until then
            layout: null,
            layoutMode: false,
            canEdit: false,
            loading: true,
            error: null,
            autoRefreshEnabled: false,
            autoRefreshInterval: DEFAULT_AUTO_REFRESH_SECONDS,
            lastUpdated: null,
        });

        // Dashboard configuration (time period, etc.)
        // Passed as PROP to Dashboard component for reactivity
        // Initialized with defaults, will be overridden by server data
        this.dashboardConfig = useState({
            period: 'this_month',
            customStart: null,
            customEnd: null,
            filterType: 'datetime',
            refreshKey: 0,
        });
        // Widget load tracking callbacks (not reactive state)
        this.dashboardConfig.registerWidgetLoad = (loaderKey) => this._registerWidgetLoad(loaderKey);
        this.dashboardConfig.unregisterWidgetLoad = (loaderKey) => this._unregisterWidgetLoad(loaderKey);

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

        // A chart draws a bitmap the size of its container. Paper gives it a
        // different one, and scaling the bitmap to fit only blurs it, so the
        // charts are redrawn for the page and again for the screen after.
        useEffect(
            () => {
                const resizeCharts = () => {
                    for (const canvas of document.querySelectorAll(
                        ".o_mystic_dashboard canvas"
                    )) {
                        window.Chart?.getChart(canvas)?.resize();
                    }
                };

                window.addEventListener("beforeprint", resizeCharts);
                window.addEventListener("afterprint", resizeCharts);
                return () => {
                    window.removeEventListener("beforeprint", resizeCharts);
                    window.removeEventListener("afterprint", resizeCharts);
                };
            },
            () => []
        );

        // Marks the page while this dashboard holds fullscreen, so the SCSS
        // can hide Odoo's navbar and breadcrumb without touching any other
        // module's fullscreen.
        useEffect(
            () => {
                const onFullscreenChange = () => {
                    document.documentElement.classList.toggle(
                        "o_mystic_dashboard_fullscreen",
                        document.fullscreenElement === document.documentElement
                    );
                };

                document.addEventListener("fullscreenchange", onFullscreenChange);
                return () => {
                    document.removeEventListener("fullscreenchange", onFullscreenChange);
                    document.documentElement.classList.remove(
                        "o_mystic_dashboard_fullscreen"
                    );
                };
            },
            () => []
        );

        // Auto-refresh: schedule next tick only when enabled; pause on hidden tab.
        // Countdown starts after all widgets finish loading (see _unregisterWidgetLoad).
        useEffect(
            () => {
                const onVisibilityChange = () => {
                    if (document.hidden) {
                        this._clearRefreshTimer();
                    } else if (this.state.autoRefreshEnabled) {
                        this._scheduleNextRefresh();
                    }
                };

                if (this.state.autoRefreshEnabled && !document.hidden) {
                    this._scheduleNextRefresh();
                } else {
                    this._clearRefreshTimer();
                }

                document.addEventListener("visibilitychange", onVisibilityChange);
                return () => {
                    this._clearRefreshTimer();
                    document.removeEventListener("visibilitychange", onVisibilityChange);
                };
            },
            () => [this.state.autoRefreshEnabled, this.state.autoRefreshInterval]
        );
    }

    get display() {
        return {
            controlPanel: {},
            displayName: this.state.dashboard?.name || _t("Dashboard"),
        };
    }

    /**
     * Formatted last successful dashboard update timestamp.
     */
    get formattedLastUpdated() {
        if (!this.state.lastUpdated) {
            return "";
        }
        return this.state.lastUpdated.toLocaleString(undefined, {
            year: "numeric",
            month: "2-digit",
            day: "2-digit",
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
            hour12: false,
        });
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
                return;
            }

            this.state.dashboard = data.dashboard;
            this.state.widgets = data.widgets;
            this.state.layout = data.layout;
            this.state.canEdit = Boolean(data.can_edit);
            this.dashboardId = data.dashboard.id;
            this._markUpdated();
            this._loadConfig(data.dashboard.default_config);
        } catch (error) {
            this.state.error = `Failed to load dashboard: ${error.message}`;
        } finally {
                this.state.loading = false;
        }
    }

    /**
     * Silently reload the full dashboard (structure + widget data).
     * Used by auto-refresh; does not show the initial loading screen.
     * Next interval starts only after all widgets finish loading.
     */
    async refreshDashboard() {
        if (this._refreshInProgress || !this.dashboardId || document.hidden) {
            return;
        }
        this._refreshInProgress = true;
        this._clearRefreshTimer();
        try {
            const data = await rpc("/mystic_dashboard/load", {
                dashboard_id: this.dashboardId,
            });
            if (data.error) {
                console.warn("Dashboard auto-refresh failed:", data.error);
                this._scheduleNextRefresh();
                return;
            }
            this.state.dashboard = data.dashboard;
            this.state.widgets = data.widgets;
            this.state.layout = data.layout;
            // Bump refreshKey so all widget data hooks reload together
            this.dashboardConfig.refreshKey += 1;
            // Text/static-only dashboards never register widget loads
            const hasDataWidgets = (data.widgets || []).some(
                (w) => w._widget_model === "data" || w._widget_model === "multi"
            );
            if (!hasDataWidgets) {
                this._markUpdated();
                this._scheduleNextRefresh();
            }
        } catch (error) {
            console.warn("Dashboard auto-refresh failed:", error);
            this._scheduleNextRefresh();
        } finally {
            this._refreshInProgress = false;
        }
    }

    onAutoRefreshToggle(ev) {
        this.state.autoRefreshEnabled = ev.target.checked;
    }

    onAutoRefreshIntervalChange(ev) {
        const value = parseInt(ev.target.value, 10);
        const allowed = AUTO_REFRESH_INTERVALS.some((opt) => opt.value === value);
        this.state.autoRefreshInterval = allowed ? value : DEFAULT_AUTO_REFRESH_SECONDS;
    }

    // -------------------------------------------------------------------------
    // Layout mode
    // -------------------------------------------------------------------------

    /**
     * Enter or leave layout editing.
     *
     * A dashboard with no layout gets an empty one here, so it starts from a
     * blank grid with every widget waiting in the palette.
     */
    async toggleLayoutMode() {
        if (this.state.layoutMode) {
            await this._flushLayout();
            this.state.layoutMode = false;
            return;
        }
        if (!this.state.layout) {
            this.state.layout = await this.orm.call(
                "mystic.dashboard",
                "ensure_layout",
                [[this.dashboardId], "screen"]
            );
        }
        // Rearranging while the data reloads under you is not editing
        this.state.autoRefreshEnabled = false;
        this.state.layoutMode = true;
    }

    /**
     * Edit the screen layout or the print one.
     *
     * @param {String} kind
     */
    async switchLayoutKind(kind) {
        if (kind === this.state.layoutKind) {
            return;
        }
        await this._flushLayout();
        this.state.layout = await this.orm.call("mystic.dashboard", "ensure_layout", [
            [this.dashboardId],
            kind,
        ]);
        this.state.layoutKind = kind;
        if (kind === "screen") {
            this._screenLayout = this.state.layout;
        }
    }

    /**
     * Change the paper a print layout is arranged for.
     *
     * @param {Object} values
     */
    async setPageSetup(values) {
        await this.orm.write("mystic.dashboard.layout", [this.state.layout.id], values);
        // Paper decides how many rows fit a page, so the guides come back fresh
        this.state.layout = await this.orm.call("mystic.dashboard", "ensure_layout", [
            [this.dashboardId],
            "print",
        ]);
    }

    /**
     * Take a widget out of the palette onto the grid.
     *
     * @param {Number} itemId
     * @param {Object|null} position Cell it was dropped on, if any
     */
    async placeItem(itemId, position = null) {
        await this._queue(async () => {
            // Without a drop spot the server picks a free one, so it needs the
            // moves still waiting in the debounce
            await this._writePlacements();
            this.state.layout = await this.orm.call(
                "mystic.dashboard.layout",
                "place_item",
                [[this.state.layout.id], itemId, position]
            );
        });
    }

    /**
     * Send a widget back to the palette.
     *
     * @param {Object} placement
     */
    async removePlacement(placement) {
        this._dirtyPlacements.delete(placement.id);
        // By id, not by identity: reactivity hands the view its own proxy of
        // the placement, so indexOf on the state's array would miss it
        const placements = this.state.layout.placements;
        const index = placements.findIndex((other) => other.id === placement.id);
        if (index < 0) {
            return;
        }
        placements.splice(index, 1);
        await this._queue(() =>
            this.orm.unlink("mystic.dashboard.layout.placement", [placement.id])
        );
    }

    /** Give the dashboard back its flow layout. */
    async dropLayout() {
        await this._queue(() =>
            this.orm.call("mystic.dashboard", "drop_layout", [
                [this.dashboardId],
                "screen",
            ])
        );
        this._dirtyPlacements.clear();
        this.state.layout = null;
        this.state.layoutMode = false;
    }

    /**
     * A gesture ended: remember what moved and save shortly after, so a run of
     * drags costs one round trip rather than one per drop.
     *
     * @param {Object[]} placements
     */
    onPlacementsChanged(placements) {
        for (const placement of placements) {
            this._dirtyPlacements.add(placement.id);
        }
        clearTimeout(this._layoutSaveTimer);
        this._layoutSaveTimer = setTimeout(() => this._flushLayout(), 400);
    }

    /**
     * Run a layout edit after the ones already queued.
     *
     * @param {Function} edit
     * @returns {Promise}
     */
    _queue(edit) {
        this._layoutQueue = this._layoutQueue.then(edit, edit);
        return this._layoutQueue;
    }

    _flushLayout() {
        return this._queue(() => this._writePlacements());
    }

    async _writePlacements() {
        clearTimeout(this._layoutSaveTimer);
        const dirty = [...this._dirtyPlacements];
        this._dirtyPlacements.clear();
        if (!dirty.length || !this.state.layout) {
            return;
        }
        const byId = new Map(
            this.state.layout.placements.map((placement) => [placement.id, placement])
        );
        const values = dirty
            .map((id) => byId.get(id))
            .filter(Boolean)
            .map(({id, x, y, w, h, allow_page_break, page_break_before}) => ({
                id,
                x,
                y,
                w,
                h,
                allow_page_break,
                page_break_before,
            }));
        if (values.length) {
            await this.orm.call("mystic.dashboard.layout", "save_placements", [
                [this.state.layout.id],
                values,
            ]);
        }
    }

    _markUpdated() {
        this.state.lastUpdated = new Date();
    }

    /**
     * Track an in-flight widget data request. Clears any pending refresh
     * countdown so the interval only starts after all widgets are ready.
     *
     * @param {String} loaderKey Identifies the widget data loader
     */
    _registerWidgetLoad(loaderKey) {
        this._clearRefreshTimer();
        const count = this._pendingWidgetLoads.get(loaderKey) || 0;
        this._pendingWidgetLoads.set(loaderKey, count + 1);
    }

    /**
     * Mark a widget data request as finished. When none remain, update
     * the timestamp and start the auto-refresh countdown.
     *
     * @param {String} loaderKey Identifies the widget data loader
     */
    _unregisterWidgetLoad(loaderKey) {
        const count = (this._pendingWidgetLoads.get(loaderKey) || 0) - 1;
        if (count <= 0) {
            this._pendingWidgetLoads.delete(loaderKey);
        } else {
            this._pendingWidgetLoads.set(loaderKey, count);
        }
        if (this._pendingWidgetLoads.size === 0) {
            this._markUpdated();
            this._scheduleNextRefresh();
        }
    }

    /**
     * Schedule a single refresh after the configured interval.
     * No-op while widgets are still loading or auto-refresh is off.
     */
    _scheduleNextRefresh() {
        this._clearRefreshTimer();
        if (!this.state.autoRefreshEnabled || document.hidden) {
            return;
        }
        if (this._pendingWidgetLoads.size > 0 || this._refreshInProgress) {
            return;
        }
        const allowed = AUTO_REFRESH_INTERVALS.some(
            (opt) => opt.value === this.state.autoRefreshInterval
        );
        const seconds = allowed
            ? this.state.autoRefreshInterval
            : DEFAULT_AUTO_REFRESH_SECONDS;
        this._refreshTimer = setTimeout(() => {
            this.refreshDashboard();
        }, seconds * 1000);
    }

    _clearRefreshTimer() {
        if (this._refreshTimer) {
            clearTimeout(this._refreshTimer);
            this._refreshTimer = null;
        }
    }

    /**
     * Load the dashboard configuration, by priority:
     * 1. User's session preference (localStorage)
     * 2. Dashboard default_config (from DB)
     * 3. Hardcoded fallback
     *
     * @param {Object} defaultConfig - Default config from server
     */
    _loadConfig(defaultConfig) {
        const localStorageKey = `dashboard_config_${this.dashboardId}`;
        const userConfig = localStorage.getItem(localStorageKey);

        if (!userConfig) {
            this._loadDefaultConfig(defaultConfig);
            return;
        }

        try {
            const config = JSON.parse(userConfig);
            this.dashboardConfig.period = config.period || 'this_month';
            const needsCleanup = this._loadCustomRange(config);
            this.dashboardConfig.filterType = config.filterType || 'datetime';

            if (needsCleanup) {
                console.warn('Cleaning up invalid localStorage entry for dashboard config');
                localStorage.removeItem(localStorageKey);
            }
        } catch (e) {
            // Invalid JSON in localStorage, fall back to default_config
            console.warn('Failed to parse dashboard config from localStorage:', e);
            localStorage.removeItem(localStorageKey);
            this._loadDefaultConfig(defaultConfig);
        }
    }

    /**
     * Deserialize the stored custom date range into the live config.
     * Values that do not parse (older storage format) or that deserialize
     * to invalid DateTimes are dropped, and a custom period falls back to
     * the default one.
     *
     * @param {Object} config - Parsed localStorage config
     * @returns {Boolean} whether the stored entry should be discarded
     */
    _loadCustomRange(config) {
        let needsCleanup = false;
        try {
            this.dashboardConfig.customStart = rawDT(
                config.customStart ? deserializeDateTime(config.customStart) : null
            );
            this.dashboardConfig.customEnd = rawDT(
                config.customEnd ? deserializeDateTime(config.customEnd) : null
            );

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
        } catch (deserializeError) {
            console.warn('Failed to deserialize DateTime values, resetting:', deserializeError);
            this.dashboardConfig.customStart = null;
            this.dashboardConfig.customEnd = null;
            needsCleanup = true;
        }

        if (needsCleanup && this.dashboardConfig.period === 'custom') {
            this.dashboardConfig.period = 'this_month';
        }
        return needsCleanup;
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
        // Period/filter changes should use the normal loading UX — stop auto-refresh
        this.state.autoRefreshEnabled = false;
        this._clearRefreshTimer();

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

        // The page is drawn again on the server, so it needs the period being
        // read: that choice lives in this browser, nowhere else
        const action = await this.orm.call("mystic.dashboard", "action_print_pdf", [
            [this.dashboardId],
            this._periodParams(),
        ]);
        await this.actionService.doAction(action);
    }

    /** Open the page the printed document is drawn from. */
    previewPrint() {
        if (!this.dashboardId) {
            this.notification.add(_t("No dashboard loaded"), {type: "danger"});
            return;
        }
        const query = new URLSearchParams(
            Object.entries(this._periodParams()).filter(([, value]) => value)
        );
        this.actionService.doAction({
            type: "ir.actions.act_url",
            url: `/mystic_dashboard/print/${this.dashboardId}?${query}`,
            target: "new",
        });
    }

    /**
     * The period as the printed page's address carries it.
     *
     * @returns {Object}
     */
    _periodParams() {
        const config = this.dashboardConfig;
        const params = {
            period: config.period,
            filter_type: config.filterType || "datetime",
        };
        if (config.period === "custom") {
            params.custom_start = config.customStart
                ? serializeDateTime(config.customStart)
                : null;
            params.custom_end = config.customEnd
                ? serializeDateTime(config.customEnd)
                : null;
        }
        return params;
    }

}

registry.category("actions").add("mystic_dashboard.dashboard_action", MysticDashboardAction);
