/** @odoo-module **/

import {registry} from "@web/core/registry";

/**
 * The kinds of widget a dashboard draws, by the `_kind` the server
 * sends with each widget (`_dashboard_view_data`).
 *
 * A kind with data of its own gives:
 * - `view`: the component drawing the widget's content, from its `widget`,
 *   its `data` (the model's `get_widget_data`) and its `widgetContext` (see
 *   `WidgetContext`). `WidgetContent` reads the data and draws the view,
 *   wherever the widget is shown: the dashboard and a print in the common
 *   frame, the widget form's preview without one. Loading and errors are
 *   drawn in its place; any other answer is the view's to draw, data of no
 *   records included: a message, an empty figure or a zero, as fits the kind;
 * - `untitled`, optional: what a widget with neither a title nor a name is
 *   called;
 * - `buttons`, optional: a component of the kind's own buttons in the frame,
 *   from the `widget` and its `widgetContext`;
 * - `model` and `preview`, for a kind whose form previews it: the model the
 *   form edits, by which the form finds its kind, and `status(config)`
 *   ("empty", "partial" or "complete": whether the configuration is enough
 *   to draw).
 *
 * A kind without data draws its whole cell itself: it gives `component`
 * instead (from the `widget` and its `widgetContext`).
 *
 * Either may give:
 * - `canFitContent(widget)`: whether its box can grow with its content; it
 *   does not by default;
 * - `add`: its button in the layout editor, which opens the form of a new
 *   widget of the kind: a `label`, an `icon` and a `sequence` among the
 *   buttons. Without it the editor adds no widget of the kind. The button is
 *   `o_dashboard_action_add_<kind>` on the page.
 */
export const widgetKinds = registry.category("mystic_dashboard_widget_kinds");

/**
 * The layout editor's buttons adding a widget, in their order.
 *
 * @returns {Object[]} each a kind's `add`, with its `kind`
 */
export function addButtons() {
    return widgetKinds
        .getEntries()
        .filter(([, entry]) => entry.add)
        .map(([kind, entry]) => ({kind, ...entry.add}))
        .sort((a, b) => a.sequence - b.sequence);
}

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
