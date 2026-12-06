/** @odoo-module **/

import {widgetKey} from "./widget_context";

const PLACEHOLDER = /\{(\w+)\}/g;

/**
 * Fill the `{name}` placeholders of a plain text, such as a widget's title;
 * a name without a value stays as typed.
 *
 * @param {String} text
 * @param {Object|undefined} values text by placeholder name
 * @returns {String}
 */
export function fillText(text, values) {
    if (!text || !values) {
        return text || "";
    }
    return text.replace(PLACEHOLDER, (token, name) =>
        Object.hasOwn(values, name) ? values[name] : token
    );
}

/**
 * Fill the `{name}` placeholders of a text widget or a note. Only the text
 * between tags changes, so a value is never read as markup and links keep
 * their addresses; a name without a value stays as typed.
 *
 * @param {String} html sanitized by the server
 * @param {Object|undefined} values text by placeholder name, the server's
 *   for the period shown; until they are in, the text stays as typed
 * @returns {String}
 */
export function fillPlaceholders(html, values) {
    if (!html || !values || !html.includes("{")) {
        return html || "";
    }
    const template = document.createElement("template");
    template.innerHTML = html;
    const walker = document.createTreeWalker(template.content, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        node.data = fillText(node.data, values);
    }
    return template.innerHTML;
}

/**
 * The placeholders' text for a widget's title, note or content on its
 * dashboard: the period of its figures, under the key its data go by.
 *
 * @param {Object} widget as the dashboard view receives it
 * @param {Object} [widgetContext] where the widget is drawn (see `WidgetContext`)
 * @returns {Object|undefined} text by placeholder name
 */
export function widgetPlaceholders(widget, widgetContext) {
    return widgetContext?.placeholders?.[widgetKey(widget)];
}
