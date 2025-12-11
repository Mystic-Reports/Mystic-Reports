/** @odoo-module **/

import {Component, useRef} from "@odoo/owl";
import {_t} from "@web/core/l10n/translation";
import {useService} from "@web/core/utils/hooks";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";
import {MultiChartWidgetView} from "./components/multi_chart_widget_view";

export class DashboardMultiWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardMultiWidget";
    static components = {ToggleFullscreenButton, MultiChartWidgetView};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.widgetRef = useRef("widgetRoot");
        this.actionService = useService("action");
    }

    get widgetTitle() {
        return this.props.widget.name || _t('Untitled Multi-Widget');
    }

    async onConfigClick() {
        await this.actionService.doAction(
            {
                type: "ir.actions.act_window",
                name: this.props.widget.name || _t("Configure Multi-Source Widget"),
                res_model: "mystic.dashboard.multi.widget",
                res_id: this.props.widget.id,
                views: [[false, "form"]],
                view_mode: "form",
                target: "new",
            },
            {
                onClose: () => {
                    location.reload();
                },
            }
        );
    }
}
