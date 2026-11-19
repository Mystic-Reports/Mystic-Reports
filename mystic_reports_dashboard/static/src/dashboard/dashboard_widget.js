/** @odoo-module **/

import {Component, markup, useRef, useState} from "@odoo/owl";
import {fillPlaceholders, fillText} from "./placeholders";
import {ChartWidgetView} from "./components/chart_widget_view";
import {CopyToDashboardDialog} from "./copy_to_dashboard_dialog";
import {StatCardWidgetView} from "./components/stat_card_widget_view";
import {TableWidgetView} from "./components/table_widget_view";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";
import {_t} from "@web/core/l10n/translation";
import {download} from "@web/core/network/download";
import {periodParams} from "./periods";
import {rpc} from "@web/core/network/rpc";
import {useDrilldown} from "../composables/use_drilldown";
import {useService} from "@web/core/utils/hooks";

/**
 * Build the /web/pivot/export_xlsx payload for a simple table widget.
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
 * Export cells of one row's totals: one per measure, blank where the
 * measure has no total along the axis. Nothing when row totals are off.
 *
 * @param {Object} tableData
 * @param {Array|undefined} totals
 * @returns {Object[]}
 */
function totalCells(tableData, totals) {
    if (!tableData.show_row_totals) {
        return [];
    }
    return (totals || []).map((value) => ({value: value ?? "", is_bold: true}));
}

/**
 * Build the /web/pivot/export_xlsx payload for a pivot table widget.
 *
 * @param {Object} tableData
 * @param {String} sheetTitle
 * @returns {Object}
 */
function buildPivotTableExportPayload(tableData, sheetTitle) {
    const colHeaders = tableData.col_headers || [];
    // Standard /web/pivot/export_xlsx always leaves header cell A blank.
    // Put row-dimension name in column A via a synthetic first data row (table shifts down).
    const rowHeaderTitle = (tableData.row_headers || []).filter(Boolean).join(" / ");

    const {colGroupHeaders, measureHeaders} = buildPivotHeaderRows(colHeaders);
    const measureLabels = tableData.measure_labels || [];
    if (tableData.show_row_totals) {
        // One Total column per measure, named after it when there are several
        for (const label of measureLabels) {
            measureHeaders.push({
                title: measureLabels.length > 1 ? `${_t("Total")}: ${label}` : _t("Total"),
                width: 1,
                height: 1,
                is_bold: true,
            });
        }
    }

    const rows = (tableData.rows || []).map((row, rowIndex) => {
        const labels = row.row_labels || [];
        const titleLabel = labels.find((label) => label) || labels[0] || "";
        const values = (row.cells || []).map((value) => ({
            value: value ?? "",
            is_bold: Boolean(row.hierarchy_meta?.is_subtotal),
        }));
        values.push(...totalCells(tableData, tableData.row_totals?.[rowIndex]));
        return {
            title: titleLabel,
            indent: row.hierarchy_meta?.level || 0,
            values,
        };
    });

    if (tableData.show_col_totals) {
        const totalValues = (tableData.col_totals || []).map((value) => ({
            value: value ?? "",
            is_bold: true,
        }));
        totalValues.push(...totalCells(tableData, tableData.grand_total));
        rows.push({
            title: _t("Total"),
            indent: 0,
            values: totalValues,
        });
    }

    if (rowHeaderTitle) {
        rows.unshift({
            title: rowHeaderTitle,
            indent: 0,
            values: measureHeaders.map(() => ({value: "", is_bold: false})),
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
 * Convert widget table data into the payload expected by /web/pivot/export_xlsx.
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

export class DashboardWidget extends Component {

    // The placeholders of its title and note name the period of its figures,
    // which may be its own
    get placeholders() {
        return this.props.dashboardConfig.placeholders?.widgets?.[this.props.widget.id];
    }

    // The note is an Html field: sanitised by the server, trusted here
    get noteMarkup() {
        return markup(fillPlaceholders(this.props.widget.note, this.placeholders));
    }
    static template = "mystic_reports_dashboard.DashboardWidget";
    static components = {ToggleFullscreenButton, ChartWidgetView, StatCardWidgetView, TableWidgetView};
    static props = {
        widget: Object,
        dashboardConfig: Object,
    };

    setup() {
        this.widgetRef = useRef("widgetRoot");
        this.state = useState({
            hasMismatch: false,
        });
        this.actionService = useService("action");
        this.dialog = useService("dialog");
        this.notification = useService("notification")
        this.drilldownService = useDrilldown(this.props.widget.id, this.props.dashboardConfig);
    }

    /** Open every record the widget is drawn from, in the view closest to it. */
    async onDatasetClick() {
        await this.drilldownService.drilldown("/mystic_dashboard/widget_dataset", {});
    }

    onCopyClick() {
        this.dialog.add(CopyToDashboardDialog, {
            itemId: this.props.widget.item_id,
            name: this.props.widget.name || "",
            dashboardId: this.props.dashboardConfig.dashboardId,
        });
    }

    get widgetTitle() {
        const {title, name} = this.props.widget;
        return fillText(title, this.placeholders) || name || _t("Untitled Widget");
    }

    get isTableWidget() {
        return this.props.widget.widget_type === "table";
    }

    onMismatchChange(hasMismatch) {
        this.state.hasMismatch = hasMismatch;
    }

    async onConfigClick() {
        await this.actionService.doAction(
            {
                type: "ir.actions.act_window",
                name: this.props.widget.name || _t("Configure Widget"),
                res_model: "mystic.dashboard.widget",
                res_id: this.props.widget.id,
                views: [[false, "form"]],
                view_mode: "form",
                target: "new",
            },
            {
                onClose: () => {
                    // Reload the current action to refresh the dashboard
                    location.reload();
                },
            }
        );
    }

    async onExcelClick() {
        if (!this.isTableWidget || this.state.exportingExcel) {
            return;
        }

        this.state.exportingExcel = true;
        try {
            const params = {
                widget_id: this.props.widget.id,
                ...periodParams(this.props.dashboardConfig),
            };
            const tableData = await rpc("/mystic_dashboard/widget_data", params);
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
                url: "/web/pivot/export_xlsx",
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
