/** @odoo-module **/

import {Component} from "@odoo/owl";
import {formatFloatTime} from "@web/views/fields/formatters";
import {formatNumber} from "@mystic_reports_dataviz/utils/format_number";
import {formatShare} from "@mystic_reports_dataviz/utils/format_share";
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
            "mystic.dashboard.widget",
            this.props.widgetId,
            this.props.dashboardConfig
        );
    }

    // Turns one-column headers only; merged headers already have the width.
    // Turned labels sit at the bottom of the band, so they all start on the
    // same line, and centre in a column wider than the label.
    get headerClass() {
        return this.props.tableData.header_orientation === "vertical"
            ? "mystic-header-vertical align-bottom text-center"
            : "";
    }

    // Row-dimension headers turn with the rest but stay at the start of
    // their column, over the labels they name
    get rowHeaderClass() {
        return this.props.tableData.header_orientation === "vertical"
            ? "mystic-header-vertical align-bottom"
            : "";
    }

    get rowLabelClass() {
        const width = this.props.tableData.row_label_width;
        if (width === "full" || width === "truncate") {
            return `mystic-row-label-${width}`;
        }
        return "";
    }

    // Full-width labels need column widths to follow content, which the
    // default fixed layout never does
    get tableLayoutClass() {
        return this.props.tableData.row_label_width === "full"
            ? "mystic-table-content-width"
            : "";
    }

    _measureConfig(measureIdx) {
        const measureConfigs = this.props.tableData.measure_configs || [];
        if (measureIdx >= 0 && measureIdx < measureConfigs.length) {
            return measureConfigs[measureIdx];
        }
        return null;
    }

    _isShare(measureConfig) {
        return Boolean(
            measureConfig &&
                (measureConfig.aggregation === "share" ||
                    (measureConfig.show_values_as &&
                        measureConfig.show_values_as !== "absolute"))
        );
    }

    _formatValue(value, measureIdx) {
        const measureConfig = this._measureConfig(measureIdx);
        if (measureConfig && typeof value === "number") {
            // Checked before format_as_time: a share is never a duration
            if (this._isShare(measureConfig)) {
                return formatShare(value);
            }
            if (measureConfig.format_as_time) {
                return formatFloatTime(value);
            }
            return formatNumber(value, measureConfig.decimals);
        }
        return value;
    }

    _formatAbsolute(value, measureIdx) {
        const measureConfig = this._measureConfig(measureIdx);
        if (typeof value !== "number") {
            return value;
        }
        if (measureConfig?.format_as_time) {
            return formatFloatTime(value);
        }
        return formatNumber(value, measureConfig?.decimals);
    }

    _measureIndex(colIndex) {
        const measureCount = this.props.tableData.measure_count || 1;
        return colIndex % measureCount;
    }

    formatCellValue(value, colIndex) {
        return this._formatValue(value, this._measureIndex(colIndex));
    }

    /**
     * Tooltip for a data cell: the value a share was computed from.
     *
     * @param {Object} row
     * @param {Number} colIndex
     * @returns {String|Number}
     */
    formatCellTitle(row, colIndex) {
        const measureIdx = this._measureIndex(colIndex);
        const measureConfig = this._measureConfig(measureIdx);
        const ratio = row.cells_ratio?.[colIndex];
        if (ratio) {
            return `${formatNumber(ratio[0])} / ${formatNumber(ratio[1])}`;
        }
        const absolute = row.cells_absolute?.[colIndex];
        if (this._isShare(measureConfig) && absolute !== undefined) {
            return this._formatAbsolute(absolute, measureIdx);
        }
        return this.formatCellValue(row.cells[colIndex], colIndex);
    }

    /**
     * A row, column or grand total of one measure; a measure with no total
     * along that axis is blank.
     *
     * @param {Number|null} value
     * @param {Number} measureIdx
     * @returns {String}
     */
    formatTotal(value, measureIdx) {
        if (value === null || value === undefined) {
            return "";
        }
        return this._formatValue(value, measureIdx);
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
        await this.drilldownService.drilldown({
            row_values: rowValues,
            col_value: colValue,
            measure_idx: measureIdx,
        });
    }
}
