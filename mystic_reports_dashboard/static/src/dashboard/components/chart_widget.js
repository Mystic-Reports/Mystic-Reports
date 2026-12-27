/** @odoo-module **/

import {Component, onWillStart, useEffect, useRef} from "@odoo/owl";
import {assignColors, orderedColors, resolveChartPalette} from "@mystic_reports_dashboard/utils/chart_colors";
import {formatFloat, formatPercentage} from "@web/views/fields/formatters";
import {pieLabelsPadding, pieOutlabelsPlugin, reorderPieSegments} from "@mystic_reports_dashboard/utils/pie_outlabels";
import {_t} from "@web/core/l10n/translation";
import {barDatalabelsPlugin} from "@mystic_reports_dashboard/utils/bar_datalabels";
import {formatNumber} from "@mystic_reports_dashboard/utils/format_number";
import {formatShare} from "@mystic_reports_dashboard/utils/format_share";
import {loadBundle} from "@web/core/assets";
import {paperFontFamily} from "../paper_fonts";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";

/**
 * Tick labels as 1.2M rather than 1,200,000. The fraction digits Chart.js sets
 * from the step between ticks are dropped for significant digits: a step of
 * 200,000 has none, and 1.2M would read 1M.
 */
const COMPACT_TICKS = {
    notation: 'compact',
    minimumFractionDigits: undefined,
    maximumFractionDigits: undefined,
    maximumSignificantDigits: 3,
};

// The most of a chart's width its category names take beside horizontal bars
const CATEGORY_NAMES_SHARE = 1 / 3;

/**
 * A category's name as the axis beside horizontal bars writes it: cut short
 * when it would leave the bars too little of the chart. The tooltip has it
 * whole.
 *
 * @param {Object} scale the categories' Chart.js scale
 * @param {Number} value the category's index
 * @returns {String}
 */
function categoryTick(scale, value) {
    const name = String(scale.getLabelForValue(value));
    const {ctx} = scale;
    const room = scale.chart.width * CATEGORY_NAMES_SHARE;
    ctx.save();
    // eslint-disable-next-line no-undef
    ctx.font = Chart.helpers.toFont(scale.options.ticks.font).string;
    let shown = name;
    let kept = name.length;
    while (kept > 1 && ctx.measureText(shown).width > room) {
        kept -= 1;
        shown = `${name.slice(0, kept).trimEnd()}…`;
    }
    ctx.restore();
    return shown;
}

/**
 * Draw a chart's legend and axes in one font family: Chart.js takes a family
 * for all of a chart's text from its global defaults alone.
 *
 * @param {Object} options the chart's options
 * @param {String} family
 */
function setChartFont(options, family) {
    options.plugins.legend.labels.font = {family};
    for (const scale of Object.values(options.scales || {})) {
        scale.ticks.font = {...scale.ticks.font, family};
        scale.title.font = {...scale.title.font, family};
    }
}

export class ChartWidget extends Component {
    static template = "mystic_reports_dashboard.ChartWidget";
    static props = {
        widget: Object,
        data: Object,
        // See `WidgetContext`
        widgetContext: Object,
    };

