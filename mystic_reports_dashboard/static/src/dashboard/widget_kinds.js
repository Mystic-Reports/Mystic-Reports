/** @odoo-module **/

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
 * - `buttons`, optional: a component of the kind's own buttons in the frame,
 *   from the `widget` and the `dashboardConfig`;
 * - `model` and `preview`, for a kind whose form previews it: the model the
 *   form edits, by which the form finds its kind, and `dataType(config)` (the
 *   kind of data a configuration asks for, "chart" loading Chart.js),
 *   `status(config)` ("empty", "partial" or "complete": whether the
 *   configuration is enough to draw).
 *
 * A kind without data draws its whole cell itself: it gives `component`
 * instead (from the `widget` and the `dashboardConfig`).
 *
 * Either may give `canFitContent(widget)`: whether its box can grow with
 * its content; it does not by default.
 */
export const widgetKinds = registry.category("mystic_dashboard_widget_kinds");

/**
 * The buttons of the layout editor that add a widget to the dashboard: the
 * `model` of the widget each makes, its `label` and its `icon`, in the
 * registry's sequence. The key names the button on the page
 * (`o_dashboard_action_add_<key>`).
 */
export const addActions = registry.category("mystic_dashboard_add_actions");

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
 * Whether a widget fetches figures of its own once drawn.
 *
 * @param {Object} widget as the dashboard view receives it
 * @returns {Boolean}
 */
export function loadsData(widget) {
    return Boolean(widgetKind(widget).view);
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
