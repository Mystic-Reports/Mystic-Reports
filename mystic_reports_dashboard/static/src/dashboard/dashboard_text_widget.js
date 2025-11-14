/** @odoo-module **/

import {Component, markup} from "@odoo/owl";

export class DashboardTextWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardTextWidget";
    static props = {
        widget: Object,
    };

    get textStyleClass() {
        const styleMap = {
            'heading_1': 'h1',
            'heading_2': 'h2',
            'heading_3': 'h3',
            'paragraph': 'p',
            'small': 'small',
        };
        return styleMap[this.props.widget.text_style] || 'h2';
    }

    get textAlignClass() {
        const alignMap = {
            'left': 'text-start',
            'center': 'text-center',
            'right': 'text-end',
        };
        return alignMap[this.props.widget.text_align] || 'text-start';
    }

    get textContent() {
        const htmlContent = this.props.widget.text_content || '';
        // Return markup-wrapped HTML for safe rendering
        // Odoo backend sanitizes HTML, so this is safe
        return markup(htmlContent);
    }
}
