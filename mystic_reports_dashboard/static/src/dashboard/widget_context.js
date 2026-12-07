/** @odoo-module **/

/**
 * What shows widgets (the dashboard's page, the print page, a widget form's
 * preview) gives each one its widget context: one object, as its
 * `widgetContext` prop, of what the widget may know of where it is drawn. A
 * widget asks nothing else of where it is.
 *
 * Not Odoo's context, and never sent as one: only its period goes to the
 * server, as the `period` argument of the widget's methods (`requestPeriod`).
 *
 * A widget's data is its own to read, of its model. Where they are at hand
 * already, the widget comes with them, as its `_data`: what `dashboard_data`
 * would answer.
 *
 * It is made by `makeWidgetContext`. One whose members change is kept as
 * reactive state (`useState(makeWidgetContext({...}))`), so a widget
 * reading it is drawn again when it changes. Read it through the props,
 * where it is read: a member kept in a variable is not followed.
 *
 * @typedef {Object} WidgetContext
 * @property {Object|null} period the period the widgets are drawn for, as
 *   the server takes it (the `period` their model's methods take); null for
 *   each widget's own. Replaced, never changed in place.
 * @property {Number} [refreshKey] changed to have the widgets read their
 *   data again, the data on screen staying until the new is in (but for a
 *   widget that was changed meanwhile, see `useWidgetData`)
 * @property {Object|null} [placeholders] the placeholders' text for each
 *   widget's title, note and text, by the widget's key (`widgetKey`)
 * @property {Function} [loadStarted] `loadStarted(key)`: a widget began
 *   reading its data
 * @property {Function} [loadEnded] `loadEnded(key)`: it has its answer
 * @property {Function} [edit] `edit(widget)`: open the widget's form, where
 *   there is a way to; the frame of a widget the user may change (its
 *   `can_edit`) then has the button
 * @property {Function} [copy] `copy(widget)`: copy the widget elsewhere,
 *   where the user may; a widget's frame then has the button
 */

// What a widget context has of what it says nothing of
const DEFAULTS = {
    period: null,
    refreshKey: 0,
    placeholders: null,
    loadStarted: undefined,
    loadEnded: undefined,
    edit: undefined,
    copy: undefined,
};

/**
 * A widget context of these members; the others are as in `DEFAULTS`.
 *
 * @param {Object} [members] those of `WidgetContext` it gives
 * @returns {WidgetContext}
 */
export function makeWidgetContext(members = {}) {
    const unknown = Object.keys(members).filter((name) => !(name in DEFAULTS));
    if (unknown.length) {
        throw new Error(`A widget context has no ${unknown.join(", ")}`);
    }
    return {...DEFAULTS, ...members};
}

/**
 * The key a widget's data, its print snapshot's and its placeholders' text
 * go by.
 *
 * @param {Object} widget as it is given to be drawn
 * @returns {String}
 */
export function widgetKey(widget) {
    return `${widget._kind}_${widget.id}`;
}

/**
 * The period of a widget context, to send to the server as the `period`
 * argument of a widget's method.
 *
 * @param {WidgetContext} [widgetContext]
 * @returns {Object|null} a copy, free of the widget context's reactivity
 */
export function requestPeriod(widgetContext) {
    return widgetContext?.period ? {...widgetContext.period} : null;
}
