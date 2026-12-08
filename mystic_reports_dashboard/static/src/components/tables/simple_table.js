/** @odoo-module **/

import {Component} from "@odoo/owl";

/** A table of records, a column a field, drawn from its data alone. */
export class SimpleTable extends Component {
    static template = "mystic_reports_dashboard.SimpleTable";
    static props = {
        tableData: Object,
    };

    // As the pivot table turns its one-column headers
    get headerClass() {
        return this.props.tableData.header_orientation === "vertical"
            ? "mystic-header-vertical align-bottom text-center"
            : "";
    }
}
