/** @odoo-module **/

import {onWillUnmount, useComponent, useEffect, useState} from "@odoo/owl";
import {rpc} from "@web/core/network/rpc";
import {serializeDateTime} from "@web/core/l10n/dates";

/**
 * Hook for fetching map widget data with dashboard period context
 * and optional viewport-based spatial filtering.
 *
 * @param {Number} widgetId - Map widget ID
 * @returns {Object} {state, reload}
 */
export function useMapWidgetData(widgetId) {
    const component = useComponent();
    const state = useState({
        mapConfig: null,
        markers: [],
        totalCount: 0,
        useGeoField: false,
        displayFieldLabels: {},
        loading: true,
        error: null,
    });

    // Track request cancellation to prevent stale updates
    let currentRequestId = 0;

    /**
     * Fetch map data, optionally with viewport bbox for spatial filtering.
     * @param {Array|null} viewportBbox - [minLon, minLat, maxLon, maxLat] or null
     */
    async function loadData(viewportBbox = null) {
        const requestId = ++currentRequestId;
        state.loading = true;
        state.error = null;

        try {
            const config = component.props.dashboardConfig;
            const params = {widget_id: widgetId};

            if (config) {
                params.dashboard_period = config.period;
                params.dashboard_filter_type = config.filterType || "datetime";

                if (config.period === "custom") {
                    params.dashboard_custom_start = config.customStart
                        ? serializeDateTime(config.customStart)
                        : null;
                    params.dashboard_custom_end = config.customEnd
                        ? serializeDateTime(config.customEnd)
                        : null;
                }
            }

            if (viewportBbox) {
                params.viewport_bbox = viewportBbox;
            }

            const data = await rpc("/mystic_dashboard/map_widget_data", params);

            // Only update if this is still the latest request
            if (requestId !== currentRequestId) {
                return;
            }

            if (data.error) {
                state.error = data.error;
                state.mapConfig = null;
                state.markers = [];
                state.totalCount = 0;
                state.useGeoField = false;
                state.displayFieldLabels = {};
            } else {
                state.mapConfig = data.mapConfig;
                state.markers = data.markers || [];
                state.totalCount = data.totalCount || 0;
                state.useGeoField = data.useGeoField || false;
                state.displayFieldLabels = data.displayFieldLabels || {};
                state.error = null;
            }
        } catch (error) {
            // Only update if this is still the latest request
            if (requestId !== currentRequestId) {
                return;
            }
            state.error = `Failed to load map data: ${error.message}`;
            state.mapConfig = null;
            state.markers = [];
            state.totalCount = 0;
            state.useGeoField = false;
            state.displayFieldLabels = {};
        } finally {
            // Only update if this is still the latest request
            if (requestId === currentRequestId) {
                state.loading = false;
            }
        }
    }

    // Load data on mount AND when dashboard config changes
    useEffect(
        () => {
            loadData();
        },
        () => [
            component.props.dashboardConfig?.period,
            component.props.dashboardConfig?.customStart,
            component.props.dashboardConfig?.customEnd,
            component.props.dashboardConfig?.filterType,
        ],
    );

    // Cancel in-flight requests when component unmounts
    onWillUnmount(() => {
        // Increment to invalidate any pending requests
        currentRequestId++;
    });

    return {state, reload: loadData};
}
