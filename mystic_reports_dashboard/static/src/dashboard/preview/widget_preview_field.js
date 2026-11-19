/** @odoo-module **/

import {Component, useState} from "@odoo/owl";
import {serializeDate, serializeDateTime} from "@web/core/l10n/dates";
import {PERIOD_OPTIONS} from "../periods";
import {WidgetPreview} from "./widget_preview";
import {previewKindOf} from "../widget_kinds";
import {registry} from "@web/core/registry";
import {standardFieldProps} from "@web/views/fields/standard_field_props";

/**
 * A form record's values as JSON: many2ones as ids, lines as their values,
 * dates serialized.
 *
 * @param {Object} record
 * @returns {Object}
 */
function serializeRecord(record) {
    const values = {};
    for (const [name, value] of Object.entries(record.data)) {
        const type = record.fields[name]?.type;
        if (value === false || value === null || value === undefined) {
            values[name] = false;
        } else if (type === "many2one") {
            // [id, name], or {id, display_name}
            values[name] = Array.isArray(value) ? value[0] : value.id;
        } else if (type === "one2many") {
            values[name] = value.records.map(serializeRecord);
        } else if (type === "many2many") {
            values[name] = value.currentIds;
        } else if (type === "date") {
            values[name] = serializeDate(value);
        } else if (type === "datetime") {
            values[name] = serializeDateTime(value);
        } else {
            values[name] = value;
        }
    }
    values.id = record.resId || false;
    return values;
}

export class WidgetPreviewField extends Component {
    static template = "mystic_reports_dashboard.WidgetPreviewField";
    static components = {WidgetPreview};
    static props = {...standardFieldProps};

    setup() {
        this.periodOptions = PERIOD_OPTIONS;
        // The period the preview is drawn for, as a dashboard's would be;
        // empty for the widget's own
        this.state = useState({period: ""});
    }

    onPeriodChange(ev) {
        this.state.period = ev.target.value;
    }

    // The kind of widget the form edits, by its model
    get kind() {
        return previewKindOf(this.props.record.resModel);
    }

    /**
     * The widget as its form holds it, for the server to build an unsaved
     * record from; the saved widget's id travels apart, so the preview's
     * chart does not drill down into the saved widget.
     */
    get widgetConfig() {
        const {id, ...config} = serializeRecord(this.props.record);
        return {...config, widget_id: id};
    }
}

export const widgetPreviewField = {
    component: WidgetPreviewField,
    supportedTypes: ["integer"],
};

registry.category("fields").add("widget_preview", widgetPreviewField);
