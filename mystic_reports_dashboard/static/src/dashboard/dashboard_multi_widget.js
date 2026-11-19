/** @odoo-module **/

import {Component, markup, useRef} from "@odoo/owl";
import {fillPlaceholders, fillText} from "./placeholders";
import {CopyToDashboardDialog} from "./copy_to_dashboard_dialog";
import {MultiChartWidgetView} from "./components/multi_chart_widget_view";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";
import {_t} from "@web/core/l10n/translation";
import {useService} from "@web/core/utils/hooks";

export class DashboardMultiWidget extends Component {

    // The note is an Html field: sanitised by the server, trusted here. Its
    // sources follow the dashboard period, and so do its placeholders.
    get noteMarkup() {
        return markup(
            fillPlaceholders(
                this.props.widget.note,
                this.props.dashboardConfig.placeholders?.dashboard
            )
        );
    }
    static template = "mystic_reports_dashboard.DashboardMultiWidget";
    static components = {ToggleFullscreenButton, MultiChartWidgetView};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.widgetRef = useRef("widgetRoot");
        this.actionService = useService("action");
        this.dialog = useService("dialog");
    }

    onCopyClick() {
        this.dialog.add(CopyToDashboardDialog, {
            itemId: this.props.widget.item_id,
            name: this.props.widget.name || "",
            dashboardId: this.props.dashboardConfig.dashboardId,
        });
    }

    get widgetTitle() {
        const {title, name} = this.props.widget;
        const placeholders = this.props.dashboardConfig.placeholders?.dashboard;
        return fillText(title, placeholders) || name || _t("Untitled Multi-Widget");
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
