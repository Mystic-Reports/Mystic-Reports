/** @odoo-module **/

import {Component, markup} from "@odoo/owl";
import {fillPlaceholders, widgetPlaceholders} from "./placeholders";

/**
 * A widget that comes with its content: a text, or the line of a page break,
 * as its type says.
 */
export class DashboardStaticWidget extends Component {
    static template = "mystic_reports_dashboard.DashboardStaticWidget";
    static props = {
        widget: Object,
        // See `WidgetContext`
        widgetContext: Object,
    };

    get isPageBreak() {
        return this.props.widget.static_type === "page_break";
    }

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
                widgetPlaceholders(this.props.widget, this.props.widgetContext)
            )
        );
    }
}
