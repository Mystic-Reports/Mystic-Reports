/** @odoo-module **/

import {Component} from "@odoo/owl";
import {formatFloatTime} from "@web/views/fields/formatters";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";

export class PivotTable extends Component {
    static template = "mystic_reports_dataviz.PivotTable";
    static props = {
        tableData: Object,
        widgetId: {type: Number, optional: true},
        dashboardConfig: {type: Object, optional: true},
    };

    setup() {
        this.drilldownService = useDrilldown(
            this.props.widgetId,
            this.props.dashboardConfig
        );
    }

    _formatValue(value, measureIdx) {
        const measureConfigs = this.props.tableData.measure_configs || [];
        if (measureIdx >= 0 && measureIdx < measureConfigs.length) {
            const measureConfig = measureConfigs[measureIdx];
            if (measureConfig.format_as_time && typeof value === "number") {
                return formatFloatTime(value);
            }
        }
        return value;
    }

    formatCellValue(value, colIndex) {
        const measureCount = this.props.tableData.measure_count || 1;
        const measureIdx = colIndex % measureCount;
        return this._formatValue(value, measureIdx);
    }

    formatTotal(value) {
        // Totals (row/grand): only format if single time measure
        const measureConfigs = this.props.tableData.measure_configs || [];
        if (measureConfigs.length === 1) {
            return this._formatValue(value, 0);
        }
        return value;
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
