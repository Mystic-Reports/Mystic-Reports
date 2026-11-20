/** @odoo-module **/

import {isSilentAutoRefresh, snapshotDashboardConfig} from "./dashboard_load_utils";
import {onWillUnmount, useComponent, useEffect, useState} from "@odoo/owl";
import {periodParams} from "../periods";
import {registry} from "@web/core/registry";

/**
 * The model a widget's data and drill-downs are asked of: its kind's, as the
 * kinds registry names it. Looked up, not imported: the registry's file
 * imports the components that use this.
 *
 * @param {Object} widget as the dashboard view receives it
 * @returns {String|undefined}
 */
export function widgetModel(widget) {
    return registry
        .category("mystic_dashboard_widget_kinds")
        .get(widget?._widget_model || "data", {}).model;
}

export function useWidgetData(widgetId) {
    const component = useComponent();
    // Not `useService`: its calls never answer once the component is gone,
    // and a load must always be counted as over
    const orm = component.env.services.orm;
    const state = useState({
        data: null,
        loading: true,
        error: null,
    });

    // Track request cancellation to prevent stale updates
    let currentRequestId = 0;
    let prevConfig = null;

    // The kind of widget, "data" or "multi": with the widget's id it makes
    // the loader key
    function getKind() {
        return component.props.widget?._widget_model || "data";
    }

    function getLoaderKey() {
        return `${getKind()}_${widgetId}`;
    }

    async function loadData({silent = false} = {}) {
        // The print page embeds every widget's data: nothing to fetch
        const printed = component.props.dashboardConfig?.snapshot;
        if (printed && printed[getLoaderKey()] !== undefined) {
            state.data = printed[getLoaderKey()];
            state.loading = false;
            return;
        }
        const requestId = ++currentRequestId;
        const config = component.props.dashboardConfig;
        const loaderKey = getLoaderKey();
        config?.registerWidgetLoad?.(loaderKey);

        // Show skeleton on initial load and period/filter changes;
        // keep existing data visible during auto-refresh.
        if (!silent || state.data === null) {
            state.loading = true;
        }
        state.error = null;

        try {
            const model = widgetModel(component.props.widget);
            const data = model
                ? await orm.call(model, "dashboard_data", [[widgetId]], {
                      period: periodParams(config),
                  })
                : {error: "Unknown widget kind"};

            // Only update if this is still the latest request
            if (requestId !== currentRequestId) {
                return;
            }

            if (data.error) {
                state.error = data.error;
                state.data = null;
            } else {
                state.data = data;
                state.error = null;
            }
        } catch (error) {
            // Only update if this is still the latest request
            if (requestId !== currentRequestId) {
                return;
            }
            state.error = `Failed to load data: ${error.message}`;
            state.data = null;
        } finally {
            // Only update if this is still the latest request
            if (requestId === currentRequestId) {
                state.loading = false;
            }
            config?.unregisterWidgetLoad?.(loaderKey);
        }
    }

    // Load data on mount AND when dashboard config / refresh key changes
    useEffect(
        () => {
            const config = component.props.dashboardConfig;
            const silent = isSilentAutoRefresh(prevConfig, config);
            prevConfig = snapshotDashboardConfig(config);
            loadData({silent});
        },
        () => [
            component.props.dashboardConfig?.period,
            component.props.dashboardConfig?.periodId,
            component.props.dashboardConfig?.customStart,
            component.props.dashboardConfig?.customEnd,
            component.props.dashboardConfig?.filterType,
            component.props.dashboardConfig?.refreshKey,
        ],
    );

    // Cancel in-flight requests when component unmounts:
    // bumping the id invalidates any pending response
    onWillUnmount(() => {
        currentRequestId++;
    });

    return state;
}
