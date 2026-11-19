/** @odoo-module **/

import {Component, markup, useRef} from "@odoo/owl";
import {fillPlaceholders, fillText, widgetPlaceholders} from "./placeholders";
import {CopyToDashboardDialog} from "./copy_to_dashboard_dialog";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";
import {useService} from "@web/core/utils/hooks";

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
 * buttons to edit, copy and enlarge it, and its note under the content.
 *
 * The content is the default slot; `afterEdit` and `afterCopy` take a kind's
 * own buttons, at their place in the row.
 */
export class DashboardWidgetFrame extends Component {
    static template = "mystic_reports_dashboard.DashboardWidgetFrame";
    static components = {ToggleFullscreenButton};
    static props = {
        widget: Object,
        dashboardConfig: Object,
        // The title of a widget with neither a title nor a name
        untitled: String,
        // Telling a kind apart on the page
        className: {type: String, optional: true},
        slots: Object,
    };

    setup() {
        this.widgetRef = useRef("widgetRoot");
        this.actionService = useService("action");
        this.dialog = useService("dialog");
    }

    get placeholders() {
        return widgetPlaceholders(this.props.widget, this.props.dashboardConfig);
    }

    get title() {
        return widgetTitle(this.props.widget, this.placeholders, this.props.untitled);
    }

    // The note is an Html field: sanitised by the server, trusted here
    get noteMarkup() {
        return markup(fillPlaceholders(this.props.widget.note, this.placeholders));
    }

    /** Open the widget's form, through its item: whatever model it is of. */
    async onEditClick() {
        await this.actionService.doActionButton({
            type: "object",
            name: "action_open_widget",
            resModel: "mystic.dashboard.item",
            resId: this.props.widget.item_id,
            onClose: () => {
                // Reload the current action to refresh the dashboard
                location.reload();
            },
        });
    }

    onCopyClick() {
        this.dialog.add(CopyToDashboardDialog, {
            itemId: this.props.widget.item_id,
            name: this.props.widget.name || "",
            dashboardId: this.props.dashboardConfig.dashboardId,
        });
    }
}
