/** @odoo-module **/

import {Component} from "@odoo/owl";
import {DashboardWidgetFrame} from "./dashboard_widget_frame";
import {DataStateWrapper} from "./components/data_state_wrapper";
import {_t} from "@web/core/l10n/translation";
import {registry} from "@web/core/registry";
import {useWidgetData} from "./hooks/use_widget_data";

/**
 * A widget with data on a dashboard, for a kind that gives only its `view`
 * (see `widgetKinds`): the common frame, the data read for the dashboard
 * period, and the view drawing it once it is there.
 */
export class DashboardDataWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardDataWidget";
    static components = {DashboardWidgetFrame, DataStateWrapper};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);
    }

    // Looked up, not imported: the registry's file imports this component
    get kind() {
        return registry
            .category("mystic_dashboard_widget_kinds")
            .get(this.props.widget._kind);
    }

    get untitled() {
        return this.kind.untitled || _t("Untitled Widget");
    }

    // Telling a kind apart on the page
    get className() {
        return `o_dashboard_${this.props.widget._kind}_widget`;
    }
}
