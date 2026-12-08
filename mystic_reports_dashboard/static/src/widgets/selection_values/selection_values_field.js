/** @odoo-module **/

import {Component, onWillStart, onWillUpdateProps, useState} from "@odoo/owl";
import {registry} from "@web/core/registry";
import {standardFieldProps} from "@web/views/fields/standard_field_props";
import {useService} from "@web/core/utils/hooks";

/**
 * A Char field holding comma-separated values of a Selection field of
 * another model, named by two fields of the record (the model and the field
 * name, `options="{'model_field': ..., 'name_field': ...}"`): a checkbox per
 * value in edit, the labels in read.
 *
 * The options come from `fields_get`, so related and computed selections,
 * which have no reflected `ir.model.fields.selection` rows, are offered too.
 */
export class SelectionValuesField extends Component {
    static template = "mystic_reports_dashboard.SelectionValuesField";
    static props = {
        ...standardFieldProps,
        modelField: {type: String},
        nameField: {type: String},
    };

    setup() {
        this.orm = useService("orm");
        this.state = useState({options: []});
        onWillStart(() => this.loadOptions(this.props));
        onWillUpdateProps((nextProps) => {
            if (this.target(nextProps) !== this.target(this.props)) {
                return this.loadOptions(nextProps);
            }
            return undefined;
        });
    }

    target(props) {
        const model = props.record.data[props.modelField];
        const name = props.record.data[props.nameField];
        return model && name ? `${model}.${name}` : "";
    }

    async loadOptions(props) {
        const model = props.record.data[props.modelField];
        const name = props.record.data[props.nameField];
        if (!model || !name) {
            this.state.options = [];
            return;
        }
        const info = await this.orm.call(model, "fields_get", [[name], ["selection"]]);
        this.state.options = (info[name]?.selection || []).filter(
            (option) => option[0] !== false
        );
    }

    get values() {
        return (this.props.record.data[this.props.name] || "")
            .split(",")
            .map((value) => value.trim())
            .filter(Boolean);
    }

    get string() {
        const labels = new Map(this.state.options);
        return this.values.map((value) => labels.get(value) || value).join(", ");
    }

    /**
     * @param {String} value one of the selection's values, added or removed
     */
    toggle(value) {
        const chosen = new Set(this.values);
        if (chosen.has(value)) {
            chosen.delete(value);
        } else {
            chosen.add(value);
        }
        // In the selection's order, whatever the order of the clicks
        const values = this.state.options
            .map(([key]) => key)
            .filter((key) => chosen.has(key));
        this.props.record.update({[this.props.name]: values.join(",") || false});
    }
}

export const selectionValuesField = {
    component: SelectionValuesField,
    supportedTypes: ["char"],
    isEmpty: (record, fieldName) => !record.data[fieldName],
    extractProps: ({options}) => ({
        modelField: options.model_field,
        nameField: options.name_field,
    }),
};

registry.category("fields").add("dataviz_selection_values", selectionValuesField);
