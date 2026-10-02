/** @odoo-module **/

/** Type sizes a table on paper is tried at, largest first, in points. */
const TYPE_SIZES = [8, 7, 6];

/**
 * Shrink the type of every table under `root` until it fits its container:
 * paper has no scrollbar for what does not fit.
 *
 * @param {HTMLElement} root
 */
export function fitPaperTables(root) {
    for (const table of root.querySelectorAll(".mystic-table")) {
        const room = table.parentElement;
        for (const size of TYPE_SIZES) {
            table.style.fontSize = `${size}pt`;
            if (table.scrollWidth <= room.clientWidth) {
                break;
            }
        }
    }
}
