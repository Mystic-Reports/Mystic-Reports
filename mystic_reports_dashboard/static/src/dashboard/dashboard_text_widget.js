/** @odoo-module **/

import {Component, markup} from "@odoo/owl";
import {fillPlaceholders, widgetPlaceholders} from "./placeholders";

export class DashboardTextWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardTextWidget";
    static props = {
        widget: Object,
        dashboardConfig: {type: Object, optional: true},
    };

    // The element the text style is written as
    get tag() {
        const styleMap = {
            'heading_1': 'h1',
            'heading_2': 'h2',
            'heading_3': 'h3',
            'paragraph': 'p',
            'small': 'small',
        };
        return styleMap[this.props.widget.text_style] || 'h2';
    }

    get textClass() {
        const alignMap = {
            'left': 'text-start',
            'center': 'text-center',
            'right': 'text-end',
        };
        const styleClass = {p: 'mb-0', small: 'text-muted'}[this.tag];
        const align = alignMap[this.props.widget.text_align] || 'text-start';
        return styleClass ? `${styleClass} ${align}` : align;
    }

    get textContent() {
        // Odoo backend sanitizes HTML, so this is safe
        return markup(
            fillPlaceholders(
                this.props.widget.text_content,
                widgetPlaceholders(this.props.widget, this.props.dashboardConfig)
            )
        );
    }
}
