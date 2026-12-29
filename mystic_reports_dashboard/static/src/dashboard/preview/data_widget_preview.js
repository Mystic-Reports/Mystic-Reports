/** @odoo-module **/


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
    // A figure counts the records unless told otherwise
    number: [
        'model_id',
        (config) => ['count', 'share'].includes(config.number_aggregation) ? null : 'number_measure_id',
        (config) => config.number_aggregation === 'share' ? 'number_condition' : null,
    ],
    // At least one column
    simple_table: ['table_field_ids'],
    // Without measures it counts, without dimensions it counts every record
    pivot_table: ['model_id'],
};

/**
 * The kind of data a data widget's configuration asks for.
 *
 * @param {Object} config the widget as its form holds it
 * @returns {String|null} "chart", "number", "simple_table" or "pivot_table"
 */
function getWidgetType(config) {
    if (config.widget_type === 'chart') return 'chart';
    if (config.widget_type === 'number') return 'number';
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

/**
 * What the widget form's preview needs to know of a data widget (see
 * `widgetKinds`).
 */
export const dataWidgetPreview = {
    status: getConfigStatus,
};
