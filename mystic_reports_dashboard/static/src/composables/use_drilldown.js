/** @odoo-module **/

import {_t} from "@web/core/l10n/translation";
import {periodParams} from "../dashboard/periods";
import {rpc} from "@web/core/network/rpc";
import {useService} from "@web/core/utils/hooks";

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
    const notification = useService("notification");

    /**
     * Perform drill-down for any visualization type.
     *
     * @param {String} endpoint - RPC endpoint (/mystic_dashboard/cell_drilldown or chart_drilldown)
     * @param {Object} params - Endpoint-specific params (row_values, x_value, etc.)
     */
    async function drilldown(endpoint, params) {
        // Without a saved widget id there is nothing to drill into (e.g. the
        // dashboard builder preview renders an unsaved widget config).
        if (!widgetId) {
            notification.add(_t("Save the widget to enable drill-down."), {
                type: "info",
            });
            return;
        }

        // Build RPC params with widget_id
        // The drill-down counts what the widget showed: same period
        const rpcParams = {
            widget_id: widgetId,
            ...params,
            period: periodParams(dashboardConfig),
        };

        // Show loading notification
        const closeNotification = notification.add(_t("Loading data..."), {
            type: "info",
            sticky: false,
        });

        try {
            const actionResult = await rpc(endpoint, rpcParams);

            if (actionResult.error) {
                notification.add(_t("Unable to load data: %s", actionResult.error), {
                    type: "danger",
                });
            } else {
                await action.doAction(actionResult);
            }
        } catch (error) {
            notification.add(_t("Failed to load data"), {
                type: "danger",
            });
            console.error("Data loading failed:", error);
        } finally {
            closeNotification();
        }
    }

    return {drilldown};
}
