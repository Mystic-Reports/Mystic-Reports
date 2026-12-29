/** @odoo-module **/

import {Component, useState} from "@odoo/owl";
import {ChartWidget} from "./components/chart_widget";
import {NumberWidget} from "./components/number_widget";
import {TableWidget} from "./components/table_widget";
import {_t} from "@web/core/l10n/translation";
import {download} from "@web/core/network/download";
import {requestPeriod} from "./widget_context";
import {useDrilldown} from "../composables/use_drilldown";
import {useService} from "@web/core/utils/hooks";
import {pivotCellFills} from "../utils/pivot_color_scale";
import {pivotLayout} from "../components/tables/pivot_layout";
import {widgetPlaceholders} from "./placeholders";
import {widgetTitle} from "./dashboard_widget_frame";

/**
 * The simple table as a pivot-export payload. The shape matches Odoo's
 * exporter; a dashboard posts it to /mystic_dashboard/pivot/export_xlsx.
 *
 * @param {Object} tableData
 * @param {String} sheetTitle
 * @returns {Object}
 */
function buildSimpleTableExportPayload(tableData, sheetTitle) {
    return {
        model: tableData.model_name || "mystic.dashboard.widget",
        title: sheetTitle,
        col_group_headers: [],
        measure_headers: [],
        origin_headers: (tableData.col_headers || []).map((header) => ({
            title: header ?? "",
            width: 1,
            height: 1,
            is_bold: true,
        })),
        rows: (tableData.rows || []).map((row) => ({
            title: "",
            indent: 0,
            values: (row.cells || []).map((value) => ({
                value: value ?? "",
                is_bold: false,
            })),
        })),
        measure_count: 1,
        origin_count: tableData.origin_count || 0,
    };
}

/**
 * Split pivot column headers into a grouping header row (only when the
 * headers are multi-level) and the per-column header row.
 *
 * @param {Array} colHeaders
 * @returns {Object} `colGroupHeaders` / `measureHeaders` header cell rows
 */
function buildPivotHeaderRows(colHeaders) {
    const hasMultiLevelHeaders = colHeaders.some((ch) => Array.isArray(ch) && ch.length > 1);

    if (!hasMultiLevelHeaders) {
        return {
            colGroupHeaders: [],
            measureHeaders: colHeaders.map((header) => ({
                title: Array.isArray(header) ? (header[0] ?? "") : (header ?? ""),
                width: 1,
                height: 1,
                is_bold: false,
            })),
        };
    }

    // Merge consecutive columns sharing a first-level title into one cell
    const groupRow = [];
    let currentTitle = null;
    let currentWidth = 0;

    for (const header of colHeaders) {
        const groupTitle = header[0] ?? "";
        if (currentTitle === null) {
            currentTitle = groupTitle;
            currentWidth = 1;
        } else if (groupTitle === currentTitle) {
            currentWidth += 1;
        } else {
            groupRow.push({
                title: currentTitle,
                width: currentWidth,
                height: 1,
                is_bold: false,
            });
            currentTitle = groupTitle;
            currentWidth = 1;
        }
    }
    if (currentTitle !== null) {
        groupRow.push({
            title: currentTitle,
            width: currentWidth,
            height: 1,
            is_bold: false,
        });
    }

    return {
        colGroupHeaders: [groupRow],
        measureHeaders: colHeaders.map((header) => ({
            title: header[1] ?? header[0] ?? "",
            width: 1,
            height: 1,
            is_bold: false,
        })),
    };
}

/**
 * One exported figure: its value, and the colour scale's fill when the
 * table shades that cell. Totals and blanks carry none.
 *
 * @param {*} value
 * @param {Boolean} isBold
 * @param {{bg: String, ink: String}|null} fill
 * @returns {Object}
 */
function exportCell(value, isBold, fill) {
    const cell = {value: value ?? "", is_bold: isBold};
    if (fill) {
        cell.bg_color = fill.bg;
        cell.font_color = fill.ink;
    }
    return cell;
}

/**
 * The pivot as an export payload. The shape matches Odoo's exporter; a
 * dashboard posts it to /mystic_dashboard/pivot/export_xlsx.
 *
 * A sheet has one column of titles: a row with a line per measure is a
 * heading, its measures indented under it; without row dimensions the
 * measures are the titles.
 *
 * @param {Object} tableData
 * @param {String} sheetTitle
 * @returns {Object}
 */
