/** @odoo-module **/

/** Type sizes a table on paper is tried at, widest first, in points. */
const TYPE_SIZES = [8, 7, 6];

/**
 * Shrink every table under `root` until its columns stop running over.
 *
 * Paper gives a table the width it gives it: there is no scrollbar to reach
 * for and no column to drag wider, so a table of twenty columns has to be set
 * smaller than one of four. Measured rather than guessed, since how wide a
 * column needs to be is a matter of what is printed in it.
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
