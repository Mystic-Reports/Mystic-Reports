/** @odoo-module **/

import {onWillUnmount, useComponent, useEffect, useState} from "@odoo/owl";
import {rpc} from "@web/core/network/rpc";
import {serializeDateTime} from "@web/core/l10n/dates";
import { getDateFromValue } from '../../utils/pie_outlabels';

export function useWidgetData(widgetId) {
    const component = useComponent();
    const state = useState({
        data: null,
        loading: true,
        error: null,
    });

    // Track request cancellation to prevent stale updates
    let currentRequestId = 0;

    async function loadData() {
        const requestId = ++currentRequestId;
        state.loading = true;
        state.error = null;

        try {
            const config = component.props.dashboardConfig;
            const params = {widget_id: widgetId};
            if (config) {
                params.dashboard_period = config.period;
                params.dashboard_filter_type = config.filterType || 'datetime';

                if (config.period === 'custom') {
                    params.dashboard_custom_start = config.customStart ? serializeDateTime(config.customStart) : null;
                    params.dashboard_custom_end = config.customEnd ? serializeDateTime(config.customEnd) : null;
                }

                if (config.period === 'last_from_period' || config.period === 'last_from_days') {
                    params.dashboard_custom_start = getDateFromValue(config.customStart);
                    params.dashboard_custom_end = getDateFromValue(config.customEnd);
                    params.dashboard_filter_type = 'date';
                    params.dashboard_period = 'custom';
                }
            }
            const data = await rpc('/mystic_dashboard/widget_data', params);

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
        }
    }

    // Load data on mount AND when dashboard config changes
    // Removed buggy conditional - always trigger on dependency change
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
        currentRequestId++; // Increment to invalidate any pending requests
    });

    return state;
}