    setup() {
        this.canvasRef = useRef("canvas");
        this.chart = null;
        this.drilldownService = useDrilldown();

        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
        });

        // Drawn again when its data changes, and on moving onto paper or off
        // it, whose font it draws in
        useEffect(() => {
            if (this.props.data) {
                this.renderChart();
            }
            return () => {
                if (this.chart) {
                    this.chart.destroy();
                    this.chart = null;
                }
            };
        }, () => [this.props.data, paperFontFamily(this.canvasRef.el)]);
    }

    renderChart() {
        if (this.chart) {
            this.chart.destroy();
        }

        if (!this.canvasRef.el || !this.props.data) {
            return;
        }

        const config = this.getChartConfig();
        // eslint-disable-next-line no-undef
        this.chart = new Chart(this.canvasRef.el, config);
    }

    applyDatasetColorsAndLabel(data, chartType, theme, palette) {
        const isPieChart = chartType === 'pie';
        // Slice separators should match the card surface, not pure white
        // (invisible-on-light, jarring-on-dark). theme.surface resolves the
        // active --mystic-bg token.
        const sliceBorder = theme?.surface || '#fff';

        if (data.datasets.length === 0) return;

        if (isPieChart) {
            // Pie charts: one colour per slice, by what the slice is
            const raws = data.raw_x_values || data.labels;
            const colors = assignColors(raws, data.label_colors, palette);
            data.datasets[0].backgroundColor = colors;
            // A gap in the surface colour between slices keeps two slices
            // apart even when, past the palette, they share a colour. Only
            // slices wide enough to be seen get one: on a pie of many slivers
            // the gaps would be most of what is drawn.
            const values = data.datasets[0].data;
            const total = values.reduce((sum, value) => sum + Math.abs(value || 0), 0);
            const gapWidth = (context) =>
                total && Math.abs(values[context.dataIndex] || 0) / total >= 0.02 ? 2 : 0;
            data.datasets[0].borderColor = sliceBorder;
            data.datasets[0].borderWidth = gapWidth;
            data.datasets[0].borderAlign = 'center';
            data.datasets[0].hoverBackgroundColor = colors.map((color) => this.lightenColor(color, 0.15));
            data.datasets[0].hoverBorderColor = sliceBorder;
            data.datasets[0].hoverBorderWidth = gapWidth;
        } else {
            // Bar/line charts: one colour per series, by what the series is;
            // other datasets take the palette's colours in order
            const hasSeries = data.datasets.every((dataset) => "raw_series_value" in dataset);
            const colors = hasSeries
                ? assignColors(
                      data.datasets.map((dataset) => dataset.raw_series_value),
                      data.datasets.map((dataset) => dataset.color),
                      palette
                  )
                : orderedColors(data.datasets.length, palette);
            data.datasets.forEach((dataset, index) => {
                const color = colors[index];
                dataset.backgroundColor = color;
                dataset.borderColor = color;
                dataset.borderWidth = 2;
                dataset.hoverBackgroundColor = this.lightenColor(color, 0.15);
                dataset.hoverBorderColor = this.lightenColor(color, 0.15);
                dataset.hoverBorderWidth = 3;
                if (!dataset.label) {
                    dataset.label = _t('Data');
                }
            });
        }
    }

    lightenColor(color, factor) {
        // Convert hex to RGB
        const hex = color.replace('#', '');
        const r = parseInt(hex.substring(0, 2), 16);
        const g = parseInt(hex.substring(2, 4), 16);
        const b = parseInt(hex.substring(4, 6), 16);

        // Lighten by mixing with white
        const nr = Math.min(255, Math.round(r + (255 - r) * factor));
        const ng = Math.min(255, Math.round(g + (255 - g) * factor));
        const nb = Math.min(255, Math.round(b + (255 - b) * factor));

        // Convert back to hex
        return `#${nr.toString(16).padStart(2, '0')}${ng.toString(16).padStart(2, '0')}${nb.toString(16).padStart(2, '0')}`;
    }

    // Resolve theme-dependent chart colors from the active design-system tokens.
    //
    // Chart.js paints on a <canvas>, so CSS can't reach axis ticks, gridlines or
    // legend text — they must be set as JS values. We read the `--mystic-*`
    // custom properties off the canvas: in light mode they are undefined (the
    // properties only exist as SCSS fallbacks, not declared values) and
    // getPropertyValue returns "", so the JS fallback — equal to the current
    // light appearance — is used. In dark mode `theme.dark.scss` declares them
    // on :root and the dark value is returned. Net effect: zero light drift,
    // automatic dark adaptation.
    getThemeColors() {
        const el = this.canvasRef.el;
        const styles = el ? getComputedStyle(el) : null;
        const read = (name, fallback) => {
            const value = styles ? styles.getPropertyValue(name).trim() : "";
            return value || fallback;
        };
        return {
            legend: read("--mystic-text-primary", "#666666"),
            ticks: read("--mystic-text-secondary", "#666666"),
            title: read("--mystic-text-primary", "#666666"),
            grid: read("--mystic-neutral-300", "rgba(0, 0, 0, 0.1)"),
            surface: read("--mystic-bg", "#ffffff"),
        };
    }

    // A multi-source chart, whose type may be "mixed", has no orientation
    get isHorizontal() {
        const {chart_type: chartType, bar_orientation: orientation} = this.props.widget;
        return chartType === 'bar' && orientation === 'horizontal';
    }

    getScaleConfig(chartType, data, theme) {
        const widget = this.props.widget;
        const chartsWithScales = ['bar', 'line'];

        if (!chartsWithScales.includes(chartType)) {
            return {};
        }

        const scales = {};

        scales.x = {
            display: true,
            stacked: data.stacked || false,
            grid: {
                display: widget.show_grid !== false,
                color: theme.grid,
            },
            ticks: {
                color: theme.ticks,
            },
            title: {
                display: Boolean(widget.x_axis_label),
                text: widget.x_axis_label || '',
                color: theme.title,
            },
        };

        // The value axes the data name, as a multi-source chart's do; any
        // other chart has one, which its widget titles
        const axes = data.axes || [{id: 'y', position: 'left', label: widget.y_axis_label}];
        const several = axes.length > 1;
        for (const [index, axis] of axes.entries()) {
            // Among several axes, one of a single dataset says whose it is
            // by its colour
            const drawn = data.datasets.filter((dataset) => dataset.yAxisID === axis.id);
            const color = several && drawn.length === 1 ? drawn[0].borderColor : null;
            scales[axis.id] = {
                position: axis.position,
                beginAtZero: true,
                stacked: data.stacked || false,
                grid: {
                    display: widget.show_grid !== false,
                    color: theme.grid,
                    // The first axis's lines alone: another's would not meet them
                    drawOnChartArea: index === 0,
                },
                ticks: {
                    color: color || theme.ticks,
                    // Side by side, the axes share the width
                    format: several ? COMPACT_TICKS : undefined,
                },
                title: {
                    display: Boolean(axis.label),
                    text: axis.label || '',
                    color: color || theme.title,
                },
            };
        }

        if (data.value_format === 'percent') {
            // Suggested, not fixed: negatives push a share past 100% and
            // clipping it would hide data
            scales.y.suggestedMax = 100;
            scales.y.ticks.callback = (value) => formatShare(value);
        } else if (widget.y_axis_decimals) {
            scales.y.ticks.callback = (value) => this.formatAbsolute(value);
        }

        if (this.isHorizontal) {
            const {x: categories, y: values} = scales;
            values.position = 'bottom';
            // Chart.js calls it on the scale
            categories.ticks.callback = function (value) {
                return categoryTick(this, value);
            };
            return {x: values, y: categories};
        }
        return scales;
    }

    /**
     * Format a raw aggregate for display, in the user's locale.
     *
     * @param {Number} value
     * @returns {String}
     */
    formatAbsolute(value) {
        return formatNumber(value, this.props.widget.y_axis_decimals);
    }

    /**
     * Tooltip line for a normalized (100% stacked) chart. The block shows the
     * share already, so the absolute value leads.
     *
     * @param {Object} context Chart.js tooltip item
     * @returns {String}
     */
    getPercentTooltipLabel(context) {
        const label = context.dataset.label || '';
        const share = formatShare(this.isHorizontal ? context.parsed.x : context.parsed.y);
        const absolute = context.dataset.data_absolute?.[context.dataIndex];
        const value = absolute === undefined
            ? share
            : `${this.formatAbsolute(absolute)} (${share})`;
        return label ? `${label}: ${value}` : value;
    }

    getChartConfig() {
        // A multi-source chart mixing bars and lines is drawn on a bar chart's
        // axes: each of its datasets names its own type
        const chartType = (this.props.widget.chart_type === 'mixed' ? 'bar' : this.props.widget.chart_type) || 'bar';
        let data = this.props.data;
        const widget = this.props.widget;

        const palette = resolveChartPalette(this.canvasRef.el, widget.palette);

        // Pie slices are interleaved large and small to spread their labels,
        // unless a sequential palette has them read in order
        if (chartType === 'pie' && !palette.sequential) {
            data = reorderPieSegments(data);
        }
        // The click handler reads the data as drawn
        this.chartData = data;

        const theme = this.getThemeColors();
        this.applyDatasetColorsAndLabel(data, chartType, theme, palette);

        const showValueLabels = chartType === 'bar' && Boolean(data.show_value_labels);
        // A pie without its legend names the slices beside them
        const showSliceLabels = chartType === 'pie' && widget.show_legend === false;

        const config = {
            type: chartType,
            data: data,
            options: {
                indexAxis: this.isHorizontal ? 'y' : 'x',
                responsive: true,
                maintainAspectRatio: false,
                animation: false,
                layout: showSliceLabels ? {padding: ({chart}) => pieLabelsPadding(chart)} : {},
                plugins: {
                    legend: {
                        display: widget.show_legend !== false,
                        position: widget.legend_position || 'right',
                        labels: {
                            color: theme.legend,
                            // In the datasets' order: Chart.js sorts the legend by
                            // drawing order, which a multi-source chart sets to put
                            // its lines over its bars
                            sort: (a, b) => (a.datasetIndex ?? 0) - (b.datasetIndex ?? 0),
                        },
                    },
                    tooltip: {
                        enabled: true,
                        callbacks: data.value_format === 'percent' ? {
                            label: (context) => this.getPercentTooltipLabel(context),
                        } : {},
                    },
                    mysticBarLabels: {
                        format: (value) => data.value_format === 'percent'
                            ? formatShare(value)
                            : this.formatAbsolute(value),
                        // Fallback for a bar too narrow for the full label
                        formatShort: (value) => data.value_format === 'percent'
                            ? formatPercentage(value / 100, {digits: [false, 0]})
                            : formatFloat(value, {humanReadable: true, decimals: 1}),
                    },
                },
                scales: this.getScaleConfig(chartType, data, theme),
                onClick: (event, elements) => this.onChartClick(event, elements),
                onHover: (event, elements) => {
                    event.native.target.style.cursor = elements.length > 0 ? 'pointer' : 'default';
                },
                interaction: {
                    mode: 'nearest',
                    intersect: true,
                },
            }
        };

        // Only to the charts that show labels: each draws on every chart it is given
        if (showSliceLabels) {
            config.plugins = [pieOutlabelsPlugin];
        } else if (showValueLabels) {
            config.plugins = [barDatalabelsPlugin];
        }
        // On paper the labels are in the paper's font, as its tables are
        const paperFont = paperFontFamily(this.canvasRef.el);
        if (paperFont) {
            setChartFont(config.options, paperFont);
        }
        return config;
    }

    async onChartClick(event, elements) {
        if (!elements || elements.length === 0) {
            return;
        }

        const element = elements[0];
        const dataIndex = element.index;
        const datasetIndex = element.datasetIndex;

        // Use the potentially reordered chart data
        const chartData = this.chartData || this.props.data;
        const dataset = chartData.datasets[datasetIndex];

        // The point's raw value: each dataset's own on a multi-source chart
        const xValue = (dataset?.raw_x_values || chartData.raw_x_values || [])[dataIndex];
        if (xValue === undefined) {
            console.warn('No raw x value for drill-down');
            return;
        }

        // All that names the point: each kind of widget reads what it needs
        await this.drilldownService.drilldown({
            x_value: xValue,
            x_label: chartData.labels?.[dataIndex],
            series_value: dataset?.raw_series_value ?? null,
            source_id: dataset?.source_id ?? null,
        });
    }
}
