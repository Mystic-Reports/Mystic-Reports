/** @odoo-module **/

import {DashboardMultiWidget} from "./dashboard_multi_widget";
import {DashboardPageBreakWidget} from "./dashboard_page_break_widget";
import {DashboardTextWidget} from "./dashboard_text_widget";
import {DashboardWidget} from "./dashboard_widget";
import {registry} from "@web/core/registry";

/**
 * The kinds of widget a dashboard draws, by the `_widget_model` the server
 * sends with each widget (`_dashboard_view_data`). An entry gives:
 * - `component`: what draws the widget in its cell, from its `widget` and
 *   the `dashboardConfig`;
 * - `loadsData`: whether the widget fetches figures of its own once drawn,
 *   which the auto refresh waits for;
 * - `canFitContent(widget)`: whether its box can grow with its content.
 */
export const widgetKinds = registry.category("mystic_dashboard_widget_kinds");

widgetKinds
    .add("data", {
        component: DashboardWidget,
        loadsData: true,
        // A table has a height of its own; a chart or a card scales to its box
        canFitContent: (widget) => widget.widget_type === "table",
    })
    .add("multi", {
        component: DashboardMultiWidget,
        loadsData: true,
        canFitContent: () => false,
    })
    .add("text", {
        component: DashboardTextWidget,
        loadsData: false,
        canFitContent: () => true,
    })
    .add("page_break", {
        component: DashboardPageBreakWidget,
        loadsData: false,
        canFitContent: () => false,
    });

/**
 * The kind of a widget as the dashboard view receives it. One of a kind no
 * module registered is drawn as a data widget, whose request for its figures
 * is then answered that the kind is unknown.
 *
 * @param {Object} widget
 * @returns {Object} its entry in `widgetKinds`
 */
export function widgetKind(widget) {
    return widgetKinds.get(widget._widget_model, widgetKinds.get("data"));
}

/**
 * Whether a widget's box can grow with its content.
 *
 * @param {Object} widget as the dashboard view receives it
 * @returns {Boolean}
 */
export function canFitContent(widget) {
    return widgetKind(widget).canFitContent(widget);
}
