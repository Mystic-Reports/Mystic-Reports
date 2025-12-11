/** @odoo-module **/

import {Component} from "@odoo/owl";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";

export class PivotTable extends Component {
    static template = "mystic_reports_dataviz.PivotTable";
    static props = {
        tableData: Object,
        widgetId: Number,
        dashboardConfig: {type: Object, optional: true},
    };

    setup() {
        this.drilldownService = useDrilldown(
            this.props.widgetId,
            this.props.dashboardConfig
        );
    }

    async onCellClick(rowIndex, colIndex) {
        const row = this.props.tableData.rows[rowIndex];

        // Skip subtotal rows for now (future: aggregate drill-down)
        if (row.hierarchy_meta?.is_subtotal) {
            return;
        }

        // Get raw values from row metadata
        const rowValues = row.raw_values || [];

        // Determine column value (use raw values, not serialized keys)
        let colValue = null;
        const colRawValues = this.props.tableData.col_raw_values || [];
        const numMeasures = this.props.tableData.measure_count || 1;

        if (colRawValues.length > 0) {
            const colIdx = Math.floor(colIndex / numMeasures);
            colValue = colRawValues[colIdx];
        }

        const measureIdx = colIndex % numMeasures;

        // Perform drill-down using reusable composable
        await this.drilldownService.drilldown("/mystic_dashboard/cell_drilldown", {
            row_values: rowValues,
            col_value: colValue,
            measure_idx: measureIdx,
        });
    }
}
