/** @odoo-module **/

import {ChartWidget} from "../components/chart_widget";

/**
 * Whether a source is enough to be drawn: the server leaves out the others.
 *
 * @param {Object} source a line of the form's sources
 * @returns {Boolean}
 */
function isDrawable(source) {
    return Boolean(
        source.model_id &&
            source.date_field_id &&
            (source.aggregation === "count" || source.measure_field_id)
    );
}

/**
 * How far a multi-source widget's configuration is from being drawn: it is
 * drawn once one of its sources can be.
 *
 * @param {Object} config the widget as its form holds it
 * @returns {'empty'|'partial'|'complete'}
 */
function getConfigStatus(config) {
    const sources = config.data_source_ids || [];
    if (!sources.length) {
        return "empty";
    }
    return sources.some(isDrawable) ? "complete" : "partial";
}

/**
 * What the widget form's preview needs to know of a multi-source widget (see
 * `widgetKinds`): it is always a chart.
 */
export const multiWidgetPreview = {
    component: ChartWidget,
    dataType: () => "chart",
    status: getConfigStatus,
};
