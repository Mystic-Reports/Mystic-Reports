/** @odoo-module **/

import {Component} from "@odoo/owl";
import {useService} from "@web/core/utils/hooks";
import {rpc} from "@web/core/network/rpc";
import {serializeDateTime} from "@web/core/l10n/dates";

export class PivotTable extends Component {
    static template = "mystic_reports_dataviz.PivotTable";
    static props = {
        tableData: Object,
        widgetId: Number,
        dashboardConfig: {type: Object, optional: true},
    };

    setup() {
        this.action = useService('action');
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

        // Build RPC params with dashboard period (CRITICAL for period filtering!)
        const params = {
            widget_id: this.props.widgetId,
            row_values: rowValues,
            col_value: colValue,
            measure_idx: measureIdx,
        };

        // Pass dashboard period config (same as useWidgetData)
        const config = this.props.dashboardConfig;
        if (config) {
            params.dashboard_period = config.period;
            params.dashboard_filter_type = config.filterType || 'datetime';

            if (config.period === 'custom') {
                params.dashboard_custom_start = config.customStart ? serializeDateTime(config.customStart) : null;
                params.dashboard_custom_end = config.customEnd ? serializeDateTime(config.customEnd) : null;
            }
        }

        try {
            const action = await rpc('/mystic_dashboard/cell_drilldown', params);

            if (action.error) {
                console.error('Drill-down error:', action.error);
            } else {
                await this.action.doAction(action);
            }
        } catch (error) {
            console.error('Drill-down failed:', error);
        }
    }
}
