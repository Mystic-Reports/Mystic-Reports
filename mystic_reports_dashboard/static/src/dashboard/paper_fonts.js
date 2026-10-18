/** @odoo-module **/

// Declared in paper.scss, in the weights paper is set in
const PAPER_FACES = ["400", "500", "700"].map((weight) => `${weight} 8pt "Mystic Paper"`);

/**
 * Load the faces paper is set in. A browser fetches a font only once some text
 * needs it, which is after the tables were fitted and the charts drawn with
 * whatever font stood in for it; paper is drawn once this resolves. A face
 * that fails to load leaves the fallback in its place.
 *
 * @returns {Promise}
 */
export function loadPaperFonts() {
    return Promise.all(PAPER_FACES.map((face) => document.fonts.load(face))).catch(
        (error) => console.warn("The paper's font did not load:", error)
    );
}

/**
 * The font family of paper, for text a canvas draws itself; null off paper,
 * where a chart keeps its own.
 *
 * @param {HTMLElement} element
 * @returns {String|null}
 */
export function paperFontFamily(element) {
    return element?.closest(".o_mystic_paper") ? getComputedStyle(element).fontFamily : null;
}