function buildPivotTableExportPayload(tableData, sheetTitle) {
    const {grouped, rowHeaders, colHeaders, totalLabels, lines} = pivotLayout(tableData);
    // Odoo's exporter leaves header cell A blank, and so does ours.
    // Put row-dimension name in column A via a synthetic first data row (table shifts down).
    const rowHeaderTitle = rowHeaders.filter(Boolean).join(" / ");

    const {colGroupHeaders, measureHeaders} = buildPivotHeaderRows(colHeaders);
    // One Total column per measure, named after it when there are several
    for (const label of totalLabels) {
        measureHeaders.push({
            title: totalLabels.length > 1 ? `${_t("Total")}: ${label}` : _t("Total"),
            width: 1,
            height: 1,
            is_bold: true,
        });
    }

    const blanks = () => measureHeaders.map(() => ({value: "", is_bold: false}));
    // A row's lines on the sheet; `figure` gives a cell by its index
    const sheetRows = (title, indent, figure, totals) => {
        const figures = (line) => [
            ...line.cells.map(figure),
            ...line.totals.map((measure) => ({value: totals?.[measure] ?? "", is_bold: true})),
        ];
        if (!grouped) {
            return lines.map((line) => ({
                title: line.measure ?? title,
                indent,
                values: figures(line),
            }));
        }
        return [
            {title, indent, values: blanks()},
            ...lines.map((line) => ({
                title: line.measure,
                indent: indent + 1,
                values: figures(line),
            })),
        ];
    };

    // A sheet is a light page: the scales' light colours
    const fills = pivotCellFills(tableData);
    const rows = (tableData.rows || []).flatMap((row, rowIndex) => {
        const labels = row.row_labels || [];
        const titleLabel = labels.find((label) => label) || labels[0] || "";
        const bold = Boolean(row.hierarchy_meta?.is_subtotal);
        return sheetRows(
            titleLabel,
            row.hierarchy_meta?.level || 0,
            (cell) => exportCell(row.cells?.[cell], bold, fills?.[rowIndex]?.[cell]),
            tableData.row_totals?.[rowIndex]
        );
    });

    if (tableData.show_col_totals) {
        rows.push(
            ...sheetRows(
                _t("Total"),
                0,
                (cell) => exportCell(tableData.col_totals?.[cell], true),
                tableData.grand_total
            )
        );
    }

    if (rowHeaderTitle) {
        rows.unshift({
            title: rowHeaderTitle,
            indent: 0,
            values: blanks(),
        });
    }

    return {
        model: tableData.model_name || "mystic.dashboard.widget",
        title: sheetTitle,
        col_group_headers: colGroupHeaders,
        measure_headers: [],
        origin_headers: measureHeaders,
        rows,
        measure_count: tableData.measure_count || 1,
        origin_count: tableData.origin_count || 0,
    };
}

/**
 * Convert widget table data into the dashboard's pivot-export payload.
 *
 * @param {Object} tableData
 * @param {String} title
 * @returns {Object|null}
 */
export function buildExcelExportPayload(tableData, title) {
    if (!tableData || tableData.error) {
        return null;
    }

    // Excel refuses these in a sheet's name, and the export fails with them
    const sheetTitle = (title || _t("Untitled Widget"))
        .replace(/[[\]:*?/\\]/g, "-")
        .slice(0, 31)
        .replace(/^'+|'+$/g, "");

    if (tableData.type === "simple_table") {
        return buildSimpleTableExportPayload(tableData, sheetTitle);
    }
    if (tableData.type === "pivot_table") {
        return buildPivotTableExportPayload(tableData, sheetTitle);
    }
    return null;
}

/** A data widget's content, as its type says. */
export class DataWidgetView extends Component {
    static template = "mystic_reports_dashboard.DataWidgetView";
    static components = {ChartWidget, NumberWidget, TableWidget};
    static props = {
        widget: Object,
        data: Object,
        // See `WidgetContext`
        widgetContext: Object,
    };
}

/**
 * A data widget's own buttons on a dashboard: the records it is drawn from,
 * and a table's export to Excel.
 */
export class DataWidgetButtons extends Component {
    static template = "mystic_reports_dashboard.DataWidgetButtons";
    static props = {
        widget: Object,
        // See `WidgetContext`
        widgetContext: Object,
    };

    setup() {
        this.state = useState({
            exportingExcel: false,
        });
        this.notification = useService("notification");
        this.orm = useService("orm");
        this.drilldownService = useDrilldown();
    }

    /** Open every record the widget is drawn from, in the view closest to it. */
    async onDatasetClick() {
        await this.drilldownService.openDataset();
    }

    // The sheet an export is named after
    get widgetTitle() {
        return widgetTitle(
            this.props.widget,
            widgetPlaceholders(this.props.widget, this.props.widgetContext),
            _t("Untitled Widget")
        );
    }

    get isTableWidget() {
        return this.props.widget.widget_type === "table";
    }

    async onExcelClick() {
        if (!this.isTableWidget || this.state.exportingExcel) {
            return;
        }

        this.state.exportingExcel = true;
        try {
            const tableData = await this.orm.call(
                this.props.widget._model,
                "dashboard_data",
                [[this.props.widget.id]],
                {period: requestPeriod(this.props.widgetContext)}
            );
            if (tableData?.error) {
                this.notification.add(tableData.error, {type: "danger"});
                return;
            }

            const payload = buildExcelExportPayload(tableData, this.widgetTitle);
            if (!payload || !payload.rows.length) {
                this.notification.add(_t("No data to export"), {type: "warning"});
                return;
            }

            await download({
                url: "/mystic_dashboard/pivot/export_xlsx",
                data: {
                    data: new Blob([JSON.stringify(payload)], {type: "application/json"}),
                },
            });
        } catch (error) {
            this.notification.add(
                _t("Failed to export Excel: %s", error.message || error),
                {type: "danger"}
            );
        } finally {
            this.state.exportingExcel = false;
        }
    }
}
