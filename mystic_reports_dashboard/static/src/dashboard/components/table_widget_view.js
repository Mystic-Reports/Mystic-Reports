/** @odoo-module **/

import {Component, useEffect} from "@odoo/owl";
import {useWidgetData} from "../hooks/use_widget_data";
import {TableWidget} from "./table_widget";
import {DataStateWrapper} from "./data_state_wrapper";

export class TableWidgetView extends Component {
    static template = "mystic_reports_dashboard.TableWidgetView";
    static components = {TableWidget, DataStateWrapper};
    static props = {
        widget: Object,
        dashboardConfig: Object,
        onMismatchChange: {type: Function, optional: true},
    };

    setup() {
        this.state = useWidgetData(this.props.widget.id);

        useEffect(
            () => {
                // Only show mismatch for custom periods with explicit date/datetime selection
                const isCustomPeriod = this.props.dashboardConfig?.period === 'custom';
                const hasMismatch = isCustomPeriod && (this.state.data?.has_period_type_mismatch || false);
                this.props.onMismatchChange?.(hasMismatch);
            },
            () => [
                this.state.data?.has_period_type_mismatch,
                this.props.dashboardConfig?.period
            ]
        );
    }

    get hasMismatch() {
        return this.state.data?.has_period_type_mismatch || false;
    }
}
