/** @odoo-module **/

import {Component, useState} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";
import {FullscreenWrapper} from "../fullscreen_wrapper/fullscreen_wrapper";
import {ChartWidgetView} from "./components/chart_widget_view";
import {StatCardWidgetView} from "./components/stat_card_widget_view";
import {TableWidgetView} from "./components/table_widget_view";

export class DashboardWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardWidget";
    static components = {FullscreenWrapper, ChartWidgetView, StatCardWidgetView, TableWidgetView};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.state = useState({
            hasMismatch: false,
        });
        this.actionService = useService("action");
    }

    get widgetTitle() {
        return this.props.widget.name || 'Untitled Widget';
    }

    onMismatchChange(hasMismatch) {
        this.state.hasMismatch = hasMismatch;
    }

    async onConfigClick() {
        await this.actionService.doAction(
            {
                type: "ir.actions.act_window",
                name: this.props.widget.name || "Configure Widget",
                res_model: "mystic.dashboard.widget",
                res_id: this.props.widget.id,
                views: [[false, "form"]],
                view_mode: "form",
                target: "new",
            },
            {
                onClose: () => {
                    // Reload the current action to refresh the dashboard
                    location.reload();
                },
            }
        );
    }
}
