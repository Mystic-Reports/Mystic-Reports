/** @odoo-module **/

/**
 * Odoo color palette for chart widgets.
 * Combines primary and secondary colors (52+ total) from Odoo's data visualization system.
 * Used for tags, kanban cards, calendar events, and chart views.
 */
export const COLOR_PALETTE = [
    // Primary Colors ($o-colors) - 12 colors
    '#a2a2a2', // Gray
    '#ee2d2d', // Red
    '#dc8534', // Orange
    '#e8bb1d', // Yellow
    '#5794dd', // Blue
    '#9f628f', // Purple
    '#db8865', // Peach
    '#41a9a2', // Teal
    '#304be0', // Dark Blue
    '#ee2f8a', // Pink
    '#61c36e', // Green
    '#9872e6', // Lavender

    // Secondary Colors ($o-colors-secondary) - 40+ colors
    '#aa4b6b',
    '#30C381',
    '#97743a',
    '#F7CD1F',
    '#4285F4',
    '#8E24AA',
    '#D6145F',
    '#173e43',
    '#348F50',
    '#AA3A38',
    '#795548',
    '#5e0231',
    '#6be585',
    '#999966',
    '#e9d362',
    '#b56969',
    '#bdc3c7',
    '#649173',
    '#e67e22',
    '#95a5a6',
    '#34495e',
    '#2ecc71',
    '#3498db',
    '#9b59b6',
    '#1abc9c',
    '#f39c12',
    '#c0392b',
    '#16a085',
    '#27ae60',
    '#2980b9',
    '#8e44ad',
    '#f1c40f',
    '#e74c3c',
    '#ecf0f1',
    '#7f8c8d',
    '#d35400',
    '#c39bd3',
    '#aed6f1',
    '#a9dfbf',
    '#f9e79f',
    '#f5b7b1',
];

/**
 * Get color from palette by index.
 * Wraps around if index exceeds palette length.
 */
export function getColorByIndex(index) {
    return COLOR_PALETTE[index % COLOR_PALETTE.length];
}
