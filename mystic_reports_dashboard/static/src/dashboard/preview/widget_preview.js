/** @odoo-module **/

import {Component, onWillStart} from "@odoo/owl";
import {ChartWidget} from "../components/chart_widget";
import {StatCardWidget} from "../components/stat_card_widget";
import {TableWidget} from "../components/table_widget";
import {loadBundle} from "@web/core/assets";
import {useWidgetPreview} from "./hooks/use_widget_preview";

export class WidgetPreview extends Component {
    static template = "mystic_reports_dashboard.WidgetPreview";
    static components = {ChartWidget, TableWidget, StatCardWidget};
    static props = {
        widgetConfig: Object,
    };

    get widgetType() {
        return this.props.widgetConfig.widget_type;
    }

    get showChart() {
        return this.widgetType === 'chart' && this.preview.data;
    }

    get showTable() {
        return this.widgetType === 'table' && this.preview.data;
    }

    get showStatCard() {
        return this.widgetType === 'stat_card' && this.preview.data;
    }

    setup() {
        this.preview = useWidgetPreview(() => this.props.widgetConfig);

        // Load Chart.js if needed for chart previews
        onWillStart(async () => {
            if (this.props.widgetConfig.widget_type === 'chart') {
                await loadBundle("web.chartjs_lib");
            }
        });
    }
}
