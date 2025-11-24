/** @odoo-module **/

import { onWillStart, useState } from "@odoo/owl";
import { rpc } from "@web/core/network/rpc";

export function useWidgetData(widgetId) {
    const state = useState({
        data: null,
        loading: true,
        error: null,
    });

    onWillStart(async () => {
        try {
            const data = await rpc('/mystic_dashboard/widget_data', {
                widget_id: widgetId
            });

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
    });

    return state;
}
