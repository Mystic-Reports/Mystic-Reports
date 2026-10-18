/** @odoo-module **/

import {formatShare} from "@mystic_reports_dataviz/utils/format_share";
import {paperFontFamily} from "@mystic_reports_dashboard/dashboard/paper_fonts";

const PIE_LABEL_CONFIG = {
    BASE_STRETCH: 20,
    MAX_EXTRA_STRETCH: 40,
    STRETCH_PER_LABEL: 1.5,
    // Of the chart's shorter side: on a small chart a longer leader line
    // takes the room its label needs
    MAX_STRETCH_SHARE: 0.1,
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
    // Of the chart's width (height) kept for the labels on either side (above
    // and below) at most, so that the pie keeps the rest
    MAX_ROOM_SHARE: 0.3,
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

export function getPieLabelsConfig(labelCount, chart) {
    const fontSize = labelCount > PIE_LABEL_CONFIG.LARGE_LABEL_THRESHOLD
        ? PIE_LABEL_CONFIG.LARGE_LABEL_FONT_SIZE
        : PIE_LABEL_CONFIG.NORMAL_LABEL_FONT_SIZE;
    return {
        lineStretch: Math.min(
            PIE_LABEL_CONFIG.BASE_STRETCH +
                Math.min(labelCount * PIE_LABEL_CONFIG.STRETCH_PER_LABEL, PIE_LABEL_CONFIG.MAX_EXTRA_STRETCH),
            Math.min(chart.width, chart.height) * PIE_LABEL_CONFIG.MAX_STRETCH_SHARE),
        fontSize,
        // On paper, the paper's font
        font: `500 ${fontSize}px ${
            paperFontFamily(chart.canvas) ||
            '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
        }`,
        padding: PIE_LABEL_CONFIG.PADDING,
        maxLabelWidth: PIE_LABEL_CONFIG.MAX_LABEL_WIDTH,
    };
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

// What each candidate slice is named with: its label and its share
function sliceTexts(dataset, labels, candidates) {
    const total = dataset.data.reduce((acc, val) => acc + val, 0);
    return candidates.map(index => `${labels[index]} (${formatShare((dataset.data[index] / total) * 100)})`);
}

/**
 * The chart's layout padding for a pie named beside its slices: room for a
 * leader line and the widest label, within the share of the chart the pie
 * can spare. The labels that do not fit it are left out when drawn.
 *
 * @param {Chart} chart
 * @returns {Number|Object} Chart.js padding
 */
export function pieLabelsPadding(chart) {
    const dataset = chart.data.datasets[0];
    const candidates = labelCandidates(dataset, chart.data.labels);
    if (!candidates.length) return 0;

    const config = getPieLabelsConfig(candidates.length, chart);
    const ctx = chart.ctx;
    ctx.save();
    ctx.font = config.font;
    let width = 0;
    let height = 0;
    for (const text of sliceTexts(dataset, chart.data.labels, candidates)) {
        const lines = wrapLabelText(ctx, text, config.maxLabelWidth);
        width = Math.max(width, ...lines.map(line => ctx.measureText(line).width));
        height = Math.max(height, lines.length * config.fontSize * PIE_LABEL_CONFIG.LINE_HEIGHT_FACTOR);
    }
    ctx.restore();

    const x = Math.min(
        config.lineStretch + PIE_LABEL_CONFIG.MIN_HORIZONTAL_LENGTH + PIE_LABEL_CONFIG.LABEL_OFFSET +
            width + config.padding * 2,
        chart.width * PIE_LABEL_CONFIG.MAX_ROOM_SHARE);
    const y = Math.min(config.lineStretch + height / 2, chart.height * PIE_LABEL_CONFIG.MAX_ROOM_SHARE);
    // Every side named: Chart.js takes a side left out from its defaults,
    // not from an x or y given with it
    return {top: y, right: x, bottom: y, left: x};
}

// Where a slice's label goes, wrapped to the room left on its side of the
// chart; null when it does not fit the chart even so.
function layoutArcLabel(ctx, chart, arc, text, config) {
    const leaderPoints = calculateLeaderLine(arc, config);
    const room = (leaderPoints.isRightSide ? chart.width - leaderPoints.lineEnd.x : leaderPoints.lineEnd.x) -
        PIE_LABEL_CONFIG.LABEL_OFFSET - config.padding * 2;
    const lines = wrapLabelText(ctx, text, Math.min(config.maxLabelWidth, room));
    const textWidth = Math.max(...lines.map(line => ctx.measureText(line).width));
    const width = textWidth + config.padding * 2;
    const height = lines.length * config.fontSize * PIE_LABEL_CONFIG.LINE_HEIGHT_FACTOR;
    const position = {
        x: leaderPoints.isRightSide
            ? leaderPoints.lineEnd.x + PIE_LABEL_CONFIG.LABEL_OFFSET
            : leaderPoints.lineEnd.x - width - PIE_LABEL_CONFIG.LABEL_OFFSET,
        y: leaderPoints.lineEnd.y
    };

    const box = {left: position.x, right: position.x + width, top: position.y - height / 2, bottom: position.y + height / 2};
    if (textWidth > room || box.top < 0 || box.bottom > chart.height) {
        return null;
    }
    return {leaderPoints, lines, position, box};
}

function boxesClear(a, b, gap) {
    return a.right + gap <= b.left || b.right + gap <= a.left ||
        a.bottom + gap <= b.top || b.bottom + gap <= a.top;
}

// The labels that fit: slices are taken largest first and a label is kept
// only where it fits the chart and its box clears every box already placed,
// so the biggest slices are always the named ones and a bigger pie names more
// of them.
function placeLabels(ctx, chart, meta, candidates, texts, config) {
    const placed = [];
    candidates.forEach((index, rank) => {
        const layout = layoutArcLabel(ctx, chart, meta.data[index], texts[rank], config);
        if (layout && placed.every(other => boxesClear(layout.box, other.box, PIE_LABEL_CONFIG.LABEL_GAP))) {
            placed.push(layout);
        }
    });
    return placed;
}

function drawPieOutlabels(chart) {
    const ctx = chart.ctx;
    const meta = chart.getDatasetMeta(0);
    const dataset = chart.data.datasets[0];

    if (!meta?.data || !dataset?.data) return;

    const labels = chart.data.labels;
    const candidates = labelCandidates(dataset, labels);
    const config = getPieLabelsConfig(candidates.length, chart);
    Object.assign(config, resolvePieLabelColors(chart.canvas));

    ctx.save();

    // Enable high-quality rendering
    ctx.imageSmoothingEnabled = true;
    ctx.imageSmoothingQuality = 'high';

    // Optimize text rendering with subpixel antialiasing
    ctx.textRendering = 'optimizeLegibility';
    ctx.font = config.font;

    const texts = sliceTexts(dataset, labels, candidates);
    for (const {leaderPoints, lines, position} of placeLabels(ctx, chart, meta, candidates, texts, config)) {
        drawLeaderLine(ctx, leaderPoints, config);
        renderLabelText(ctx, lines, position, config);
    }

    ctx.restore();
}

// Given to each pie without a legend, not registered: a registered plugin
// would draw on every Chart.js pie on the page, Odoo's own included
export const pieOutlabelsPlugin = {
    id: 'pieOutlabels',
    afterDraw: drawPieOutlabels
};
