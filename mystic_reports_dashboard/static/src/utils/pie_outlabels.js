/** @odoo-module **/

import {formatShare} from "@mystic_reports_dataviz/utils/format_share";

const PIE_LABEL_CONFIG = {
    BASE_STRETCH: 20,
    MAX_EXTRA_STRETCH: 40,
    STRETCH_PER_LABEL: 1.5,
    MIN_HORIZONTAL_LENGTH: 5,
    MAX_HORIZONTAL_LENGTH: 17,
    LARGE_LABEL_THRESHOLD: 20,
    LARGE_LABEL_FONT_SIZE: 10,
    NORMAL_LABEL_FONT_SIZE: 11,
    // A hairline slice gets no leader line, however much room there is
    MIN_PERCENTAGE_THRESHOLD: 1,
    MAX_LABEL_WIDTH: 100,
    PADDING: 4,
    // Clear space kept between two labels' boxes
    LABEL_GAP: 3,
    BASE_PADDING: 50,
    MAX_EXTRA_PADDING: 40,
    PADDING_PER_LABEL: 2,
    LEADER_LINE_COLOR: '#999',
    TEXT_COLOR: '#2c3e50',
    LINE_HEIGHT_FACTOR: 1.3,
    LABEL_OFFSET: 5,
};

// Resolve theme-dependent label colors from the active design-system tokens.
//
// Outlabels are drawn on the <canvas>, so they can't inherit CSS. We read the
// `--mystic-*` custom properties off the canvas element: undefined in light mode
// (getPropertyValue returns "") so the original hardcoded values are kept (no
// light drift), and overridden by theme.dark.scss in dark mode.
function resolvePieLabelColors(canvas) {
    const styles = canvas ? getComputedStyle(canvas) : null;
    const read = (name, fallback) => {
        const value = styles ? styles.getPropertyValue(name).trim() : "";
        return value || fallback;
    };
    return {
        textColor: read("--mystic-text-primary", PIE_LABEL_CONFIG.TEXT_COLOR),
        leaderLineColor: read("--mystic-neutral-800", PIE_LABEL_CONFIG.LEADER_LINE_COLOR),
    };
}

export function getPieLabelsConfig(labelCount) {
    return {
        lineStretch: PIE_LABEL_CONFIG.BASE_STRETCH +
            Math.min(labelCount * PIE_LABEL_CONFIG.STRETCH_PER_LABEL, PIE_LABEL_CONFIG.MAX_EXTRA_STRETCH),
        fontSize: labelCount > PIE_LABEL_CONFIG.LARGE_LABEL_THRESHOLD
            ? PIE_LABEL_CONFIG.LARGE_LABEL_FONT_SIZE
            : PIE_LABEL_CONFIG.NORMAL_LABEL_FONT_SIZE,
        padding: PIE_LABEL_CONFIG.PADDING,
        maxLabelWidth: PIE_LABEL_CONFIG.MAX_LABEL_WIDTH,
    };
}

export function calculateDynamicPadding(labelCount) {
    return PIE_LABEL_CONFIG.BASE_PADDING +
        Math.min(labelCount * PIE_LABEL_CONFIG.PADDING_PER_LABEL, PIE_LABEL_CONFIG.MAX_EXTRA_PADDING);
}

// Indexes of the slices that may carry a label, largest first. How many of
// them do is settled at draw time, by the room around the pie.
export function labelCandidates(dataset, labels) {
    if (!dataset?.data) return [];

    const total = dataset.data.reduce((acc, val) => acc + val, 0);
    return dataset.data
        .map((val, idx) => ({val, idx}))
        .filter(({val, idx}) =>
            (val / total) * 100 >= PIE_LABEL_CONFIG.MIN_PERCENTAGE_THRESHOLD && labels[idx])
        .sort((a, b) => b.val - a.val)
        .map(({idx}) => idx);
}

