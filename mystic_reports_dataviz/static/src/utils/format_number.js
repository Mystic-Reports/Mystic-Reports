/** @odoo-module **/

import {formatFloat, formatInteger} from "@web/views/fields/formatters";

/**
 * Format an aggregate for display, in the user's locale.
 *
 * Without a decimals setting a whole number prints as an integer and any
 * other value with two decimals. With one, every value prints that many
 * digits, trailing zeros included, so a column lines up.
 *
 * @param {Number} value
 * @param {String|Number|false} [decimals] "0".."3" as the measure stores it
 * @returns {String}
 */
export function formatNumber(value, decimals) {
    if (decimals === undefined || decimals === null || decimals === false || decimals === "") {
        return Number.isInteger(value) ? formatInteger(value) : formatFloat(value);
    }
    return formatFloat(value, {digits: [false, Number(decimals)]});
}
