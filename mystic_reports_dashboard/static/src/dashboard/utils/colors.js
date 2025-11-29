/** @odoo-module **/

/**
 * Standard 16-color palette for chart widgets.
 * Provides consistent coloring across dashboard widgets.
 */
export const COLOR_PALETTE = [
    '#1f77b4', // Blue
    '#ff7f0e', // Orange
    '#2ca02c', // Green
    '#d62728', // Red
    '#9467bd', // Purple
    '#8c564b', // Brown
    '#e377c2', // Pink
    '#7f7f7f', // Gray
    '#bcbd22', // Olive
    '#17becf', // Cyan
    '#aec7e8', // Light blue
    '#ffbb78', // Light orange
    '#98df8a', // Light green
    '#ff9896', // Light red
    '#c5b0d5', // Light purple
    '#c49c94', // Light brown
];

/**
 * Get color from palette by index.
 * Wraps around if index exceeds palette length.
 */
export function getColorByIndex(index) {
    return COLOR_PALETTE[index % COLOR_PALETTE.length];
}
