/** @odoo-module **/

import {DashboardMultiWidget} from "./dashboard_multi_widget";
import {DashboardPageBreakWidget} from "./dashboard_page_break_widget";
import {DashboardTextWidget} from "./dashboard_text_widget";
import {DashboardWidget} from "./dashboard_widget";
import {_t} from "@web/core/l10n/translation";
import {dataWidgetPreview} from "./preview/data_widget_preview";
import {multiWidgetPreview} from "./preview/multi_widget_preview";
import {registry} from "@web/core/registry";

/**
 * The kinds of widget a dashboard draws, by the `_widget_model` the server
 * sends with each widget (`_dashboard_view_data`). An entry gives:
 * - `component`: what draws the widget in its cell, from its `widget` and
 *   the `dashboardConfig`;
 * - `loadsData`: whether the widget fetches figures of its own once drawn,
 *   which the auto refresh waits for;
 * - `canFitContent(widget)`: whether its box can grow with its content;
 * - `model`, for a kind that loads data or whose form previews it: the
 *   widget's model, which both are asked of;
 * - `preview`, for a kind whose form previews it: `component` (draws the
 *   preview from `widget` and
 *   `data`), `dataType(config)` (the kind of data a configuration asks for,
 *   "chart" loading Chart.js) and `status(config)` ("empty", "partial" or
 *   "complete": whether the configuration is enough to draw).
 */
export const widgetKinds = registry.category("mystic_dashboard_widget_kinds");

widgetKinds
    .add("data", {
        component: DashboardWidget,
        loadsData: true,
        // A table has a height of its own; a chart or a card scales to its box
        canFitContent: (widget) => widget.widget_type === "table",
        model: "mystic.dashboard.widget",
        preview: dataWidgetPreview,
    })
    .add("multi", {
        component: DashboardMultiWidget,
        loadsData: true,
        canFitContent: () => false,
        model: "mystic.dashboard.multi.widget",
        preview: multiWidgetPreview,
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
 * The buttons of the layout editor that add a widget to the dashboard, by
 * the method of `mystic.dashboard` each calls (`action_add_*`, which answers
 * with the action opening the new widget's form): its `label` and `icon`,
 * in the registry's sequence. Not one per kind: one button adds both texts
 * and page breaks.
 */
export const addActions = registry.category("mystic_dashboard_add_actions");

addActions
    .add(
        "action_add_widget",
        {label: _t("Add widget"), icon: "fa-plus"},
        {sequence: 10}
    )
    .add(
        "action_add_static_widget",
        {label: _t("Add static widget"), icon: "fa-code"},
        {sequence: 20}
    )
    .add(
        "action_add_multi_widget",
        {label: _t("Add multi-source widget"), icon: "fa-random"},
        {sequence: 30}
    );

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

/**
 * The kind whose form previews records of a model.
 *
 * @param {String} model
 * @returns {String|undefined} its key in `widgetKinds`
 */
export function previewKindOf(model) {
    const found = widgetKinds.getEntries().find(([, kind]) => kind.preview && kind.model === model);
    return found?.[0];
}
