/** @odoo-module **/

const BAR_LABEL_CONFIG = {
    FONT_SIZE: 12,
    FONT_WEIGHT: 600,
    // Room the label needs around itself before it is drawn
    PADDING: 4,
    HALO_WIDTH: 3,
    TEXT_COLOR: "#2c3e50",
    HALO_COLOR: "#ffffff",
};

// Labels are painted on the <canvas>, so they can't inherit CSS. Read the
// `--mystic-*` tokens off the canvas the way the pie outlabels do: undefined
// in light mode (getPropertyValue returns ""), overridden in dark mode.
function resolveLabelColors(canvas) {
    const styles = canvas ? getComputedStyle(canvas) : null;
    const read = (name, fallback) => {
        const value = styles ? styles.getPropertyValue(name).trim() : "";
        return value || fallback;
    };
    return {
        textColor: read("--mystic-text-primary", BAR_LABEL_CONFIG.TEXT_COLOR),
        // The halo carries the contrast: a single text colour cannot read on
        // every series colour, and the card surface always can
        haloColor: read("--mystic-bg", BAR_LABEL_CONFIG.HALO_COLOR),
    };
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
            const {textColor, haloColor} = resolveLabelColors(chart.canvas);

            ctx.save();
            // eslint-disable-next-line no-undef
            ctx.font = `${BAR_LABEL_CONFIG.FONT_WEIGHT} ${BAR_LABEL_CONFIG.FONT_SIZE}px ${Chart.defaults.font.family}`;
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";
            ctx.lineJoin = "round";
            ctx.lineWidth = BAR_LABEL_CONFIG.HALO_WIDTH;
            ctx.strokeStyle = haloColor;
            ctx.fillStyle = textColor;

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

                    const upright = texts.find((text) =>
                        fits(ctx.measureText(text).width, width, height)
                    );
                    if (upright) {
                        ctx.strokeText(upright, x, centerY);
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
                    ctx.strokeText(turned, 0, 0);
                    ctx.fillText(turned, 0, 0);
                    ctx.restore();
                });
            });

            ctx.restore();
        },
    });
}
