/** @odoo-module **/

import {Component} from "@odoo/owl";
import {registry} from "@web/core/registry";
import {standardFieldProps} from "@web/views/fields/standard_field_props";
import {useInputField} from "@web/views/fields/input_field_hook";

/**
 * A colour code as typed, as it is stored: `#rrggbb` in lower case. The hash
 * is optional and a three-digit code is spelled out.
 *
 * @param {String} text
 * @returns {String|false}
 */
export function parseColorCode(text) {
    const code = text.trim().replace(/^#/, "").toLowerCase();
    if (!code) {
        return false;
    }
    const full = code.length === 3 ? [...code].map((digit) => digit + digit).join("") : code;
    if (!/^[0-9a-f]{6}$/.test(full)) {
        throw new Error(`Not a colour code: ${text}`);
    }
    return `#${full}`;
}

/**
 * A colour, picked from the swatch or typed as its code, e.g. #c9daf8.
 */
export class ColorCodeField extends Component {
    static template = "mystic_reports_dashboard.ColorCodeField";
    static props = {...standardFieldProps};

    setup() {
        useInputField({getValue: () => this.color, parse: parseColorCode});
    }

    get color() {
        return this.props.record.data[this.props.name] || "";
    }

    // Only a colour code is put into the swatch's style
    get swatch() {
        return /^#[0-9a-f]{6}$/i.test(this.color) ? this.color : "";
    }

    onPick(ev) {
        this.props.record.update({[this.props.name]: ev.target.value});
    }
}

registry.category("fields").add("mystic_color", {
    component: ColorCodeField,
    supportedTypes: ["char"],
});
