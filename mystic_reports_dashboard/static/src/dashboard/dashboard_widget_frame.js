/** @odoo-module **/

import {Component, markup, useRef} from "@odoo/owl";
import {fillPlaceholders, fillText, widgetPlaceholders} from "./placeholders";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";

/**
 * A widget's title as the dashboard shows it: its title with the
 * placeholders filled, else its name.
 *
 * @param {Object} widget as the dashboard view receives it
 * @param {Object} [placeholders] the placeholders' text
 * @param {String} untitled what a widget without either is called
 * @returns {String}
 */
export function widgetTitle(widget, placeholders, untitled) {
    return fillText(widget.title, placeholders) || widget.name || untitled;
}

/**
 * What a widget with figures is drawn in on a dashboard: its title, the
 * buttons to enlarge it, to edit it (a widget the user may change, where
 * its widget context has a way to) and to copy it (where its widget context
 * lets the user), and its note under the content.
 *
 * The content is the default slot; `afterEdit` takes a kind's own buttons.
 */
export class DashboardWidgetFrame extends Component {
    static template = "mystic_reports_dashboard.DashboardWidgetFrame";
    static components = {ToggleFullscreenButton};
    static props = {
        widget: Object,
        // See `WidgetContext`
        widgetContext: Object,
        // The title of a widget with neither a title nor a name
        untitled: String,
        // Telling a kind apart on the page
        className: {type: String, optional: true},
        slots: Object,
    };

    setup() {
        this.widgetRef = useRef("widgetRoot");
    }

    get placeholders() {
        return widgetPlaceholders(this.props.widget, this.props.widgetContext);
    }

    get title() {
        return widgetTitle(this.props.widget, this.placeholders, this.props.untitled);
    }

    // The note is an Html field: sanitised by the server, trusted here
    get noteMarkup() {
        return markup(fillPlaceholders(this.props.widget.note, this.placeholders));
    }
}
