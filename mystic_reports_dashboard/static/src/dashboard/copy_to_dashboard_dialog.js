/** @odoo-module **/

import {Component, onWillStart, useState} from "@odoo/owl";
import {Dialog} from "@web/core/dialog/dialog";
import {_t} from "@web/core/l10n/translation";
import {editableDashboards} from "../components/dashboard_picker/dashboard_picker";
import {useService} from "@web/core/utils/hooks";

/**
 * Asks for another dashboard the user may edit and a name, and copies a
 * widget there. The dashboard it is copied from stays on screen; a
 * notification offers to open the other.
 */
export class CopyToDashboardDialog extends Component {
    static template = "mystic_reports_dashboard.CopyToDashboardDialog";
    static components = {Dialog};
    static props = {
        close: Function,
        // The dashboard item holding the widget, and the widget's name
        itemId: Number,
        name: String,
        // The dashboard it is on, left out of the choice
        dashboardId: Number,
    };

    setup() {
        this.orm = useService("orm");
        this.notification = useService("notification");
        this.state = useState({
            dashboards: [],
            dashboardId: null,
            name: this.props.name,
            saving: false,
        });

        onWillStart(async () => {
            this.state.dashboards = await editableDashboards(this.orm, this.props.dashboardId);
            this.state.dashboardId = this.state.dashboards[0]?.id || null;
        });
    }

    get title() {
        return _t('Copy "%s"', this.props.name || _t("Untitled Widget"));
    }

    async copy() {
        const target = this.state.dashboards.find(
            (dashboard) => dashboard.id === this.state.dashboardId
        );
        if (!target || this.state.saving) {
            return;
        }
        this.state.saving = true;
        try {
            await this.orm.call("mystic.dashboard.item", "clone_widget", [[this.props.itemId]], {
                dashboard_id: target.id,
                // Left empty, the copy keeps the widget's name
                name: this.state.name.trim() || false,
            });
        } finally {
            this.state.saving = false;
        }
        this.props.close();

        // The dialog is gone by the time the button is pressed, and with it
        // the services useService gave it: the raw one opens the dashboard
        const actionService = this.env.services.action;
        const closeNotification = this.notification.add(_t("Copied to %s", target.name), {
            type: "success",
            buttons: [
                {
                    name: _t("Open"),
                    primary: true,
                    onClick: () => {
                        closeNotification();
                        actionService.doActionButton({
                            type: "object",
                            name: "action_view_dashboard",
                            resModel: "mystic.dashboard",
                            resId: target.id,
                        });
                    },
                },
            ],
        });
    }
}
