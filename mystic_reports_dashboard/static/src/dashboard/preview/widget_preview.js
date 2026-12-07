/** @odoo-module **/

import "../builtin_widget_kinds";
import {Component, markup, onWillUnmount, useEffect, useState} from "@odoo/owl";
import {fillPlaceholders, fillText} from "../placeholders";
import {WidgetContent} from "../widget_content";
import {makeWidgetContext} from "../widget_context";
import {useService} from "@web/core/utils/hooks";
import {widgetKinds} from "../widget_kinds";

// How long a form holds still before its preview is drawn again
const DEBOUNCE_MS = 500;

/**
 * A widget drawn from its form, unsaved, given with its data and a widget
 * context (see `WidgetContext`). The widget's model answers the data from
 * the form's values (`dashboard_preview`), once the kind's `preview.status`
 * says they are enough to draw.
 */
export class WidgetPreview extends Component {
    static template = "mystic_reports_dashboard.WidgetPreview";
    static components = {WidgetContent};
    static props = {
        // The kind of widget previewed, a key of `widgetKinds`
        kind: String,
        widgetConfig: Object,
        // A dashboard period to draw for; empty for the widget's own
        period: {type: String, optional: true},
    };

    setup() {
        this.orm = useService("orm");
        this.state = useState({
            // Counts the forms drawn; none yet at 0
            version: 0,
            // What comes with the data of the form drawn: the placeholders'
            // text for its title and note
            placeholders: null,
        });
        // The form drawn, as a widget with its data, and its widget context:
        // those of the last time the form held still
        this.drawn = null;
        // Counts the forms asked for: an answer to an earlier one is dropped
        this.asked = 0;
        let timer = null;
        onWillUnmount(() => {
            clearTimeout(timer);
            // An answer still on its way has nothing to be drawn in
            this.asked += 1;
        });
        useEffect(
            () => {
                clearTimeout(timer);
                if (this.status !== "complete") {
                    this.asked += 1;
                    this.drawn = null;
                    this.state.version = 0;
                    return;
                }
                const config = this.props.widgetConfig;
                const period = this.props.period;
                timer = setTimeout(() => this.draw(config, period), DEBOUNCE_MS);
            },
            () => [JSON.stringify(this.props.widgetConfig), this.props.period]
        );
    }

    get kind() {
        return widgetKinds.get(this.props.kind);
    }

    // How far the form is from a widget that can be drawn: "empty",
    // "partial" or "complete"
    get status() {
        return this.kind.preview.status(this.props.widgetConfig);
    }

    /**
     * Draw the form as it stands: a widget of its values, with the data its
     * model answers for them.
     *
     * @param {Object} config the widget as its form holds it
     * @param {String} [period] a dashboard period, empty for the widget's own
     */
    async draw(config, period) {
        const asked = ++this.asked;
        const widgetContext = makeWidgetContext({
            period: period ? {period, filter_type: "datetime"} : null,
        });
        let data = null;
        try {
            data = await this.orm.call(this.kind.model, "dashboard_preview", [config], {
                period: widgetContext.period,
            });
        } catch (error) {
            data = {error: `Failed to load data: ${error.message}`};
        }
        if (asked !== this.asked) {
            return;
        }
        this.drawn = {
            // Unsaved: the saved widget's id travels in the form's values
            // as `widget_id`, so nothing drawn here drills down into it.
            // The widget reads its palette off itself, as on a dashboard
            widget: {
                ...config,
                palette: data.palette,
                _kind: this.props.kind,
                _model: this.kind.model,
                _data: data,
            },
            widgetContext,
        };
        this.state.placeholders = data.placeholders;
        this.state.version += 1;
    }

    // As the dashboard shows it above the widget
    get title() {
        const {title, name} = this.props.widgetConfig;
        return fillText(title, this.state.placeholders) || name;
    }

    // The note is an Html field: sanitised by the server, trusted here
    get noteMarkup() {
        return markup(
            fillPlaceholders(this.props.widgetConfig.note, this.state.placeholders)
        );
    }
}
