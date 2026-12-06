/** @odoo-module **/

/**
 * Colours for the categories and series of a chart.
 *
 * A colour set on a group set line wins; Others and Not set are the neutral.
 * On a categorical palette a value's colour is a function of the value, so
 * it is the same on every chart drawn with that palette: the value ranks the
 * palette's hues by rendezvous hashing and takes the first free colour, every
 * hue before any hue's lighter and darker steps. The values of a chart take
 * their colours in the order of their keys, not the chart's, so a chart
 * reordering them, as a pie does by size, gives each the same. On the design
 * system's palette yellow, the faintest on a light surface, is ranked after
 * the other hues. Adding a colour to a palette moves only the values it now
 * wins, removing one only the values it had. Past the palette's size colours
 * repeat, never on neighbouring items. On a sequential palette the values
 * take colours along a gradient through the palette, in the chart's order.
 *
 * Without a palette of its own a chart takes the design system's: light
 * values here as fallbacks, dark values as `--mystic-chart-*` properties the
 * dark bundle declares.
 */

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
// The key each of the design system's eight hues is ranked by
const BUILTIN_HUES = ["1", "2", "3", "4", "5", "6", "7", "8"];
// Yellow, ranked after the other hues
const BUILTIN_LAST_HUE = 3;

/**
 * The palette a chart is drawn with, as the element's theme resolves it.
 *
 * @param {HTMLElement|null} el
 * @param {Object|null} custom The chart's own palette, as the server sends
 *     it; empty for the design system's
 * @returns {{series: String[], neutral: String, hues: String[], lastHue: ?Number, sequential: Boolean}}
 *     The colours, hue-major, the key each hue is ranked by and the hue
 *     ranked after the others, if any
 */
