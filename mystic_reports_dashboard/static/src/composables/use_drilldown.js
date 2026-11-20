/** @odoo-module **/

import {_t} from "@web/core/l10n/translation";
import {periodParams} from "../dashboard/periods";
import {useService} from "@web/core/utils/hooks";

/**
 * Opening the records behind a widget: what was clicked on it, or all it is
 * drawn from. The widget's model answers with the action, for the dashboard
 * period the widget is shown for.
 *
 * @param {String} model - The widget's model
 * @param {Number} widgetId - Widget ID; none for an unsaved widget's preview
 * @param {Object} dashboardConfig - Dashboard config (period, customStart, etc.)
 * @returns {Object} - { drilldown, openDataset }
 */
export function useDrilldown(model, widgetId, dashboardConfig) {
    const action = useService("action");
    const notification = useService("notification");
    const orm = useService("orm");

    async function open(method, args) {
        // An unsaved widget has nothing to ask
        if (!widgetId) {
            notification.add(_t("Save the widget to enable drill-down."), {
                type: "info",
            });
            return;
        }

        const closeNotification = notification.add(_t("Loading data..."), {
            type: "info",
            sticky: false,
        });

        try {
            // The records counted are those the widget showed: same period
            const actionResult = await orm.call(model, method, [[widgetId], ...args], {
                period: periodParams(dashboardConfig),
            });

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

    return {
        // What was clicked, as the widget's kind names it
        // (`_dashboard_drilldown_action`)
        drilldown: (target) => open("dashboard_drilldown", [target]),
        // Every record the widget is drawn from: a data widget's alone
        openDataset: () => open("dashboard_dataset", []),
    };
}
