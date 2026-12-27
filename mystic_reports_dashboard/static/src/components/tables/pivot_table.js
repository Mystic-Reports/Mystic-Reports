/** @odoo-module **/

import {Component, useEffect, useRef, useState} from "@odoo/owl";
import {formatFloatTime} from "@web/views/fields/formatters";
import {formatNumber} from "@mystic_reports_dashboard/utils/format_number";
import {formatShare} from "@mystic_reports_dashboard/utils/format_share";
import {pivotLayout} from "@mystic_reports_dashboard/components/tables/pivot_layout";

/**
 * A pivot table, drawn from its data alone. Whoever shows it says what a
 * click on a figure does: `onCellClick` is told the cell, as the widget's
 * drill-down names it (`row_values`, `col_value`, `measure_idx`). Without
 * it the figures are not clickable. `cellStyles` shades figures, one style
 * per cell, aligned with the rows; whoever shows the table decides the scale.
 *
 * Scrolled sideways, the table keeps its label columns at the left while they
 * leave the figures half its box at least: past that, pinned labels would
 * leave no room to scroll the figures through. Their offsets are measured
 * once drawn, as a column's width follows its content.
 */
export class PivotTable extends Component {
    static template = "mystic_reports_dashboard.PivotTable";
    static props = {
        tableData: Object,
        onCellClick: {type: Function, optional: true},
        cellStyles: {type: Array, optional: true},
    };

    setup() {
        this.wrapper = useRef("wrapper");
        // Each label column's offset from the left; empty while not pinned
        this.pins = useState({lefts: []});
        // Measured again when the box or a label column changes width
        useEffect(
            () => {
                const observer = new ResizeObserver(() => this.pinLabels());
                observer.observe(this.wrapper.el);
                for (const cell of this.labelHeaders()) {
                    observer.observe(cell);
                }
                return () => observer.disconnect();
            },
            () => [this.props.tableData]
        );
    }

    buildLayout() {
        return pivotLayout(this.props.tableData);
    }

    /**
     * The headers of the label columns: one per row dimension, and the
     * measures' when they are in rows.
     *
     * @returns {NodeList}
     */
    labelHeaders() {
        return this.wrapper.el.querySelectorAll(
            "thead > tr:last-child > th.mystic-table-row-header"
        );
    }

    /**
     * Pin the label columns side by side, or none of them. Offsets add up
     * widths: a pinned column's position is the offset it was given, which
     * says nothing of where a column that changed width leaves it.
     */
    pinLabels() {
        let width = 0;
        let lefts = Array.from(this.labelHeaders(), (cell) => {
            const left = width;
            width += cell.getBoundingClientRect().width;
            return left;
        });
        if (width > this.wrapper.el.clientWidth / 2) {
            lefts = [];
        }
        if (lefts.join() !== this.pins.lefts.join()) {
            this.pins.lefts = lefts;
        }
    }

    /**
     * Where a label column is pinned, when the labels are.
     *
     * @param {Number} index the column's, among the label columns
     * @returns {String}
     */
    pinStyle(index) {
        const left = this.pins.lefts[index];
        return left === undefined ? "" : `left: ${left}px`;
    }

    /**
     * A line's place among those beside its row's labels, for the borders
     * between them.
     *
     * @param {Object} layout
     * @param {Boolean} first
     * @param {Boolean} last
     * @returns {String}
     */
    lineClass(layout, first, last) {
        if (!layout.grouped) {
            return "";
        }
        return (first ? "" : "mystic-table-line-below ") + (last ? "" : "mystic-table-line-above");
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
        const formats = this.props.tableData.measure_formats || [];
        if (measureIdx >= 0 && measureIdx < formats.length) {
            return formats[measureIdx];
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
            const text = this._formatFigure(value, measureConfig);
            // A difference or a change tells which way it went
            const signed = ["difference", "change"].includes(measureConfig.comparison);
            return signed && value > 0 ? `+${text}` : text;
        }
        return value;
    }

    _formatFigure(value, measureConfig) {
        // Checked before format_as_time: a share or a change is never a
        // duration
        if (this._isShare(measureConfig) || measureConfig.comparison === "change") {
            return formatShare(value);
        }
        if (measureConfig.format_as_time) {
            return formatFloatTime(value);
        }
        return formatNumber(value, measureConfig.decimals);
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
     * Tooltip for a data cell: the value a share was computed from, or the
     * two figures a difference or a change compares.
     *
     * @param {Object} row
     * @param {Number} colIndex
     * @returns {String|Number}
     */
    formatCellTitle(row, colIndex) {
        const measureIdx = this._measureIndex(colIndex);
        const measureConfig = this._measureConfig(measureIdx);
        const compared = row.cells_compared?.[colIndex];
        if (compared) {
            const [before, now] = compared.map((value) =>
                this._isShare(measureConfig)
                    ? formatShare(value)
                    : this._formatAbsolute(value, measureIdx)
            );
            return `${before} → ${now}`;
        }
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

    /**
     * Whether a click on a row's figures does anything: a subtotal's are
     * not one cell's records.
     *
     * @param {Object} row
     * @returns {Boolean}
     */
    isClickable(row) {
        return Boolean(this.props.onCellClick) && !row.hierarchy_meta?.is_subtotal;
    }

    /**
     * A figure's style: the pointer when it opens its records, and the
     * colour scale's background when the table shades it.
     *
     * @param {Number} rowIndex
     * @param {Number} colIndex
     * @returns {String}
     */
    cellStyle(rowIndex, colIndex) {
        const parts = [];
        if (this.isClickable(this.props.tableData.rows[rowIndex])) {
            parts.push("cursor: pointer");
        }
        const shade = this.props.cellStyles?.[rowIndex]?.[colIndex];
        if (shade) {
            parts.push(shade);
        }
        return parts.join("; ");
    }

    onCellClick(rowIndex, colIndex) {
        const row = this.props.tableData.rows[rowIndex];
        if (!this.isClickable(row)) {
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

        this.props.onCellClick({
            row_values: rowValues,
            col_value: colValue,
            measure_idx: measureIdx,
        });
    }
}
