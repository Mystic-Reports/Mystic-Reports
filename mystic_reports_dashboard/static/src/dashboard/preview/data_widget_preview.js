/** @odoo-module **/

import {ChartWidget} from "../components/chart_widget";
import {Component} from "@odoo/owl";
import {StatCardWidget} from "../components/stat_card_widget";
import {TableWidget} from "../components/table_widget";

// Required fields configuration - mirrors backend validation exactly
// - Strings: always required
// - Functions: conditional, return field name or null
const REQUIRED_FIELDS = {
    chart: [
        'x_axis_field_id',
        // Date interval required when x_axis_type is date
        (config) => config.x_axis_type === 'date' ? 'x_axis_interval' : null,
        // Measure required when aggregation is NOT count
        (config) => config.y_axis_aggregation && config.y_axis_aggregation !== 'count' ? 'y_axis_measure_id' : null,
    ],
    // At least one column
    simple_table: ['table_field_ids'],
    // At least one dimension (measures optional)
    pivot_table: ['pivot_dimension_ids'],
    stat_card: [
        // Measure required when aggregation is NOT count
        (config) => config.y_axis_aggregation && config.y_axis_aggregation !== 'count' ? 'y_axis_measure_id' : null,
    ],
};

/**
 * The kind of data a data widget's configuration asks for.
 *
 * @param {Object} config the widget as its form holds it
 * @returns {String|null} "chart", "stat_card", "simple_table" or "pivot_table"
 */
function getWidgetType(config) {
    if (config.widget_type === 'chart') return 'chart';
    if (config.widget_type === 'stat_card') return 'stat_card';
    if (config.widget_type === 'table') {
        return config.table_mode === 'pivot' ? 'pivot_table' : 'simple_table';
    }
    return null;
}

function getRequiredFields(config) {
    const widgetType = getWidgetType(config);
    if (!widgetType) return [];

    const rules = REQUIRED_FIELDS[widgetType] || [];
    return rules
        .map(rule => typeof rule === 'function' ? rule(config) : rule)
        .filter(Boolean);
}

function isFieldFilled(config, field) {
    const value = config[field];
    if (Array.isArray(value)) return value.length > 0;
    return value !== null && value !== undefined && value !== false;
}

/**
 * How far a data widget's configuration is from being drawn.
 *
 * @param {Object} config the widget as its form holds it
 * @returns {'empty'|'partial'|'complete'}
 */
function getConfigStatus(config) {

    const widgetType = getWidgetType(config);

    if (!widgetType) return 'empty';

    const required = getRequiredFields(config);
    const filled = required.filter(field => isFieldFilled(config, field));
    if (filled.length === 0) return 'empty';
    if (filled.length < required.length) return 'partial';
    return 'complete';
}

/** A data widget's preview: a chart, a table or a card, as its type says. */
export class DataWidgetPreview extends Component {
    static template = "mystic_reports_dashboard.DataWidgetPreview";
    static components = {ChartWidget, TableWidget, StatCardWidget};
    static props = {
        widget: Object,
        data: Object,
    };
}

/**
 * What the widget form's preview needs to know of a data widget (see
 * `widgetKinds`).
 */
export const dataWidgetPreview = {
    component: DataWidgetPreview,
    dataType: getWidgetType,
    status: getConfigStatus,
};