export function reorderPieSegments(data) {
    if (!data.labels || !data.datasets?.[0]?.data) return data;

    const dataset = data.datasets[0];
    const items = data.labels.map((label, index) => ({
        label,
        value: dataset.data[index],
        index
    }));

    // Sort by value descending
    items.sort((a, b) => b.value - a.value);

    // Interleave large and small segments
    // Algorithm: alternate picking from start (large) and end (small)
    const reordered = [];
    let start = 0;
    let end = items.length - 1;
    let pickFromStart = true;

    while (start <= end) {
        if (pickFromStart) {
            reordered.push(items[start]);
            start++;
        } else {
            reordered.push(items[end]);
            end--;
        }
        pickFromStart = !pickFromStart;
    }

    // Create new data structure with reordered items
    const newLabels = reordered.map(item => item.label);
    const newData = reordered.map(item => item.value);
    const indexMap = reordered.map(item => item.index);

    // Preserve raw values if they exist (for drilldown)
    const newRawXValues = data.raw_x_values
        ? indexMap.map(idx => data.raw_x_values[idx])
        : undefined;
    // And the colours a group set gives the slices
    const newLabelColors = data.label_colors
        ? indexMap.map(idx => data.label_colors[idx])
        : undefined;

    return {
        ...data,
        labels: newLabels,
        datasets: [{
            ...dataset,
            data: newData
        }],
        raw_x_values: newRawXValues,
        label_colors: newLabelColors,
    };
}

export function calculateLeaderLine(arc, config) {
    const angle = (arc.startAngle + arc.endAngle) / 2;
    const cos = Math.cos(angle);
    const sin = Math.sin(angle);
    const isRightSide = cos > 0;

    const verticalComponent = Math.abs(sin);
    const horizontalLength = PIE_LABEL_CONFIG.MIN_HORIZONTAL_LENGTH +
        verticalComponent * (PIE_LABEL_CONFIG.MAX_HORIZONTAL_LENGTH - PIE_LABEL_CONFIG.MIN_HORIZONTAL_LENGTH);

    return {
        pieEdge: {
            x: arc.x + cos * arc.outerRadius,
            y: arc.y + sin * arc.outerRadius
        },
        stretchEnd: {
            x: arc.x + cos * (arc.outerRadius + config.lineStretch),
            y: arc.y + sin * (arc.outerRadius + config.lineStretch)
        },
        lineEnd: {
            x: arc.x + cos * (arc.outerRadius + config.lineStretch) +
                (isRightSide ? horizontalLength : -horizontalLength),
            y: arc.y + sin * (arc.outerRadius + config.lineStretch)
        },
        isRightSide
    };
}

export function wrapLabelText(ctx, label, maxWidth) {
    const words = label.split(/\s+/);
    const lines = [];
    let currentLine = words[0];

    for (let i = 1; i < words.length; i++) {
        const testLine = currentLine + ' ' + words[i];
        if (ctx.measureText(testLine).width > maxWidth) {
            lines.push(currentLine);
            currentLine = words[i];
        } else {
            currentLine = testLine;
        }
    }
    lines.push(currentLine);
    return lines;
}

export function drawLeaderLine(ctx, leaderPoints, config = {}) {
    const {pieEdge, stretchEnd, lineEnd} = leaderPoints;

    // Enable antialiasing for smooth lines
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';

    ctx.strokeStyle = config.leaderLineColor || PIE_LABEL_CONFIG.LEADER_LINE_COLOR;
    ctx.lineWidth = 1;
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';

    ctx.beginPath();
    ctx.moveTo(pieEdge.x, pieEdge.y);
    ctx.lineTo(stretchEnd.x, stretchEnd.y);
    ctx.lineTo(lineEnd.x, lineEnd.y);
    ctx.stroke();
}

