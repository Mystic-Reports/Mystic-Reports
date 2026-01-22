/** @odoo-module **/

import {Component, onMounted, onWillUnmount, useRef} from "@odoo/owl";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";
import {formatFloatTime} from "@web/views/fields/formatters";

export class TabulatorTable extends Component {
    static template = "mystic_reports_dataviz.TabulatorTable";
    static props = {
        tableData: Object,
        widgetId: {type: Number, optional: true},
        dashboardConfig: {type: Object, optional: true},
    };

    setup() {
        this.tableRef = useRef("tableContainer");
        this.tabulator = null;

        if (this.props.widgetId) {
            this.drilldownService = useDrilldown(
                this.props.widgetId,
                this.props.dashboardConfig
            );
        }

        onMounted(() => this._initTable());
        onWillUnmount(() => this._destroyTable());
    }

    _destroyTable() {
        if (this.tabulator) {
            this.tabulator.destroy();
            this.tabulator = null;
        }
    }

    _initTable() {
        const data = this.props.tableData;
        if (!data || !this.tableRef.el) return;

        const isPivot = data.type === "pivot_table";
        // Flat pivot (no subtotals) can be sorted safely
        const hasSubtotals = isPivot && data.rows?.some(r => r.hierarchy_meta?.is_subtotal);
        const allowSort = !isPivot || !hasSubtotals;

        const columns = this._buildColumns(data, isPivot, allowSort);
        const tableData = this._buildTableData(data, isPivot);

        const options = {
            data: tableData,
            columns: columns,
            layout: "fitColumns",
            resizableColumnFit: true,
            movableColumns: true,
            headerSort: allowSort,
            placeholder: "No data available",
            responsiveLayout: false,
            // Print as semantic HTML table - browser handles page breaks properly
            printAsHtml: true,
            printStyled: false,
            printRowRange: "active",
        };

        if (isPivot && data.rows?.some(r => r.hierarchy_meta?.is_subtotal)) {
            // Row formatting for subtotals
            options.rowFormatter = (row) => {
                const rowData = row.getData();
                if (rowData._isSubtotal) {
                    row.getElement().classList.add("tabulator-row-subtotal");
                }
            };
        }

        this.tabulator = new window.Tabulator(this.tableRef.el, options);

        // Ensure table fills container after render
        this.tabulator.on("tableBuilt", () => {
            this.tabulator.redraw(true);
        });
    }

    _buildColumns(data, isPivot, allowSort) {
        if (isPivot) {
            return this._buildPivotColumns(data, allowSort);
        }
        return this._buildSimpleColumns(data);
    }

    _buildSimpleColumns(data) {
        return (data.col_headers || []).map((header, idx) => ({
            title: header,
            field: `col_${idx}`,
            headerSort: true,
            resizable: true,
            minWidth: 80,
            tooltip: true,
            headerTooltip: true,
        }));
    }

    _buildPivotColumns(data, allowSort) {
        const columns = [];
        const measureCount = data.measure_count || 1;
        const measureConfigs = data.measure_configs || [];

        // Row label columns (dimensions) - never sortable (defines hierarchy)
        (data.row_headers || []).forEach((header, idx) => {
            columns.push({
                title: header,
                field: `label_${idx}`,
                headerSort: false,
                resizable: true,
                minWidth: 100,
                cssClass: "tabulator-col-label",
                tooltip: true,
                headerTooltip: true,
                formatter: (cell) => {
                    const rowData = cell.getRow().getData();
                    const highlightCol = rowData._highlightColumn;
                    if (highlightCol === idx && !rowData._isSubtotal) {
                        cell.getElement().classList.add("tabulator-cell-highlight");
                    }
                    return cell.getValue() || "";
                },
            });
        });

        // Data columns (measures per column value) - sortable if flat pivot
        const colHeaders = data.col_headers || [];
        colHeaders.forEach((ch, colIdx) => {
            const measureIdx = colIdx % measureCount;
            const measureConfig = measureConfigs[measureIdx] || {};

            columns.push({
                title: ch.length > 1 ? ch[1] : ch[0],
                field: `cell_${colIdx}`,
                headerSort: allowSort,
                sorter: "number",
                resizable: true,
                minWidth: 70,
                hozAlign: "right",
                cssClass: "tabulator-col-data",
                tooltip: true,
                headerTooltip: true,
                formatter: (cell) => {
                    const value = cell.getValue();
                    if (measureConfig.format_as_time && typeof value === "number") {
                        return formatFloatTime(value);
                    }
                    return value ?? "";
                },
                cellClick: (e, cell) => this._onCellClick(cell, colIdx),
            });
        });

        // Row total column - sortable if flat pivot
        if (data.show_row_totals) {
            columns.push({
                title: "Total",
                field: "_rowTotal",
                headerSort: allowSort,
                sorter: "number",
                resizable: true,
                minWidth: 80,
                hozAlign: "right",
                cssClass: "tabulator-col-total",
                tooltip: true,
                headerTooltip: true,
                formatter: (cell) => {
                    const value = cell.getValue();
                    if (measureConfigs.length === 1 && measureConfigs[0]?.format_as_time) {
                        return formatFloatTime(value);
                    }
                    return value ?? "";
                },
            });
        }

        return columns;
    }

    _buildTableData(data, isPivot) {
        if (isPivot) {
            return this._buildPivotData(data);
        }
        return this._buildSimpleData(data);
    }

    _buildSimpleData(data) {
        return (data.rows || []).map((row) => {
            const rowData = {id: row.id};
            (row.cells || []).forEach((cell, idx) => {
                rowData[`col_${idx}`] = cell;
            });
            return rowData;
        });
    }

    _buildPivotData(data) {
        const rowTotals = data.row_totals || [];
        return (data.rows || []).map((row, rowIdx) => {
            const rowData = {
                _rowIndex: rowIdx,
                _rawValues: row.raw_values || [],
                _isSubtotal: row.hierarchy_meta?.is_subtotal || false,
                _highlightColumn: row.hierarchy_meta?.highlight_column,
            };

            // Row labels
            (row.row_labels || []).forEach((label, idx) => {
                rowData[`label_${idx}`] = label;
            });

            // Cell values
            (row.cells || []).forEach((cell, idx) => {
                rowData[`cell_${idx}`] = cell;
            });

            // Row total
            if (data.show_row_totals) {
                rowData._rowTotal = rowTotals[rowIdx];
            }

            return rowData;
        });
    }

    async _onCellClick(cell, colIdx) {
        if (!this.drilldownService) return;

        const rowData = cell.getRow().getData();

        // Skip subtotal rows
        if (rowData._isSubtotal) return;

        const data = this.props.tableData;
        const numMeasures = data.measure_count || 1;
        const colRawValues = data.col_raw_values || [];

        // Get column value for drilldown
        let colValue = null;
        if (colRawValues.length > 0) {
            const colValueIdx = Math.floor(colIdx / numMeasures);
            colValue = colRawValues[colValueIdx];
        }

        const measureIdx = colIdx % numMeasures;

        await this.drilldownService.drilldown("/mystic_dashboard/cell_drilldown", {
            row_values: rowData._rawValues,
            col_value: colValue,
            measure_idx: measureIdx,
        });
    }
}
