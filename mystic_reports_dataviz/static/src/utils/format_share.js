/** @odoo-module **/

import {formatPercentage} from "@web/views/fields/formatters";

// Below this a whole percent carries a single significant digit at most, so
// the decimal is kept there and dropped everywhere else
const ONE_DECIMAL_BELOW = 5;

/**
 * Format a share for display: whole percents, one decimal under 5%.
 *
 * The threshold is applied to the share rounded to one decimal, so 4.96
 * reads "5%" like 5.02 does, not "5.0%". Shares travel as 0-100;
 * formatPercentage takes a fraction.
 *
 * @param {Number} share 0-100 (past either end when a base holds negatives)
 * @returns {String} in the user's locale
 */
export function formatShare(share) {
    const rounded = Math.round(Math.abs(share) * 10) / 10;
    const decimals = rounded < ONE_DECIMAL_BELOW ? 1 : 0;
    return formatPercentage(share / 100, {digits: [false, decimals]});
}
