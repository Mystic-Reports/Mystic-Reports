/** @odoo-module */

import { Component } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";
import { MilsymbolHelper } from "../utils/milsymbol_helper.esm";

export class SidcIconField extends Component {
    static template = "mystic_maps.SidcIconField";
    static props = {
        ...standardFieldProps,
    };

    setup() {
        this.helper = new MilsymbolHelper();
    }

    /**
     * @returns {String|null} SVG data URI for the SIDC icon
     */
    get iconSrc() {
        const sidc = this.props.record.data[this.props.name];
        if (!sidc || sidc.length !== 20 || !MilsymbolHelper.isAvailable()) {
            return null;
        }
        return this.helper.getDataUri(sidc, { size: 30 });
    }
}

export const sidcIconField = {
    component: SidcIconField,
    supportedTypes: ["char"],
};

registry.category("fields").add("sidc_icon", sidcIconField);
