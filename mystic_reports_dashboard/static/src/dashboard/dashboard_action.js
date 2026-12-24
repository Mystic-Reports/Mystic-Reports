/** @odoo-module **/

import {
    Component,
    markRaw,
    onWillStart,
    onWillUnmount,
    useEffect,
    useRef,
    useState,
} from "@odoo/owl";
import {PREDEFINED_PERIOD, periodParams} from "./periods";
import {deserializeDateTime, serializeDateTime} from "@web/core/l10n/dates";
import {ConfirmationDialog} from "@web/core/confirmation_dialog/confirmation_dialog";
import {CopyToDashboardDialog} from "./copy_to_dashboard_dialog";
import {Dashboard} from "./dashboard";
import {DashboardConfigPanel} from "./dashboard_config_panel";
import {Layout} from "@web/search/layout";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";
import {_t} from "@web/core/l10n/translation";
import {loadsData} from "./widget_kinds";
import {makeWidgetContext} from "./widget_context";
import {registry} from "@web/core/registry";
import {rpc} from "@web/core/network/rpc";
import {useService} from "@web/core/utils/hooks";
import {user} from "@web/core/user";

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
        this.dialog = useService("dialog");
        this.orm = useService("orm");
        this.contentRef = useRef("content");
        this.dashboardWrapperRef = useRef("dashboardWrapper");
        this._refreshTimer = null;
        this._refreshInProgress = false;
        this._pendingWidgetLoads = new Map();
        // Counts each period chosen, and again as it is set: placeholders
        // read across either are for another period, and are not put in
        this._periodChanges = 0;
        this.autoRefreshIntervals = AUTO_REFRESH_INTERVALS;

        this._layoutSaveTimer = null;
        this._dirtyPlacements = new Set();
        // Layout edits run one after another: a create that overtakes a
        // delete would trip the one-placement-per-item rule
        this._layoutQueue = Promise.resolve();

        this.state = useState({
            dashboard: null,
            widgets: [],
            layout: null,
            layoutMode: false,
            // The kind of layout the editor was opened from, shown again on
            // leaving it. In state rather than on `this`: the empty grid opens
            // the editor through a getter, which runs on the template's
            // context, where an assignment to `this` is lost.
            viewedKind: null,
            // Arranging the widgets, and changing which widgets there are: a
            // manager may do the first on a system dashboard but not the second
            canEditLayout: false,
            canEditContent: false,
            loading: true,
            error: null,
            autoRefreshEnabled: false,
            autoRefreshInterval: DEFAULT_AUTO_REFRESH_SECONDS,
            lastUpdated: null,
        });

        // The period chosen: the server's default, then the user's stored
        // choice
        this.dashboardConfig = useState({
            period: 'this_month',
            periodId: null,
            customStart: null,
            customEnd: null,
            filterType: 'datetime',
            // The period by its name and its dates, as the header shows it
            periodValues: null,
        });
        // What the widgets are given of the dashboard (see `WidgetContext`).
        // Its period is set with the period chosen, once its placeholders
        // are read; copying, once the user is known to have dashboards of
        // their own to edit
        this.widgetContext = useState(
            makeWidgetContext({
                loadStarted: (loaderKey) => this._registerWidgetLoad(loaderKey),
                loadEnded: (loaderKey) => this._unregisterWidgetLoad(loaderKey),
                edit: (widget) => this.editWidget(widget),
            })
        );

        onWillStart(async () => {
            await this.loadDashboard();
        });
        // A move still waiting for its debounce is saved on the way out
        onWillUnmount(() => this._writePlacements());

        useEffect(
            () => {
                if (!this.state.loading && this.contentRef.el) {
                    this.contentRef.el.scrollTop = 0;
                }
            },
            () => [this.state.loading]
        );

        // A chart is a bitmap sized to its container: printed from the
        // browser it is redrawn for the page, and for the screen after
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

    /**
     * Whether the print layout is shown, outside the editor: the browser
     * then prints it as its PDF, the sheet alone on its paper.
     */
    get showsPaper() {
        return Boolean(this.state.layout?.page) && !this.state.layoutMode;
    }

    /**
     * The period shown, by its name and its dates, as the placeholders read
     * it; one without a name, such as a custom range, by its dates alone.
     */
    get periodText() {
        const values = this.dashboardConfig.periodValues;
        if (!values?.period) {
            return "";
        }
        if (!values.period_label || values.period_label === values.period) {
            return values.period;
        }
        return `${values.period_label} · ${values.period}`;
    }

    async loadDashboard() {
        try {
            const dashboardId = this.props.action.context.active_id || this.props.action.params?.dashboard_id;

            if (!dashboardId) {
                this.state.error = _t("No dashboard selected");
                this.state.loading = false;
                return;
            }

            const data = await this._requestDashboard(dashboardId);

            if (data.error) {
                this.state.error = data.error;
                return;
            }

            this.state.dashboard = data.dashboard;
            this.state.widgets = data.widgets;
            this.state.layout = data.layout;
            this.state.canEditLayout = Boolean(data.can_edit_layout);
            this.state.canEditContent = Boolean(data.can_edit);
            this.dashboardId = data.dashboard.id;
            if (
                await user.hasGroup(
                    "mystic_reports_dashboard.group_mystic_dashboard_manager"
                )
            ) {
                this.widgetContext.copy = (widget) => this.copyWidget(widget);
            }
            this._markUpdated();
            this._loadConfig(data.dashboard.default_config);
            // Before the dashboard is drawn: no text shows its placeholders
            // as typed
            this._showPlaceholders(await this._readPlaceholders(this.dashboardConfig));
            this.widgetContext.period = periodParams(this.dashboardConfig);
            if (this.props.action.params?.layout_mode && this.state.canEditLayout) {
                await this.enterLayoutMode();
            }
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
        // A refresh would replace the layout being edited with the saved one
        if (this._refreshInProgress || !this.dashboardId || document.hidden || this.state.layoutMode) {
            return;
        }
        this._refreshInProgress = true;
        this._clearRefreshTimer();
        const kind = this.state.layout.kind;
        let data = null;
        try {
            data = await this._fetchDashboard(kind);
        } catch (error) {
            data = {error};
        } finally {
            // Over once the answer is in: what follows may start the next
            // countdown, which a refresh in progress holds off. Showing a
            // dashboard none of whose widgets loads starts it, and so does a
            // failed refresh.
            this._refreshInProgress = false;
        }
        // The editor opened meanwhile: the saved layout would undo its moves
        if (this.state.layoutMode) {
            return;
        }
        // The other layout was shown meanwhile: this answer would take it
        // back. Its widgets may have loaded while this refresh held off the
        // countdown, so the countdown is started here.
        if (this.state.layout.kind !== kind) {
            this._scheduleNextRefresh();
            return;
        }
        if (data.error) {
            console.warn("Dashboard auto-refresh failed:", data.error);
            this._scheduleNextRefresh();
            return;
        }
        this._showDashboard(data);
    }

    /**
     * Put a fetched dashboard on screen and reload its widgets' data.
     *
     * @param {Object} data what `_fetchDashboard` returns
     */
    _showDashboard(data) {
        this.state.dashboard = data.dashboard;
        this.state.widgets = data.widgets;
        this.state.layout = data.layout;
        if (data.placeholders) {
            this._showPlaceholders(data.placeholders);
        }
        // Bump refreshKey so all widget data hooks reload together
        this.widgetContext.refreshKey += 1;
        // Only the widgets the layout places load, and text never does:
        // without one that loads, nothing would start the next countdown
        const placed = new Set(data.layout.placements.map((p) => p.item_id));
        const hasDataWidgets = (data.widgets || []).some(
            (w) => loadsData(w) && placed.has(w.item_id)
        );
        if (!hasDataWidgets) {
            this._markUpdated();
            this._scheduleNextRefresh();
        }
    }

    /**
     * Show the screen layout or the print one.
     *
     * @param {String} kind
     */
    async showLayout(kind) {
        if (kind === this.state.layout.kind) {
            return;
        }
        const data = await this._fetchDashboard(kind);
        if (data.error) {
            this.state.error = data.error;
            return;
        }
        this._showDashboard(data);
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

    /** The empty grid's way into the editor, for those who may edit. */
    get editFromGrid() {
        return this.state.canEditLayout ? () => this.enterLayoutMode() : undefined;
    }

    /**
     * Start editing the layout shown. A dashboard still showing its flow gets
     * a layout that starts from it.
     */
    async enterLayoutMode() {
        this.state.viewedKind = this.state.layout.kind;
        if (!this.state.layout.id) {
            this.state.layout = await this.orm.call("mystic.dashboard", "ensure_layout", [
                [this.dashboardId],
                "screen",
            ]);
        }
        // Rearranging while the data reloads under you is not editing
        this.state.autoRefreshEnabled = false;
        this.state.layoutMode = true;
    }

    /**
     * Leave the editor, showing the layout it was opened from. Every edit is
     * already saved as it is made; this only waits for the last ones.
     */
    async saveLayout() {
        await this.switchLayoutKind(this.state.viewedKind);
        await this._flushLayout();
        this.state.layoutMode = false;
    }

    /**
     * Edit the screen layout or the print one.
     *
     * @param {String} kind
     */
    async switchLayoutKind(kind) {
        if (kind === this.state.layout.kind) {
            return;
        }
        await this._flushLayout();
        this.state.layout = await this.orm.call("mystic.dashboard", "ensure_layout", [
            [this.dashboardId],
            kind,
        ]);
        // Opened in the editor, a print layout is stored: the view offers it
        if (kind === "print") {
            this.state.dashboard.has_print_layout = true;
        }
        // The palette says where else each widget is placed, and the layout
        // just left may have changed that
        await this._reloadWidgets({refresh: false});
    }

    /** The kind of layout the dashboard opens on, while it has two. */
    get openingLayout() {
        return this.state.dashboard.has_print_layout
            ? this.state.dashboard.opening_layout
            : undefined;
    }

    /**
     * Open the dashboard on a layout from now on.
     *
     * @param {String} kind
     */
    async setOpeningLayout(kind) {
        await this.orm.call("mystic.dashboard", "set_opening_layout", [
            [this.dashboardId],
            kind,
        ]);
        this.state.dashboard.opening_layout = kind;
    }

    /**
     * Change the paper a print layout is arranged for.
     *
     * @param {Object} values
     */
    async setPageSetup(values) {
        await this._queue(async () => {
            // The layout comes back whole, so moves still waiting go first
            await this._writePlacements();
            await this.orm.write("mystic.dashboard.layout", [this.state.layout.id], values);
            // Paper decides how many rows fit a page
            this._applyLayout(
                await this.orm.call("mystic.dashboard", "ensure_layout", [
                    [this.dashboardId],
                    "print",
                ])
            );
        });
    }

    /**
     * Take a widget out of the palette onto the grid.
     *
     * @param {Number} itemId
     * @param {Object|null} position Cell it was dropped on, if any
     */
    async placeItem(itemId, position = null) {
        await this._queue(async () => {
            // The server picks a free spot when none is given, so it needs
            // the moves still waiting to be saved
            await this._writePlacements();
            this._applyLayout(
                await this.orm.call("mystic.dashboard.layout", "place_item", [
                    [this.state.layout.id],
                    itemId,
                    position,
                ])
            );
        });
    }

    /** Put every widget still in the palette onto the grid. */
    async placeAll() {
        await this._queue(async () => {
            await this._writePlacements();
            this._applyLayout(
                await this.orm.call("mystic.dashboard.layout", "place_all_items", [
                    [this.state.layout.id],
                ])
            );
        });
    }

    /** Send every widget back to the palette. */
    async clearPlacements() {
        this._dirtyPlacements.clear();
        await this._queue(async () => {
            this.state.layout = await this.orm.call(
                "mystic.dashboard.layout",
                "clear_placements",
                [[this.state.layout.id]]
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
        // Taken out of the layout only once the edits before it are in: an
        // earlier one still out would bring the whole layout back, this
        // placement with it
        await this._queue(async () => {
            // By id: the view holds a reactive proxy of the placement, which
            // indexOf on the state's array would not find
            const placements = this.state.layout.placements;
            const index = placements.findIndex((other) => other.id === placement.id);
            if (index < 0) {
                return;
            }
            placements.splice(index, 1);
            await this.orm.unlink("mystic.dashboard.layout.placement", [placement.id]);
        });
    }

    /**
     * Copy a widget to another dashboard, asked for with the copy's name.
     *
     * @param {Object} widget
     */
    copyWidget(widget) {
        this.dialog.add(CopyToDashboardDialog, {
            itemId: widget.item_id,
            name: widget.name || "",
            dashboardId: this.dashboardId,
        });
    }

    /**
     * Open a widget's form, through its item: whatever model it is of. The
     * widgets are fetched again once it is closed.
     *
     * @param {Object} widget
     */
    async editWidget(widget) {
        await this.actionService.doActionButton({
            type: "object",
            name: "action_open_widget",
            resModel: "mystic.dashboard.item",
            resId: widget.item_id,
            onClose: () => this._reloadWidgets(),
        });
    }

    /**
     * Add a widget to the dashboard from the layout editor; it then waits in
     * the palette.
     *
     * @param {String} kind the kind of widget to make
     */
    async addItem(kind) {
        await this.actionService.doActionButton({
            type: "object",
            name: "action_add_item",
            args: JSON.stringify([kind]),
            resModel: "mystic.dashboard",
            resId: this.dashboardId,
            onClose: () => this._reloadWidgets(),
        });
    }

    /**
     * Copy a widget, item and all; the copy waits in the palette.
     *
     * @param {Object} widget
     */
    async duplicateItem(widget) {
        await this.orm.call("mystic.dashboard.item", "clone_widget", [[widget.item_id]]);
        await this._reloadWidgets({refresh: false});
    }

    /**
     * Take a widget off the dashboard. Offered for a widget no layout places,
     * so nothing on screen or on paper loses it.
     *
     * @param {Object} widget
     */
    removeItem(widget) {
        this.dialog.add(ConfirmationDialog, {
            title: _t("Remove Widget"),
            body: _t(
                'Remove "%s" from this dashboard? The widget itself is deleted with it.',
                widget.name || _t("Untitled Widget")
            ),
            confirmLabel: _t("Remove"),
            confirm: async () => {
                await this.orm.unlink("mystic.dashboard.item", [widget.item_id]);
                await this._reloadWidgets({refresh: false});
            },
        });
    }

    /**
     * Fetch the widgets again, leaving the layout being edited as it is.
     *
     * @param {Object} [options]
     * @param {Boolean} [options.refresh=true] make the widgets' data hooks
     *   reload too; off when only the list of widgets changed
     */
    async _reloadWidgets({refresh = true} = {}) {
        const data = await this._fetchDashboard();
        if (!data.error) {
            this.state.widgets = data.widgets;
            if (data.placeholders) {
                this._showPlaceholders(data.placeholders);
            }
            if (refresh) {
                this.widgetContext.refreshKey += 1;
            }
        }
    }

    /**
     * Save what a gesture moved, debounced so a run of drags is one request.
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
        if (!dirty.length) {
            return;
        }
        const byId = new Map(
            this.state.layout.placements.map((placement) => [placement.id, placement])
        );
        const values = dirty
            .map((id) => byId.get(id))
            .filter(Boolean)
            .map(({id, x, y, w, h, allow_page_break, page_break_before, fit_content}) => ({
                id,
                x,
                y,
                w,
                h,
                allow_page_break,
                page_break_before,
                fit_content,
            }));
        if (values.length) {
            // Not through the orm service: it refuses calls once the
            // component is destroyed, and this one may run on the way out
            await rpc("/web/dataset/call_kw/mystic.dashboard.layout/save_placements", {
                model: "mystic.dashboard.layout",
                method: "save_placements",
                args: [[this.state.layout.id], values],
                kwargs: {context: user.context},
            });
        }
    }

    /**
     * Take a layout from the server, keeping the moves made while the request
     * was out: they are still to be saved, and the response predates them.
     *
     * @param {Object} layout
     */
    _applyLayout(layout) {
        const local = new Map(
            this.state.layout.placements.map((placement) => [placement.id, placement])
        );
        for (const placement of layout.placements) {
            if (this._dirtyPlacements.has(placement.id) && local.has(placement.id)) {
                const {x, y, w, h, allow_page_break, page_break_before, fit_content} =
                    local.get(placement.id);
                Object.assign(placement, {
                    x,
                    y,
                    w,
                    h,
                    allow_page_break,
                    page_break_before,
                    fit_content,
                });
            }
        }
        this.state.layout = layout;
    }

    _markUpdated() {
        this.state.lastUpdated = new Date();
    }

    /**
     * Put in what the placeholders read: the period's own text in the
     * header, each widget's with the widgets.
     *
     * @param {Object|null} placeholders as `_readPlaceholders` answers
     */
    _showPlaceholders(placeholders) {
        this.dashboardConfig.periodValues = placeholders?.dashboard || null;
        this.widgetContext.placeholders = placeholders?.widgets || null;
    }

    /**
     * What the placeholders of text widgets, titles and notes read for a
     * period.
     *
     * @param {Object} config the dashboard period
     * @returns {Promise<Object|null>} null when they cannot be read: the
     *   text then stays as typed
     */
    async _readPlaceholders(config) {
        try {
            const placeholders = await this.orm.call(
                "mystic.dashboard",
                "get_placeholders",
                [[this.dashboardId]],
                {period: periodParams(config)}
            );
            return placeholders.error ? null : placeholders;
        } catch (error) {
            console.warn("Failed to load the placeholders:", error);
            return null;
        }
    }

    /**
     * Fetch the dashboard again, and alongside what its placeholders read
     * for the period on screen: a widget the answer brings shows its title
     * filled from the start.
     *
     * @param {String} [kind] the kind of layout to fetch; without one the
     *   server's default, for a reload that keeps only the widgets
     * @returns {Promise<Object>} the dashboard's `get_view_data`, with
     *   the `placeholders` to put in, unless they could not be read or a
     *   period chosen meanwhile brought its own
     */
    async _fetchDashboard(kind) {
        const change = this._periodChanges;
        const [data, placeholders] = await Promise.all([
            this._requestDashboard(this.dashboardId, kind),
            this._readPlaceholders(this.dashboardConfig),
        ]);
        if (placeholders && change === this._periodChanges) {
            data.placeholders = placeholders;
        }
        return data;
    }

    /**
     * Ask for the dashboard with a kind of layout; without one, the server
     * sends its default.
     *
     * @param {Number} dashboardId
     * @param {String} [kind] "screen" or "print"
     * @returns {Promise<Object>} the dashboard's `get_view_data`
     */
    _requestDashboard(dashboardId, kind) {
        return this.orm.call(
            "mystic.dashboard",
            "get_view_data",
            [[dashboardId]],
            kind ? {layout_kind: kind} : {}
        );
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
            this._loadPeriodId(config);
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
     * The predefined period a stored config names; without one the
     * config falls back to the default preset.
     *
     * @param {Object} config
     */
    _loadPeriodId(config) {
        this.dashboardConfig.periodId = Number(config.periodId) || null;
        if (this.dashboardConfig.period === PREDEFINED_PERIOD && !this.dashboardConfig.periodId) {
            this.dashboardConfig.period = 'this_month';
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
            this._loadPeriodId(defaultConfig);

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
    async onConfigSave(config) {
        // Period/filter changes should use the normal loading UX — stop auto-refresh
        this.state.autoRefreshEnabled = false;
        this._clearRefreshTimer();

        // Validate DateTime objects before saving
        const validCustomStart = config.customStart && config.customStart.isValid ? config.customStart : null;
        const validCustomEnd = config.customEnd && config.customEnd.isValid ? config.customEnd : null;

        const period = {
            period: config.period,
            periodId: config.periodId || null,
            customStart: rawDT(validCustomStart),
            customEnd: rawDT(validCustomEnd),
            filterType: config.filterType,
        };

        // Persist to localStorage (per-user preference)
        // Serialize DateTime objects to strings for localStorage
        try {
            const configToStore = {
                period: config.period,
                periodId: config.periodId || null,
                customStart: validCustomStart ? serializeDateTime(validCustomStart) : null,
                customEnd: validCustomEnd ? serializeDateTime(validCustomEnd) : null,
                filterType: config.filterType,
            };
            const localStorageKey = `dashboard_config_${this.dashboardId}`;
            localStorage.setItem(localStorageKey, JSON.stringify(configToStore));
        } catch (e) {
            console.error('Failed to save dashboard config to localStorage:', e);
            // Continue anyway - the period is still shown, only not remembered
        }

        // Read before the period is set: the widgets fetch their data once it
        // is, and the text would otherwise change after their figures
        const change = ++this._periodChanges;
        const placeholders = await this._readPlaceholders(period);
        // A period chosen meanwhile is the one to show
        if (change === this._periodChanges) {
            this._periodChanges++;
            Object.assign(this.dashboardConfig, period);
            this._showPlaceholders(placeholders);
            this.widgetContext.period = periodParams(this.dashboardConfig);
        }
    }

    /**
     * Download the dashboard as a PDF rendered on the server.
     *
     * Offered while the print layout is edited too: the PDF is rendered from
     * the stored layout, so the gestures still waiting in the debounce are
     * written first.
     */
    async printDashboard() {
        await this._flushLayout();
        this.actionService.doAction({
            type: "ir.actions.act_url",
            url: this._printUrl(),
            target: "download",
        });
    }

    /**
     * @returns {String} the PDF's address for the period on screen, which
     *   only this browser knows
     */
    _printUrl() {
        const query = new URLSearchParams(
            Object.entries(periodParams(this.dashboardConfig)).filter(
                ([, value]) => value
            )
        );
        return `/mystic_dashboard/print_pdf/${this.dashboardId}?${query}`;
    }
}

registry.category("actions").add("mystic_dashboard.dashboard_action", MysticDashboardAction);
