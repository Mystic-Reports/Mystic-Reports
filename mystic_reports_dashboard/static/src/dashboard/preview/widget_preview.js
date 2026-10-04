/** @odoo-module **/

import {ChartWidget} from "../components/chart_widget";
import {Component} from "@odoo/owl";
import {StatCardWidget} from "../components/stat_card_widget";
import {TableWidget} from "../components/table_widget";
import {useWidgetPreview} from "./hooks/use_widget_preview";

export class WidgetPreview extends Component {
    static template = "mystic_reports_dashboard.WidgetPreview";
    static components = {ChartWidget, TableWidget, StatCardWidget};
    static props = {
        widgetConfig: Object,
        // A dashboard period to draw for; empty for the widget's own
        period: {type: String, optional: true},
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
        this.preview = useWidgetPreview(
            () => this.props.widgetConfig,
            () => this.props.period
        );
    }
}
