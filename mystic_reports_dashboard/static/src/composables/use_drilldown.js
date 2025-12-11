/** @odoo-module **/

import {useService} from "@web/core/utils/hooks";
import {rpc} from "@web/core/network/rpc";
import {serializeDateTime} from "@web/core/l10n/dates";

/**
 * Composable for drill-down functionality.
 *
 * Provides reusable drill-down logic that works across pivot tables, charts,
 * and any future visualizations. Handles dashboard period config injection,
 * RPC calls, and action execution.
 *
 * @param {Number} widgetId - Widget ID
 * @param {Object} dashboardConfig - Dashboard config (period, customStart, etc.)
 * @returns {Object} - { drilldown } function
 */
export function useDrilldown(widgetId, dashboardConfig) {
    const action = useService("action");

    /**
     * Perform drill-down for any visualization type.
     *
     * @param {String} endpoint - RPC endpoint (/mystic_dashboard/cell_drilldown or chart_drilldown)
     * @param {Object} params - Endpoint-specific params (row_values, x_value, etc.)
     */
    async function drilldown(endpoint, params) {
        // Build RPC params with widget_id
        const rpcParams = {
            widget_id: widgetId,
            ...params,
        };

        // Inject dashboard period config (respects period filters!)
        if (dashboardConfig) {
            rpcParams.dashboard_period = dashboardConfig.period;
            rpcParams.dashboard_filter_type = dashboardConfig.filterType || "datetime";

            if (dashboardConfig.period === "custom") {
                rpcParams.dashboard_custom_start = dashboardConfig.customStart
                    ? serializeDateTime(dashboardConfig.customStart)
                    : null;
                rpcParams.dashboard_custom_end = dashboardConfig.customEnd
                    ? serializeDateTime(dashboardConfig.customEnd)
                    : null;
            }
        }

        try {
            const actionResult = await rpc(endpoint, rpcParams);

            if (actionResult.error) {
                console.error("Drill-down error:", actionResult.error);
            } else {
                await action.doAction(actionResult);
            }
        } catch (error) {
            console.error("Drill-down failed:", error);
        }
    }

    return {drilldown};
}
