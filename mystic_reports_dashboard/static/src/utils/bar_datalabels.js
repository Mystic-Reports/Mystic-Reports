/** @odoo-module **/

const BAR_LABEL_CONFIG = {
    FONT_SIZE: 12,
    FONT_WEIGHT: 600,
    // Room the label needs around itself before it is drawn
    PADDING: 4,
    // A label is dark on a light block and white on a dark one, whichever
    // contrasts more with the block's own fill; the theme plays no part,
    // since the fills do not change with it
    DARK_TEXT: "#2c3e50",
    LIGHT_TEXT: "#ffffff",
    SURFACE: "#ffffff",
};

// Labels are painted on the <canvas>, so they can't inherit CSS. The card
// surface is read off the canvas the way the pie outlabels read their
// tokens: undefined in light mode (getPropertyValue returns ""), overridden
// in dark mode. A translucent fill is seen over it.
function resolveSurface(canvas) {
    const styles = canvas ? getComputedStyle(canvas) : null;
    const value = styles ? styles.getPropertyValue("--mystic-bg").trim() : "";
    return value || BAR_LABEL_CONFIG.SURFACE;
}

/**
 * A CSS colour as [r, g, b, a], or null for anything that is not one (a
 * gradient, a pattern).
 *
 * @param {*} value
 * @returns {Number[]|null}
 */
function parseColor(value) {
    if (typeof value !== "string") {
        return null;
    }
    // eslint-disable-next-line no-undef
    const parsed = Chart.helpers.color(value);
    if (!parsed || !parsed.valid) {
        return null;
    }
    const {r, g, b, a} = parsed.rgb;
    return [r, g, b, a];
}

/**
 * Relative luminance of an opaque colour, as WCAG defines it.
 *
 * @param {Number[]} rgb
 * @returns {Number}
 */
function luminance([r, g, b]) {
    const channel = (c) => {
        const v = c / 255;
        return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    };
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

function contrast(l1, l2) {
    const [lighter, darker] = l1 > l2 ? [l1, l2] : [l2, l1];
    return (lighter + 0.05) / (darker + 0.05);
}

// Computed on first use: Chart.js, whose colour parser this needs, is loaded
// when the first chart mounts, not when this module is
let textLuminances = null;
function getTextLuminances() {
    if (!textLuminances) {
        textLuminances = {
            dark: luminance(parseColor(BAR_LABEL_CONFIG.DARK_TEXT)),
            light: luminance(parseColor(BAR_LABEL_CONFIG.LIGHT_TEXT)),
        };
    }
    return textLuminances;
}

/**
 * The text colour that reads best on a block of the given fill.
 *
 * @param {*} fill The block's background colour
 * @param {Number[]} surface What a translucent fill is seen over
 * @returns {String}
 */
function textColorOn(fill, surface) {
    const color = parseColor(fill);
    if (!color) {
        return BAR_LABEL_CONFIG.DARK_TEXT;
    }
    const alpha = color[3];
    const seen = color.map((c, i) => (i < 3 ? c * alpha + surface[i] * (1 - alpha) : 1));
    const l = luminance(seen);
    const {dark, light} = getTextLuminances();
    return contrast(l, dark) >= contrast(l, light)
        ? BAR_LABEL_CONFIG.DARK_TEXT
        : BAR_LABEL_CONFIG.LIGHT_TEXT;
}

/**
 * Candidate texts for one value, longest first.
 *
 * @param {Object} options Plugin options
 * @param {Number} value
 * @returns {String[]}
 */
function labelCandidates(options, value) {
    const texts = [options.format(value)];
    const short = options.formatShort ? options.formatShort(value) : null;
    if (short && short !== texts[0]) {
        texts.push(short);
    }
    return texts;
}

/**
 * Does a text of this length fit a box, leaving its padding on both sides?
 *
 * @param {Number} length Text length along the box's long side
 * @param {Number} across Box size along that side
 * @param {Number} along Box size across it
 * @returns {Boolean}
 */
function fits(length, across, along) {
    const padded = 2 * BAR_LABEL_CONFIG.PADDING;
    return (
        length + padded <= across && BAR_LABEL_CONFIG.FONT_SIZE + padded <= along
    );
}

/**
 * Draw each bar's value inside it.
 *
 * A dense chart leaves each bar a couple of dozen pixels, far less than a
 * percentage needs across it, so a label that does not fit upright is shortened
 * and then turned to run along the bar. A bar too small for even that is left
 * blank rather than drawn over its neighbours.
 *
 * Enabled per chart through `options.plugins.mysticBarLabels`:
 * `{enabled: Boolean, format: (value) => String, formatShort: (value) => String}`.
 */
export function registerBarDatalabelsPlugin() {
    // eslint-disable-next-line no-undef
    Chart.register({
        id: "mysticBarLabels",

        afterDatasetsDraw(chart, args, options) {
            if (!options || !options.enabled || typeof options.format !== "function") {
                return;
            }

            const {ctx} = chart;
            const surface = parseColor(resolveSurface(chart.canvas)) || [255, 255, 255, 1];
            const textColors = new Map();

            ctx.save();
            // eslint-disable-next-line no-undef
            ctx.font = `${BAR_LABEL_CONFIG.FONT_WEIGHT} ${BAR_LABEL_CONFIG.FONT_SIZE}px ${Chart.defaults.font.family}`;
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";

            chart.data.datasets.forEach((dataset, datasetIndex) => {
                const meta = chart.getDatasetMeta(datasetIndex);
                if (meta.hidden || meta.type !== "bar") {
                    return;
                }

                meta.data.forEach((element, index) => {
                    const value = dataset.data[index];
                    // A zero-height bar has no room and nothing to report
                    if (!value) {
                        return;
                    }

                    const {x, y, base, width} = element.getProps(
                        ["x", "y", "base", "width"],
                        true
                    );
                    const height = Math.abs(base - y);
                    const centerY = (y + base) / 2;
                    const texts = labelCandidates(options, value);
                    const fill = element.options.backgroundColor;
                    if (!textColors.has(fill)) {
                        textColors.set(fill, textColorOn(fill, surface));
                    }
                    ctx.fillStyle = textColors.get(fill);

                    const upright = texts.find((text) =>
                        fits(ctx.measureText(text).width, width, height)
                    );
                    if (upright) {
                        ctx.fillText(upright, x, centerY);
                        return;
                    }

                    const turned = texts.find((text) =>
                        fits(ctx.measureText(text).width, height, width)
                    );
                    if (!turned) {
                        return;
                    }
                    ctx.save();
                    ctx.translate(x, centerY);
                    ctx.rotate(-Math.PI / 2);
                    ctx.fillText(turned, 0, 0);
                    ctx.restore();
                });
            });

            ctx.restore();
        },
    });
}
