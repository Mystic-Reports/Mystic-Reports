/** @odoo-module **/

/**
 * Colours for the categories and series of a chart.
 *
 * A value gets the same colour on every chart, dashboard, print page and
 * preview, with no state shared between them: its colour is a function of
 * the value. A colour set on a group set line wins; otherwise a hash of the
 * raw value picks a hue, and two values hashing to the same hue in one chart
 * are told apart by lightness first (the hue's lighter and darker steps),
 * then by the next hue. Past 24 values colours repeat, but never on two
 * neighbouring items. Others and Not set are always the neutral.
 *
 * The palette is the design system's: light values here as fallbacks, dark
 * values as `--mystic-chart-*` properties the dark bundle declares.
 */

const HUES = 8;
// Hue-major: slots 1-8 base, 9-16 lighter, 17-24 darker
const LIGHT_PALETTE = [
    "#2a78d6",
    "#eb6834",
    "#1baf7a",
    "#eda100",
    "#e87ba4",
    "#008300",
    "#4a3aa7",
    "#e34948",
    "#005cb8",
    "#cb4b0c",
    "#009163",
    "#c88805",
    "#c95f89",
    "#006500",
    "#6156c5",
    "#c3272d",
    "#4894f5",
    "#a43800",
    "#01724d",
    "#a56f00",
    "#ab446e",
    "#329f2e",
    "#7a72e3",
    "#9f0117",
];
const LIGHT_NEUTRAL = "#8c8c87";

/**
 * The palette as the element's theme resolves it.
 *
 * @param {HTMLElement|null} el
 * @returns {{series: String[], neutral: String}}
 */
export function resolveChartPalette(el) {
    const styles = el ? getComputedStyle(el) : null;
    const read = (name, fallback) => {
        const value = styles ? styles.getPropertyValue(name).trim() : "";
        return value || fallback;
    };
    return {
        series: LIGHT_PALETTE.map((fallback, index) =>
            read(`--mystic-chart-${index + 1}`, fallback)
        ),
        neutral: read("--mystic-chart-neutral", LIGHT_NEUTRAL),
    };
}

/**
 * Whether a raw value stands for the rest: Others, or no value at all.
 *
 * @param {*} raw
 * @returns {Boolean}
 */
function isNeutral(raw) {
    if (raw === false || raw === null || raw === undefined || raw === "") {
        return true;
    }
    return typeof raw === "object" && !Array.isArray(raw) && "others_of" in raw;
}

/**
 * The string a value is hashed by: a record by its id, so renaming it keeps
 * its colour and translations do not change it.
 *
 * @param {*} raw
 * @returns {String}
 */
function colorKey(raw) {
    return Array.isArray(raw) ? String(raw[0]) : String(raw);
}

/**
 * FNV-1a over the key, folded onto the hues.
 *
 * @param {String} key
 * @param {Number} size
 * @returns {Number}
 */
function preferredHue(key, size) {
    let hash = 0x811c9dc5;
    for (let i = 0; i < key.length; i++) {
        hash ^= key.charCodeAt(i);
        hash = Math.imul(hash, 0x01000193) >>> 0;
    }
    return hash % size;
}

/**
 * The palette slots to try for a hue, best first: its own three steps, then
 * the next hue's, and so on round the wheel.
 *
 * @param {Number} hue
 * @param {Number} steps Slots per hue
 * @returns {Number[]}
 */
function candidateSlots(hue, steps) {
    const slots = [];
    for (let offset = 0; offset < HUES; offset++) {
        const h = (hue + offset) % HUES;
        for (let step = 0; step < steps; step++) {
            slots.push(h + step * HUES);
        }
    }
    return slots;
}

/**
 * Colours for the values of one chart, in their order.
 *
 * @param {Array} raws Raw values, as the chart data carries them
 * @param {Array} explicit A colour per value, or a falsy entry, from the slot's group set
 * @param {{series: String[], neutral: String}} palette
 * @returns {String[]}
 */
export function assignColors(raws, explicit, palette) {
    const colors = new Array(raws.length);
    const taken = new Set();
    // Explicit colours first: they are what the palette must avoid
    raws.forEach((raw, index) => {
        const color = explicit && explicit[index];
        if (color) {
            colors[index] = color;
            taken.add(color.toLowerCase());
        } else if (isNeutral(raw)) {
            colors[index] = palette.neutral;
        }
    });
    const steps = palette.series.length / HUES;
    raws.forEach((raw, index) => {
        if (colors[index]) {
            return;
        }
        const candidates = candidateSlots(preferredHue(colorKey(raw), HUES), steps).map(
            (slot) => palette.series[slot]
        );
        const previous = index > 0 ? colors[index - 1] : null;
        // A free colour; failing that, any colour but the neighbour's
        const color =
            candidates.find((c) => !taken.has(c.toLowerCase())) ||
            candidates.find((c) => c !== previous) ||
            candidates[0];
        colors[index] = color;
        taken.add(color.toLowerCase());
    });
    return colors;
}
