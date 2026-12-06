/** @odoo-module **/

import {Component} from "@odoo/owl";
import {DashboardWidgetFrame} from "./dashboard_widget_frame";
import {WidgetContent} from "./widget_content";
import {_t} from "@web/core/l10n/translation";
import {widgetKind} from "./widget_kinds";

/**
 * A widget with data on a dashboard, of any kind that gives its `view` (see
 * `widgetKinds`): the dashboard's frame with the kind's own `buttons`,
 * around the widget's content.
 */
export class DashboardWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardWidget";
    static components = {DashboardWidgetFrame, WidgetContent};
    static props = {
        widget: Object,
        // See `WidgetContext`
        widgetContext: Object,
    };

    get kind() {
        return widgetKind(this.props.widget);
    }

    get untitled() {
        return this.kind.untitled || _t("Untitled Widget");
    }

    // Telling a kind apart on the page
    get className() {
        return `o_dashboard_${this.props.widget._kind}_widget`;
    }
}
