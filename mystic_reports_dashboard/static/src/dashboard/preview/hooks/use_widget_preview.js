/** @odoo-module **/

import {onWillUnmount, useEffect, useState} from "@odoo/owl";
import {loadBundle} from "@web/core/assets";
import {rpc} from "@web/core/network/rpc";

/**
 * @typedef {Object} PreviewOptions
 * @property {number} [debounceMs=500] - Debounce delay in milliseconds
 */

/**
 * @typedef {Object} PreviewState
 * @property {Object|null} data - Preview data from server, only while it is
 *   data of the kind the current config asks for
 * @property {boolean} loading - Whether preview is being fetched
 * @property {string|null} error - Error message if fetch failed
 * @property {'empty'|'partial'|'complete'} configStatus - Current config completeness
 * @property {Function} refresh - Manually trigger preview refresh
 */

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
 * Hook for live widget preview with debounced fetching.
 * Validates config completeness before making RPC calls.
 *
 * @param {Function} getConfig - Returns current widget configuration object
 * @param {Function} [getPeriod] - Returns the dashboard period to draw for,
 *   empty for the widget's own
 * @param {PreviewOptions} [options] - Hook options
 * @returns {PreviewState}
 */
export function useWidgetPreview(getConfig, getPeriod = () => "", options = {}) {
    const {debounceMs = 500} = options;

    const state = useState({
        data: null, loading: false, error: null, configStatus: 'empty',
        // The kind of widget the data was fetched for: the form re-renders
        // with a new widget type before the data for it arrives, and a chart
        // handed a table's data crashes
        dataType: null,
    });

    let debounceTimer = null;
    let currentRequestId = 0;

    onWillUnmount(() => {
        if (debounceTimer) {
            clearTimeout(debounceTimer);
        }
    });

    async function fetchPreview(config, period) {
        const requestId = ++currentRequestId;

        state.loading = true;
        state.error = null;

        try {
            const widgetType = getWidgetType(config);
            const [data] = await Promise.all([
                rpc('/mystic_dashboard/widget_preview', {
                    widget_config: config,
                    period: period || null,
                }),
                // A form opened on a table has no Chart.js until it is turned
                // into a chart
                widgetType === 'chart' ? loadBundle("web.chartjs_lib") : null,
            ]);

            // Only update if this is still the latest request
            if (requestId === currentRequestId) {
                if (data.error) {
                    state.error = data.error;
                    state.data = null;
                } else {
                    state.data = data;
                    state.dataType = widgetType;
                    state.error = null;
                }
            }
        } catch (error) {
            if (requestId === currentRequestId) {
                state.error = `Preview failed: ${error.message}`;
                state.data = null;
            }
        } finally {
            if (requestId === currentRequestId) {
                state.loading = false;
            }
        }
    }

    function updatePreview() {
        const config = getConfig();

        state.configStatus = getConfigStatus(config);

        if (state.configStatus !== 'complete') {
            state.data = null;
            state.loading = false;
            state.error = null;
            return;
        }

        // Debounce the actual fetch
        if (debounceTimer) {
            clearTimeout(debounceTimer);
        }

        const period = getPeriod();
        debounceTimer = setTimeout(() => {
            fetchPreview(config, period);
        }, debounceMs);
    }

    // UseEffect runs AFTER render when config or period changes
    useEffect(() => {
        updatePreview();
    }, () => [JSON.stringify(getConfig()), getPeriod()]);

    return {
        get data() {
            return state.dataType === getWidgetType(getConfig()) ? state.data : null;
        }, get loading() {
            return state.loading;
        }, get error() {
            return state.error;
        }, get configStatus() {
            return state.configStatus;
        }, refresh: updatePreview,
    };
}