export function renderLabelText(ctx, lines, position, config) {
    // Enable high-quality text rendering
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';

    ctx.fillStyle = config.textColor || PIE_LABEL_CONFIG.TEXT_COLOR;
    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';

    const lineHeight = config.fontSize * PIE_LABEL_CONFIG.LINE_HEIGHT_FACTOR;
    const textHeight = lines.length * lineHeight;

    lines.forEach((line, lineIndex) => {
        const textY = position.y - (textHeight / 2) +
            (lineIndex * lineHeight) + (lineHeight / 2);
        ctx.fillText(line, position.x + config.padding, textY);
    });
}

function layoutArcLabel(ctx, arc, label, percentage, config) {
    const leaderPoints = calculateLeaderLine(arc, config);
    const lines = wrapLabelText(ctx, `${label} (${formatShare(percentage)})`, config.maxLabelWidth);
    const textWidth = Math.max(...lines.map(line => ctx.measureText(line).width));
    const width = textWidth + config.padding * 2;
    const height = lines.length * config.fontSize * PIE_LABEL_CONFIG.LINE_HEIGHT_FACTOR;
    const position = {
        x: leaderPoints.isRightSide
            ? leaderPoints.lineEnd.x + PIE_LABEL_CONFIG.LABEL_OFFSET
            : leaderPoints.lineEnd.x - width - PIE_LABEL_CONFIG.LABEL_OFFSET,
        y: leaderPoints.lineEnd.y
    };

    return {
        leaderPoints,
        lines,
        position,
        box: {left: position.x, right: position.x + width, top: position.y - height / 2, bottom: position.y + height / 2},
    };
}

function boxesClear(a, b, gap) {
    return a.right + gap <= b.left || b.right + gap <= a.left ||
        a.bottom + gap <= b.top || b.bottom + gap <= a.top;
}

// The labels that fit: slices are taken largest first and a label is kept
// only where its box clears every box already placed, so the biggest slices
// are always the named ones and a bigger pie names more of them.
function placeLabels(ctx, meta, dataset, labels, candidates, config) {
    const total = dataset.data.reduce((acc, val) => acc + val, 0);
    const placed = [];
    for (const index of candidates) {
        const layout = layoutArcLabel(
            ctx, meta.data[index], labels[index], (dataset.data[index] / total) * 100, config);
        if (placed.every(other => boxesClear(layout.box, other.box, PIE_LABEL_CONFIG.LABEL_GAP))) {
            placed.push(layout);
        }
    }
    return placed;
}

function drawPieOutlabels(chart) {
    if (chart.config.type !== 'pie') return;

    // Don't draw outlabels if legend is shown
    const legendDisplay = chart.options?.plugins?.legend?.display;
    if (legendDisplay !== false) return;

    const ctx = chart.ctx;
    const meta = chart.getDatasetMeta(0);
    const dataset = chart.data.datasets[0];

    if (!meta?.data || !dataset?.data) return;

    const labels = chart.data.labels;
    const candidates = labelCandidates(dataset, labels);
    const config = getPieLabelsConfig(candidates.length);
    Object.assign(config, resolvePieLabelColors(chart.canvas));

    ctx.save();

    // Enable high-quality rendering
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';

    // Optimize text rendering with subpixel antialiasing
    ctx.textRendering = 'optimizeLegibility';
    ctx.font = `500 ${config.fontSize}px -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`;

    for (const {leaderPoints, lines, position} of placeLabels(ctx, meta, dataset, labels, candidates, config)) {
        drawLeaderLine(ctx, leaderPoints, config);
        renderLabelText(ctx, lines, position, config);
    }

    ctx.restore();
}

export function createPieOutlabelsPlugin() {
    return {
        id: 'pieOutlabels',
        afterDraw: drawPieOutlabels
    };
}

export function registerPieOutlabelsPlugin() {
    // eslint-disable-next-line no-undef
    if (!Chart.registry.plugins.get('pieOutlabels')) {
        // eslint-disable-next-line no-undef
        Chart.register(createPieOutlabelsPlugin());
    }
}
