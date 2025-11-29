/** @odoo-module **/

import {useEnv} from "@odoo/owl";
import {getColorByIndex} from "../utils/colors";

/**
 * Hook for consistent color binding across chart widgets.
 *
 * Returns a function that maps field values to colors, ensuring the same
 * value always gets the same color across all dashboard widgets.
 *
 * @returns {Function} Function that takes a value and returns its bound color
 */
export function useColorBinding() {
    const {colorBindings = {}} = useEnv();


    return (value) => {
        const key = String(value);
        if (colorBindings[key]) {
            return colorBindings[key];
        }

        const colorIndex = Object.keys(colorBindings).length;
        const color = getColorByIndex(colorIndex);
        colorBindings[key] = color;
        return color;
    };
}
