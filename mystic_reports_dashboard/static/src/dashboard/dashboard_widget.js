/** @odoo-module **/

import {Component} from "@odoo/owl";
import {DashboardWidgetFrame} from "./dashboard_widget_frame";
import {DataStateWrapper} from "./components/data_state_wrapper";
import {_t} from "@web/core/l10n/translation";
import {registry} from "@web/core/registry";
import {useWidgetData} from "./hooks/use_widget_data";

/**
 * A widget with data on a dashboard, of any kind that gives its `view` (see
 * `widgetKinds`): the common frame with the kind's own `buttons`, the data
 * read for the dashboard period, and the view drawing it once it is there.
 */
export class DashboardWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardWidget";
    static components = {DashboardWidgetFrame, DataStateWrapper};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }

    // Looked up, not imported: the registry's file imports this component.
    // A kind no module registered is drawn as a data widget, in which the
    // data hook's answer says the kind is unknown
    get kind() {
        const kinds = registry.category("mystic_dashboard_widget_kinds");
        return kinds.get(this.props.widget._kind, kinds.get("data"));
    }

    get untitled() {
        return this.kind.untitled || _t("Untitled Widget");
    }

    // Telling a kind apart on the page
    get className() {
        return `o_dashboard_${this.props.widget._kind}_widget`;
    }
}
