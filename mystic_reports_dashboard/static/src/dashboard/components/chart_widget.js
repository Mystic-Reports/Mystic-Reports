/** @odoo-module **/

import {Component, onWillStart, useEffect, useRef} from "@odoo/owl";
import {calculateDynamicPadding, countVisibleLabels, registerPieOutlabelsPlugin, reorderPieSegments} from "@mystic_reports_dashboard/utils/pie_outlabels";
import {_t} from "@web/core/l10n/translation";
import {cookie} from "@web/core/browser/cookie";
import {getColor} from "@web/core/colors/colors";
import {loadBundle} from "@web/core/assets";
import {useDrilldown} from "@mystic_reports_dashboard/composables/use_drilldown";

export class ChartWidget extends Component {
    static template = "mystic_reports_dashboard.ChartWidget";
    static props = {
        widget: Object,
        data: Object,
        dashboardConfig: {type: Object, optional: true},
    };

    setup() {
        this.canvasRef = useRef("canvas");
        this.chart = null;
        this.drilldownService = useDrilldown(
            this.props.widget.id,
            this.props.dashboardConfig
        );

        onWillStart(async () => {
            await loadBundle("web.chartjs_lib");
        });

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
        }, () => [this.props.data]);
    }

    enhanceCanvasQuality(canvas) {
        const ctx = canvas.getContext('2d');
        const dpr = window.devicePixelRatio || 1;

        // Enable high-quality rendering
        ctx.imageSmoothingEnabled = true;
        ctx.imageSmoothingQuality = 'high';

        // For retina displays, ensure sharp rendering
        if (dpr > 1) {
            const rect = canvas.getBoundingClientRect();
            canvas.width = rect.width * dpr;
            canvas.height = rect.height * dpr;
            canvas.style.width = `${rect.width}px`;
            canvas.style.height = `${rect.height}px`;
            ctx.scale(dpr, dpr);
        }
    }

    renderChart() {
        if (this.chart) {
            this.chart.destroy();
        }

        if (!this.canvasRef.el || !this.props.data) {
            return;
        }

        this.enhanceCanvasQuality(this.canvasRef.el);

        const config = this.getChartConfig();
        // eslint-disable-next-line no-undef
        this.chart = new Chart(this.canvasRef.el, config);
    }

    applyDatasetColorsAndLabel(data, chartType) {
        const colorScheme = cookie.get("color_scheme");
        const isPieChart = chartType === 'pie';

        if (data.datasets.length === 0) return;

        if (isPieChart) {
            // Pie charts: one color per slice
            const colors = [];
            const hoverColors = [];
            for (let i = 0; i < data.labels.length; i++) {
                const color = getColor(i, colorScheme, data.labels.length);
                colors.push(color);
                hoverColors.push(this.lightenColor(color, 0.15));
            }
            data.datasets[0].backgroundColor = colors;
            data.datasets[0].borderColor = '#fff';
            data.datasets[0].borderWidth = 0;
            data.datasets[0].borderAlign = 'center';
            data.datasets[0].hoverBackgroundColor = hoverColors;
            data.datasets[0].hoverBorderColor = '#fff';
            data.datasets[0].hoverBorderWidth = 0;
        } else {
            // Bar/line charts: one color per dataset (series)
            data.datasets.forEach((dataset, index) => {
                const color = getColor(index, colorScheme, data.datasets.length);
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

    getScaleConfig(chartType, data) {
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
            },
            title: {
                display: Boolean(widget.x_axis_label),
                text: widget.x_axis_label || '',
            },
        };

        // Y-axis configuration
        scales.y = {
            beginAtZero: true,
            stacked: data.stacked || false,
            grid: {
                display: widget.show_grid !== false,
            },
            title: {
                display: Boolean(widget.y_axis_label),
                text: widget.y_axis_label || '',
            },
        };

        return scales;
    }

    getChartConfig() {
        const chartType = this.props.widget.chart_type || 'bar';
        let data = this.props.data;
        const widget = this.props.widget;

        // Reorder pie segments for better label distribution
        if (chartType === 'pie') {
            data = reorderPieSegments(data);
            // Store reordered data for click handler
            this.chartData = data;
        } else {
            this.chartData = data;
        }

        this.applyDatasetColorsAndLabel(data, chartType);

        const config = {
            type: chartType,
            data: data,
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: false,
                layout: chartType === 'pie' && widget.show_legend === false ? {
                    padding: () => {
                        const dataset = data.datasets[0];
                        if (!dataset) return 50;

                        const labelCount = countVisibleLabels(dataset, data.labels);
                        return calculateDynamicPadding(labelCount);
                    }
                } : {},
                plugins: {
                    legend: {
                        display: widget.show_legend !== false,
                        position: widget.legend_position || 'right',
                    },
                    tooltip: {
                        enabled: true,
                    },
                },
                scales: this.getScaleConfig(chartType, data),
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

        // Register custom plugin for pie chart outlabels
        if (chartType === 'pie' && !this.pieOutlabelsRegistered) {
            registerPieOutlabelsPlugin();
            this.pieOutlabelsRegistered = true;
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

        // Check if this is a multi-widget (datasets have source_id)
        if (dataset && dataset.source_id) {
            // Multi-widget drill-down
            const rawXValues = dataset.raw_x_values || [];
            const xValue = rawXValues[dataIndex];

            if (xValue === undefined) {
                console.warn('No raw x value for drill-down');
                return;
            }

            await this.drilldownService.drilldown("/mystic_dashboard/multi_source_drilldown", {
                multi_widget_id: this.props.widget.id,
                source_id: dataset.source_id,
                x_value: xValue,
            });
        } else {
            // Single-widget drill-down
            const rawXValues = chartData.raw_x_values || [];
            const xValue = rawXValues[dataIndex];

            if (xValue === undefined) {
                console.warn('No raw x value for drill-down');
                return;
            }

            // Get raw series value if present
            let seriesValue = null;
            if (dataset) {
                seriesValue = dataset.raw_series_value;
            }

            await this.drilldownService.drilldown("/mystic_dashboard/chart_drilldown", {
                x_value: xValue,
                series_value: seriesValue,
            });
        }
    }
}
