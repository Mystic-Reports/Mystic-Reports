/** @odoo-module **/

import {Component} from "@odoo/owl";

/**
 * @typedef {Object} AsyncState
 * @property {boolean} loading - Whether data is being fetched
 * @property {string|null} error - Error message if fetch failed
 * @property {Object|null} data - The fetched data
 */

/**
 * Wrapper component that handles loading/error states for async data.
 * Renders loading spinner while fetching, error alert on failure,
 * or the default slot content when data is available.
 *
 * @example
 * <DataStateWrapper state="state">
 *     <t t-set-slot="default">
 *         <ChartWidget widget="props.widget" data="state.data"/>
 *     </t>
 * </DataStateWrapper>
 */
export class DataStateWrapper extends Component {
    static template = "mystic_reports_dashboard.DataStateWrapper";

    static props = {
        /** @type {AsyncState} */
        state: {
            type: Object,
            shape: {
                loading: Boolean,
                error: {type: [String, {value: null}], optional: true},
                data: {type: [Object, {value: null}], optional: true},
            },
        },
        slots: Object,
    };

    /** @returns {Boolean} */
    get hasData() {
        const {loading, error, data} = this.props.state;
        return !loading && !error && data !== null;
    }
}
