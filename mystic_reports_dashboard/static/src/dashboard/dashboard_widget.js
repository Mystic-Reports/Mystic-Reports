/** @odoo-module **/

import {Component, useRef, useState} from "@odoo/owl";
import {ChartWidgetView} from "./components/chart_widget_view";
import {StatCardWidgetView} from "./components/stat_card_widget_view";
import {TableWidgetView} from "./components/table_widget_view";
import {ToggleFullscreenButton} from "../components/toggle_fullscreen_button/toggle_fullscreen_button";
import {_t} from "@web/core/l10n/translation";
import {download} from "@web/core/network/download";
import {rpc} from "@web/core/network/rpc";
import {serializeDateTime} from "@web/core/l10n/dates";
import {useService} from "@web/core/utils/hooks";

/**
 * Convert widget table data into the payload expected by /web/pivot/export_xlsx.
 *
 * @param {Object} tableData
 * @param {String} title
 * @returns {Object|null}
 */
function buildExcelExportPayload(tableData, title) {
    if (!tableData || tableData.error) {
        return null;
    }

    const sheetTitle = (title || _t("Untitled Widget")).slice(0, 31);

    if (tableData.type === "simple_table") {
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

    if (tableData.type === "pivot_table") {
        const colHeaders = tableData.col_headers || [];
        const measureCount = tableData.measure_count || 1;
        const hasMultiLevelHeaders = colHeaders.some((ch) => Array.isArray(ch) && ch.length > 1);
        // Standard /web/pivot/export_xlsx always leaves column A blank for headers.
        // Shift the table one column right: A stays empty, B gets row labels + header.
        const rowHeaderTitle = (tableData.row_headers || []).filter(Boolean).join(" / ");

        let colGroupHeaders = [];
        let measureHeaders = [];

        if (hasMultiLevelHeaders) {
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
            // Spacer so column groups align above measures, not above the row-label column
            colGroupHeaders = [
                [{title: "", width: 1, height: 1, is_bold: false}, ...groupRow],
            ];
            measureHeaders = colHeaders.map((header) => ({
                title: header[1] ?? header[0] ?? "",
                width: 1,
                height: 1,
                is_bold: false,
            }));
        } else {
            measureHeaders = colHeaders.map((header) => ({
                title: Array.isArray(header) ? (header[0] ?? "") : (header ?? ""),
                width: 1,
                height: 1,
                is_bold: false,
            }));
        }
        if (tableData.show_row_totals && tableData.show_col_totals) {
            measureHeaders.push({
                title: _t("Total"),
                width: 1,
                height: 1,
                is_bold: true,
            });
        }
        measureHeaders.unshift({
            title: rowHeaderTitle,
            width: 1,
            height: 1,
            is_bold: true,
        });

        const rows = (tableData.rows || []).map((row, rowIndex) => {
            const labels = row.row_labels || [];
            const titleLabel = labels.find((label) => label) || labels[0] || "";
            const indent = row.hierarchy_meta?.level || 0;
            const isBold = Boolean(row.hierarchy_meta?.is_subtotal);
            const values = [
                {
                    value: `${"     ".repeat(indent)}${titleLabel}`,
                    is_bold: isBold,
                },
                ...(row.cells || []).map((value) => ({
                    value: value ?? "",
                    is_bold: isBold,
                })),
            ];
            if (tableData.show_row_totals) {
                values.push({
                    value: tableData.row_totals?.[rowIndex] ?? "",
                    is_bold: true,
                });
            }
            return {
                title: "",
                indent: 0,
                values,
            };
        });

        if (tableData.show_col_totals) {
            const totalValues = [
                {value: _t("Total"), is_bold: true},
                ...(tableData.col_totals || []).map((value) => ({
                    value: value ?? "",
                    is_bold: true,
                })),
            ];
            if (tableData.show_row_totals) {
                totalValues.push({
                    value: tableData.grand_total ?? "",
                    is_bold: true,
                });
            }
            rows.push({
                title: "",
                indent: 0,
                values: totalValues,
            });
        }

        return {
            model: tableData.model_name || "mystic.dashboard.widget",
            title: sheetTitle,
            col_group_headers: colGroupHeaders,
            measure_headers: [],
            origin_headers: measureHeaders,
            rows,
            measure_count: measureCount,
            origin_count: tableData.origin_count || 0,
        };
    }

    return null;
}

export class DashboardWidget extends Component {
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
        this.notification = useService("notification")
    }

    get widgetTitle() {
        return this.props.widget.name || _t('Untitled Widget');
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
            const config = this.props.dashboardConfig;
            const params = {widget_id: this.props.widget.id};
            if (config) {
                params.dashboard_period = config.period;
                params.dashboard_filter_type = config.filterType || "datetime";
                if (config.period === "custom") {
                    params.dashboard_custom_start = config.customStart
                        ? serializeDateTime(config.customStart)
                        : null;
                    params.dashboard_custom_end = config.customEnd
                        ? serializeDateTime(config.customEnd)
                        : null;
                }
            }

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
