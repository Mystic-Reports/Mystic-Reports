/** @odoo-module **/

import {Component, markup} from "@odoo/owl";
import {fillPlaceholders, fillText} from "../placeholders";
import {ChartWidget} from "../components/chart_widget";
import {StatCardWidget} from "../components/stat_card_widget";
import {TableWidget} from "../components/table_widget";
import {useWidgetPreview} from "./hooks/use_widget_preview";

export class WidgetPreview extends Component {

    // As the dashboard shows it above the widget
    get title() {
        const {title, name} = this.props.widgetConfig;
        return fillText(title, this.preview.data?.placeholders) || name;
    }

    // The note is an Html field: sanitised by the server, trusted here
    get noteMarkup() {
        return markup(
            fillPlaceholders(this.props.widgetConfig.note, this.preview.data?.placeholders)
        );
    }
    static template = "mystic_reports_dashboard.WidgetPreview";
    static components = {ChartWidget, TableWidget, StatCardWidget};
    static props = {
        widgetConfig: Object,
        // A dashboard period to draw for; empty for the widget's own
        period: {type: String, optional: true},
    };

    // The chart reads its palette off the widget, as on a dashboard
    get chartWidget() {
        return {...this.props.widgetConfig, palette: this.preview.data.palette};
    }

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
