/** @odoo-module **/

import {registry} from "@web/core/registry";
import {MysticLayoutAction} from "@mystic_layout/components/dashboard/dashboard_action"

export class MysticDashboardAction extends MysticLayoutAction {

}

MysticDashboardAction.template = "mystic_reports_dashboard.DashboardAction";

registry.category("actions").add("mystic_dashboard.dashboard_action", MysticDashboardAction);