export function resolveChartPalette(el, custom) {
    const styles = el ? getComputedStyle(el) : null;
    const read = (name) => (styles ? styles.getPropertyValue(name).trim() : "");
    // Only the dark bundle declares the tokens
    const darkNeutral = read("--mystic-chart-neutral");
    if (custom) {
        return {
            series: darkNeutral ? custom.dark_colors : custom.colors,
            neutral: darkNeutral || LIGHT_NEUTRAL,
            hues: custom.keys.map(String),
            lastHue: null,
            sequential: custom.sequential,
        };
    }
    return {
        series: LIGHT_PALETTE.map(
            (fallback, index) => read(`--mystic-chart-${index + 1}`) || fallback
        ),
        neutral: darkNeutral || LIGHT_NEUTRAL,
        hues: BUILTIN_HUES,
        lastHue: BUILTIN_LAST_HUE,
        sequential: false,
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
 * its colour and translations do not change it, a folded group by the
 * values it holds, and a date's group by when it starts.
 *
 * @param {*} raw
 * @returns {String}
 */
function colorKey(raw) {
    if (Array.isArray(raw)) {
        return String(raw[0]);
    }
    if (raw && typeof raw === "object" && "group_of" in raw) {
        return raw.group_of.join(",");
    }
    if (raw && typeof raw === "object" && "from" in raw) {
        return raw.from;
    }
    return String(raw);
}

/**
 * A 32-bit hash: FNV-1a, finished with murmur3's mixer so that strings
 * differing only in their last characters hash far apart.
 *
 * @param {String} text
 * @returns {Number}
 */
function hash(text) {
    let h = 0x811c9dc5;
    for (let i = 0; i < text.length; i++) {
        h ^= text.charCodeAt(i);
        h = Math.imul(h, 0x01000193);
    }
    h ^= h >>> 16;
    h = Math.imul(h, 0x85ebca6b);
    h ^= h >>> 13;
    h = Math.imul(h, 0xc2b2ae35);
    h ^= h >>> 16;
    return h >>> 0;
}

/**
 * The palette slots to try for a value, best first: the hues ranked by how
 * the value scores against each, ``lastHue`` after them all, each in turn,
 * then their first steps in the same order, and so on.
 *
 * @param {String} key
 * @param {String[]} hues The key of each hue
 * @param {Number} steps Slots per hue
 * @param {?Number} lastHue
 * @returns {Number[]}
 */
function candidateSlots(key, hues, steps, lastHue) {
    const scores = hues.map((hue) => hash(`${key}\u0000${hue}`));
    const ranked = [...hues.keys()].sort(
        (a, b) => (a === lastHue) - (b === lastHue) || scores[b] - scores[a] || a - b
    );
    const slots = [];
    for (let step = 0; step < steps; step++) {
        for (const hue of ranked) {
            slots.push(hue + step * hues.length);
        }
    }
    return slots;
}

/**
 * An sRGB colour code in OKLab, where equal steps look equally far apart.
 *
 * @param {String} code `#rrggbb`
 * @returns {Number[]} L, a, b
 */
function toOklab(code) {
    const [r, g, b] = [1, 3, 5].map((start) => {
        const channel = parseInt(code.slice(start, start + 2), 16) / 255;
        return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
    });
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
    const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
    const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
    return [
        0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
    ];
}

/**
 * An OKLab colour as an sRGB colour code.
 *
 * @param {Number[]} lab L, a, b
 * @returns {String} `#rrggbb`
 */
function fromOklab([L, a, b]) {
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
    const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
    const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
    const linear = [
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
    ];
    const hex = linear.map((channel) => {
        const value = channel <= 0.0031308 ? 12.92 * channel : 1.055 * channel ** (1 / 2.4) - 0.055;
        return Math.round(Math.min(1, Math.max(0, value)) * 255)
            .toString(16)
            .padStart(2, "0");
    });
    return `#${hex.join("")}`;
}

/**
 * The colour at ``ratio`` (0 to 1) on a gradient through ``stops``, blended
 * in OKLab. 0 is the first stop, 1 the last; a single stop is that colour
 * everywhere.
 *
 * @param {String[]} stops `#rrggbb`
 * @param {Number} ratio
 * @returns {String}
 */
export function scaleColor(stops, ratio) {
    if (!stops.length) {
        return "";
    }
    if (stops.length === 1) {
        return stops[0];
    }
    const at = Math.min(1, Math.max(0, ratio)) * (stops.length - 1);
    const index = Math.min(Math.floor(at), stops.length - 2);
    const fraction = at - index;
    // The ends of a span are the palette's own colours, not a round trip
    // through the blend
    if (fraction === 0) {
        return stops[index];
    }
    if (fraction === 1) {
        return stops[index + 1];
    }
    const [from, to] = [toOklab(stops[index]), toOklab(stops[index + 1])];
    return fromOklab(
        from.map((value, channel) => value + (to[channel] - value) * fraction)
    );
}

/**
 * The colour of the item at ``position`` of ``count`` on a gradient through
 * at least two ``stops``: the first item takes the first stop, the last the
 * last, a lone item the last.
 *
 * @param {String[]} stops
 * @param {Number} position
 * @param {Number} count
 * @returns {String}
 */
function sequenceColor(stops, position, count) {
    return scaleColor(stops, count > 1 ? position / (count - 1) : 1);
}

/**
 * Colours for datasets without series values, a multi-source chart's
 * sources or the one dataset of a chart without series: the palette's
 * colours in order.
 *
 * @param {Number} count
 * @param {{series: String[], sequential: Boolean}} palette
 * @returns {String[]}
 */
export function orderedColors(count, palette) {
    return Array.from({length: count}, (_, index) =>
        palette.sequential
            ? sequenceColor(palette.series, index, count)
            : palette.series[index % palette.series.length]
    );
}

/**
 * Colours for the values of one chart, in their order.
 *
 * @param {Array} raws Raw values, as the chart data carries them
 * @param {Array} explicit A colour per value, or a falsy entry, from the slot's group set
 * @param {{series: String[], neutral: String, hues: String[], lastHue: ?Number, sequential: Boolean}} palette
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
    if (palette.sequential) {
        // Along the gradient in the chart's order; a pinned colour keeps its
        // place in that order
        const ordered = [...raws.keys()].filter((index) => !isNeutral(raws[index]));
        ordered.forEach((index, position) => {
            colors[index] ||= sequenceColor(palette.series, position, ordered.length);
        });
        return colors;
    }
    const steps = palette.series.length / palette.hues.length;
    const keys = raws.map(colorKey);
    const order = [...raws.keys()]
        .filter((index) => !colors[index])
        .sort((a, b) => (keys[a] < keys[b] ? -1 : keys[a] > keys[b] ? 1 : a - b));
    for (const index of order) {
        const slots = candidateSlots(keys[index], palette.hues, steps, palette.lastHue);
        const candidates = slots.map((slot) => palette.series[slot]);
        const neighbours = [colors[index - 1], colors[index + 1]];
        // A free colour; failing that, any colour neither neighbour has
        const color =
            candidates.find((c) => !taken.has(c.toLowerCase())) ||
            candidates.find((c) => !neighbours.includes(c)) ||
            candidates[0];
        colors[index] = color;
        taken.add(color.toLowerCase());
    }
    return colors;
}
