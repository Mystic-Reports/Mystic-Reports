/** @odoo-module **/

import {Component} from "@odoo/owl";

export class StatCardWidget extends Component {
    static template = "mystic_reports_dashboard.StatCardWidget";
    static props = {
        widget: Object,
        data: Object,
    };
}
