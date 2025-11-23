/** @odoo-module **/

import {registry} from "@web/core/registry";
import {MysticLayoutComponent} from "@mystic_layout/components/dashboard/dashboard"

export class MysticDashboardAction extends MysticLayoutComponent {

}

MysticDashboardAction.template = "mystic_reports_dashboard.DashboardAction";

registry.category("actions").add("mystic_dashboard.dashboard_action", MysticDashboardAction);
