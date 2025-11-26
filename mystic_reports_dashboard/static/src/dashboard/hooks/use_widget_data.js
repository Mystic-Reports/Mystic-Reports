/** @odoo-module **/

import {onWillStart, useComponent, useEffect, useState} from "@odoo/owl";
import {rpc} from "@web/core/network/rpc";
import {serializeDateTime} from "@web/core/l10n/dates";

export function useWidgetData(widgetId) {
    const component = useComponent();
    const state = useState({
        data: null,
        loading: true,
        error: null,
    });

    async function loadData() {
        state.loading = true;
        try {
            const config = component.props.dashboardConfig;
            const params = {widget_id: widgetId};
            if (config) {
                params.dashboard_period = config.period;

                if (config.period === 'custom') {
                    params.dashboard_custom_start = config.customStart ? serializeDateTime(config.customStart) : null;
                    params.dashboard_custom_end = config.customEnd ? serializeDateTime(config.customEnd) : null;
                }
            }
            const data = await rpc('/mystic_dashboard/widget_data', params);

            if (data.error) {
                state.error = data.error;
            } else {
                state.data = data;
            }
        } catch (error) {
            state.error = `Failed to load data: ${error.message}`;
        } finally {
            state.loading = false;
        }
    }

    useEffect(() => {
        if (state.data !== null || state.error !== null) {
            loadData();
        }
    }, () => [
        component.props.dashboardConfig?.period,
        component.props.dashboardConfig?.customStart,
        component.props.dashboardConfig?.customEnd,
    ]);

    onWillStart(async () => {
        loadData();
    });

    return state;
}
