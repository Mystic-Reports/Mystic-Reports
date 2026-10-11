/** @odoo-module **/

import {Component, useState} from "@odoo/owl";
import {serializeDate, serializeDateTime} from "@web/core/l10n/dates";
import {PERIOD_OPTIONS} from "../periods";
import {WidgetPreview} from "./widget_preview";
import {registry} from "@web/core/registry";
import {standardFieldProps} from "@web/views/fields/standard_field_props";

export class WidgetPreviewField extends Component {
    static template = "mystic_reports_dashboard.WidgetPreviewField";
    static components = {WidgetPreview};
    static props = {...standardFieldProps};

    setup() {
        this.periodOptions = PERIOD_OPTIONS;
        // The period the preview is drawn for, as a dashboard's would be;
        // empty for the widget's own
        this.state = useState({period: ""});
    }

    onPeriodChange(ev) {
        this.state.period = ev.target.value;
    }

    get widgetConfig() {
        const record = this.props.record;
        const data = record.data;

        return {
            // The saved widget, to draw with the palette of its dashboard
            widget_id: record.resId,

            // Basic info
            name: data.name || "Preview",
            note: data.note,
            widget_type: data.widget_type,

            // Chart config
            chart_type: data.chart_type,
            model_id: this._extractId(data.model_id),
            x_axis_field_id: this._extractId(data.x_axis_field_id),
            x_axis_display_field_id: this._extractId(data.x_axis_display_field_id),
            x_axis_interval: data.x_axis_interval,
            y_axis_measure_id: this._extractId(data.y_axis_measure_id),
            y_axis_aggregation: data.y_axis_aggregation,
            y_axis_decimals: data.y_axis_decimals,
            series_field_id: this._extractId(data.series_field_id),
            series_display_field_id: this._extractId(data.series_display_field_id),
            series_interval: data.series_interval,
            x_axis_groups_policy: data.x_axis_groups_policy,
            x_axis_others_label: data.x_axis_others_label,
            x_axis_group_set_id: this._extractId(data.x_axis_group_set_id),
            series_groups_policy: data.series_groups_policy,
            series_others_label: data.series_others_label,
            series_group_set_id: this._extractId(data.series_group_set_id),

            // Chart display
            show_legend: data.show_legend,
            legend_position: data.legend_position,
            show_grid: data.show_grid,
            show_stacked: data.show_stacked,
            show_stacked_100: data.show_stacked_100,
            show_value_labels: data.show_value_labels,
            palette_id: this._extractId(data.palette_id),
            x_axis_label: data.x_axis_label,
            y_axis_label: data.y_axis_label,

            // Table config
            table_mode: data.table_mode,
            table_field_ids: this._extractIds(data.table_field_ids),
            simple_sort_field_id: this._extractId(data.simple_sort_field_id),
            simple_sort_order: data.simple_sort_order,

            // Pivot config
            pivot_col_field_id: this._extractId(data.pivot_col_field_id),
            pivot_col_display_field_id: this._extractId(data.pivot_col_display_field_id),
            pivot_col_groups_policy: data.pivot_col_groups_policy,
            pivot_col_others_label: data.pivot_col_others_label,
            pivot_col_group_set_id: this._extractId(data.pivot_col_group_set_id),
            pivot_show_row_totals: data.pivot_show_row_totals,
            pivot_show_col_totals: data.pivot_show_col_totals,
            pivot_measure_headers: data.pivot_measure_headers,
            table_header_orientation: data.table_header_orientation,
            table_row_label_width: data.table_row_label_width,
            pivot_dimension_ids: this._extractRelatedRecords(data.pivot_dimension_ids),
            pivot_measure_ids: this._extractRelatedRecords(data.pivot_measure_ids),

            // Filtering: the preview shows what the widget would, period and
            // custom domain included
            max_records: data.max_records,
            top_n: data.top_n,
            top_n_others: data.top_n_others,
            date_field_id: this._extractId(data.date_field_id),
            domain: data.domain,
            override_dashboard_period: data.override_dashboard_period,
            period_type: data.period_type,
            mystic_period_id: this._extractId(data.mystic_period_id),
            fixed_start_date: data.fixed_start_date ? serializeDate(data.fixed_start_date) : false,
            custom_start_date: data.custom_start_date ? serializeDateTime(data.custom_start_date) : false,
            custom_end_date: data.custom_end_date ? serializeDateTime(data.custom_end_date) : false,
        };
    }

    _extractId(value) {
        if (!value) return false;
        if (Array.isArray(value)) return value[0];
        if (typeof value === "object" && value.id) return value.id;
        return value;
    }

    _extractIds(value) {
        if (!value) return [];
        if (Array.isArray(value)) {
            return value.map(item => {
                if (typeof item === "number") return item;
                if (Array.isArray(item)) return item[0];
                if (typeof item === "object" && item.id) return item.id;
                return item;
            }).filter(Boolean);
        }
        if (value.records) {
            return value.records.map(r => r.id);
        }
        return [];
    }

    _extractRelatedRecords(value) {
        if (!value) return [];

        let records = [];
        if (value.records) {
            records = value.records;
        } else if (Array.isArray(value)) {
            records = value;
        }

        return records.map(rec => {
            const data = rec.data || rec;

            // Copy all fields except internal Odoo metadata
            const result = {};
            for (const [key, val] of Object.entries(data)) {
                // Skip Odoo internal fields and relational metadata
                if (!key.startsWith('_') && key !== 'id' && key !== 'display_name') {
                    result[key] = val;
                }
            }

            // Apply special handling for field_id (might be many2one tuple)
            result.field_id = this._extractId(result.field_id);

            // Ensure defaults for required fields
            result.sequence = result.sequence || 10;
            result.aggregation = result.aggregation || 'sum';

            return result;
        });
    }
}

export const widgetPreviewField = {
    component: WidgetPreviewField,
    supportedTypes: ["integer"],
};

registry.category("fields").add("widget_preview", widgetPreviewField);
