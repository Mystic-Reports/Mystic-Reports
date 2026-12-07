/** @odoo-module **/

import {Component} from "@odoo/owl";

/**
 * @typedef {Object} AsyncState
 * @property {boolean} loading - Whether data is being fetched
 * @property {string|null} error - Error message if fetch failed
 * @property {Object|null} data - The fetched data
 */

/**
 * What a widget shows while its data are read: the skeleton while loading,
 * the error in a warning, and otherwise its default slot, which draws the
 * data (`WidgetContent` puts the kind's view there). Data of no records are
 * data: the slot draws them, as the kind decides (see `widgetKinds`).
 *
 * @example
 * <DataStateWrapper state="state">
 *     <t t-set-slot="default">
 *         <t t-component="view" widget="props.widget" data="state.data"/>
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
}
