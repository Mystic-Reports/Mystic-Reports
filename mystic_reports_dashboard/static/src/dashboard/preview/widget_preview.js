/** @odoo-module **/

import {Component, markup} from "@odoo/owl";
import {fillPlaceholders, fillText} from "../placeholders";
import {useWidgetPreview} from "./hooks/use_widget_preview";
import {widgetKinds} from "../widget_kinds";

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
    static props = {
        // The kind of widget previewed, a key of `widgetKinds`
        kind: String,
        widgetConfig: Object,
        // A dashboard period to draw for; empty for the widget's own
        period: {type: String, optional: true},
    };

    // What draws the widget, by its kind
    get previewComponent() {
        const kind = widgetKinds.get(this.props.kind);
        return kind.preview.component || kind.view;
    }

    // The widget reads its palette off itself, as on a dashboard
    get previewWidget() {
        return {...this.props.widgetConfig, palette: this.preview.data.palette};
    }

    setup() {
        this.preview = useWidgetPreview(
            this.props.kind,
            () => this.props.widgetConfig,
            () => this.props.period
        );
    }
}
