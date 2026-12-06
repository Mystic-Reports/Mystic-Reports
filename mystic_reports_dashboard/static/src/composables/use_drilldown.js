/** @odoo-module **/

import {_t} from "@web/core/l10n/translation";
import {requestPeriod} from "../dashboard/widget_context";
import {useComponent} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";

/**
 * Opening the records behind a widget: what was clicked on it, or all it is
 * drawn from. The widget's model answers with the action, for the period of
 * its widget context. For a component given the `widget` and its
 * `widgetContext` as props.
 *
 * @returns {Object} - { drilldown, openDataset }
 */
export function useDrilldown() {
    const component = useComponent();
    const action = useService("action");
    const notification = useService("notification");
    const orm = useService("orm");

    async function open(method, args) {
        const {widget, widgetContext} = component.props;
        // An unsaved widget, as a form's preview draws, has nothing to ask
        if (!widget.id) {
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
            const actionResult = await orm.call(
                widget._model,
                method,
                [[widget.id], ...args],
                {period: requestPeriod(widgetContext)}
            );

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
