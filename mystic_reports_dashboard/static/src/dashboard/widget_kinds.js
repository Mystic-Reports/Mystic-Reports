/** @odoo-module **/

import {ChartWidget} from "./components/chart_widget";
import {DashboardDataWidget} from "./dashboard_data_widget";
import {DashboardPageBreakWidget} from "./dashboard_page_break_widget";
import {DashboardTextWidget} from "./dashboard_text_widget";
import {DashboardWidget} from "./dashboard_widget";
import {_t} from "@web/core/l10n/translation";
import {dataWidgetPreview} from "./preview/data_widget_preview";
import {multiWidgetPreview} from "./preview/multi_widget_preview";
import {registry} from "@web/core/registry";

/**
 * The kinds of widget a dashboard draws, by the `_kind` the server
 * sends with each widget (`_dashboard_view_data`).
 *
 * A kind with data of its own gives:
 * - `view`: the component drawing the widget's content, from its `widget`,
 *   its `data` (the model's `get_widget_data`) and the `dashboardConfig`.
 *   The dashboard reads the data and puts the view in the common frame; the
 *   widget form's preview draws the same view;
 * - `untitled`, optional: what a widget with neither a title nor a name is
 *   called;
 * - `model` and `preview`, for a kind whose form previews it: the model the
 *   form edits, by which the form finds its kind, and `dataType(config)` (the
 *   kind of data a configuration asks for, "chart" loading Chart.js),
 *   `status(config)` ("empty", "partial" or "complete": whether the
 *   configuration is enough to draw) and, to draw the preview with another
 *   component than the view, `component`.
 *
 * A kind drawing its whole cell itself gives `component` instead of `view`
 * (from the `widget` and the `dashboardConfig`), and `loadsData` when it
 * fetches figures of its own once drawn, which the auto refresh waits for.
 *
 * Either may give `canFitContent(widget)`: whether its box can grow with
 * its content; it does not by default.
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
        view: ChartWidget,
        untitled: _t("Untitled Multi-Widget"),
        model: "mystic.dashboard.multi.widget",
        preview: multiWidgetPreview,
    })
    .add("text", {
        component: DashboardTextWidget,
        canFitContent: () => true,
    })
    .add("page_break", {
        component: DashboardPageBreakWidget,
    });

/**
 * The buttons of the layout editor that add a widget to the dashboard: the
 * `model` of the widget each makes, its `label` and its `icon`, in the
 * registry's sequence. The key names the button on the page
 * (`o_dashboard_action_add_<key>`). Not one per kind: one button adds both
 * texts and page breaks.
 */
export const addActions = registry.category("mystic_dashboard_add_actions");

addActions
    .add(
        "widget",
        {model: "mystic.dashboard.widget", label: _t("Add widget"), icon: "fa-plus"},
        {sequence: 10}
    )
    .add(
        "static_widget",
        {
            model: "mystic.dashboard.static.widget",
            label: _t("Add static widget"),
            icon: "fa-code",
        },
        {sequence: 20}
    )
    .add(
        "multi_widget",
        {
            model: "mystic.dashboard.multi.widget",
            label: _t("Add multi-source widget"),
            icon: "fa-random",
        },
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
    return widgetKinds.get(widget._kind, widgetKinds.get("data"));
}

/**
 * Whether a widget's box can grow with its content.
 *
 * @param {Object} widget as the dashboard view receives it
 * @returns {Boolean}
 */
export function canFitContent(widget) {
    return Boolean(widgetKind(widget).canFitContent?.(widget));
}

/**
 * @param {Object} widget as the dashboard view receives it
 * @returns {Function} the component drawing it in its cell
 */
export function widgetComponent(widget) {
    return widgetKind(widget).component || DashboardDataWidget;
}

/**
 * Whether a widget fetches figures of its own once drawn.
 *
 * @param {Object} widget as the dashboard view receives it
 * @returns {Boolean}
 */
export function loadsData(widget) {
    const kind = widgetKind(widget);
    return Boolean(kind.view || kind.loadsData);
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
