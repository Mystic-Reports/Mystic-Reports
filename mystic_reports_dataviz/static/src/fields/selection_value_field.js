/** @odoo-module **/

import {SelectionField, selectionField} from "@web/views/fields/selection/selection_field";
import {onWillStart, onWillUpdateProps, useState} from "@odoo/owl";
import {registry} from "@web/core/registry";
import {useService} from "@web/core/utils/hooks";

/**
 * A Char field edited as a select whose options are the selection of a
 * field of another model, named by two fields of the record (the model and
 * the field name, `options="{'model_field': ..., 'name_field': ...}"`).
 *
 * The options come from `fields_get`, so related and computed selections,
 * which have no reflected `ir.model.fields.selection` rows, are offered too.
 */
export class SelectionValueField extends SelectionField {
    static props = {
        ...SelectionField.props,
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

    get options() {
        return this.state.options;
    }

    get string() {
        const value = this.props.record.data[this.props.name];
        const option = this.options.find((candidate) => candidate[0] === value);
        return option ? option[1] : value || "";
    }

    get value() {
        return this.props.record.data[this.props.name] || false;
    }

    onChange(ev) {
        this.props.record.update(
            {[this.props.name]: JSON.parse(ev.target.value)},
            {save: this.props.autosave}
        );
    }
}

export const selectionValueField = {
    ...selectionField,
    component: SelectionValueField,
    supportedTypes: ["char"],
    isEmpty: (record, fieldName) => !record.data[fieldName],
    extractProps(fieldInfo, dynamicInfo) {
        return {
            ...selectionField.extractProps(fieldInfo, dynamicInfo),
            modelField: fieldInfo.options.model_field,
            nameField: fieldInfo.options.name_field,
        };
    },
};

registry.category("fields").add("dataviz_selection_value", selectionValueField);

/**
 * The same, holding several values separated by commas: a multiple select
 * in edit, the labels joined in read.
 */
export class SelectionValuesField extends SelectionValueField {
    static template = "mystic_reports_dataviz.SelectionValuesField";

    get values() {
        return (this.props.record.data[this.props.name] || "")
            .split(",")
            .map((value) => value.trim())
            .filter(Boolean);
    }

    get string() {
        const labels = new Map(this.options);
        return this.values.map((value) => labels.get(value) || value).join(", ");
    }

    onChange(ev) {
        const selected = [...ev.target.selectedOptions].map((option) => option.value);
        this.props.record.update(
            {[this.props.name]: selected.join(",") || false},
            {save: this.props.autosave}
        );
    }
}

export const selectionValuesField = {
    ...selectionValueField,
    component: SelectionValuesField,
};

registry.category("fields").add("dataviz_selection_values", selectionValuesField);
