/** @odoo-module **/

import {isSilentAutoRefresh, snapshotDashboardConfig} from "./dashboard_load_utils";
import {onWillUnmount, useComponent, useEffect, useState} from "@odoo/owl";
import {rpc} from "@web/core/network/rpc";
import {serializeDateTime} from "@web/core/l10n/dates";

export function useMultiWidgetData(widgetId) {
    const component = useComponent();
    const state = useState({
        data: null,
        loading: true,
        error: null,
    });

    // Track request cancellation to prevent stale updates
    let currentRequestId = 0;
    let prevConfig = null;

    function getLoaderKey() {
        const model = component.props.widget?._widget_model || "multi";
        return `${model}_${widgetId}`;
    }

    async function loadData({silent = false} = {}) {
        // A page printed from a snapshot carries its data already: every
        // widget of one document then shows the same moment, and the printer
        // waits for nothing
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
            const params = {widget_id: widgetId};

            // Apply dashboard period filtering if configured
            if (config) {
                params.dashboard_period = config.period;
                params.dashboard_filter_type = config.filterType || 'datetime';

                if (config.period === 'custom') {
                    params.dashboard_custom_start = config.customStart ? serializeDateTime(config.customStart) : null;
                    params.dashboard_custom_end = config.customEnd ? serializeDateTime(config.customEnd) : null;
                }
            }

            const data = await rpc('/mystic_dashboard/multi_widget_data', params);

            // Only update if this is still the latest request
            if (requestId !== currentRequestId) {
                return;
            }

            if (data.error) {
                console.error('[MultiWidget] Error loading data:', data.error);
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
