/** @odoo-module **/

import {Component, onWillStart, useEffect, useRef} from "@odoo/owl";
import {loadBundle} from "@web/core/assets";
import {useColorBinding} from "../hooks/use_color_binding";

export class ChartWidget extends Component {
    static template = "mystic_reports_dashboard.ChartWidget";
    static props = {
        widget: Object,
        data: Object,
    };

    setup() {
        this.canvasRef = useRef("canvas");
        this.chart = null;
        this.getColorForValue = useColorBinding();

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

    applyDatasetColorsAndLabel(data, chartType) {
        const isPieChart = chartType === 'pie';

        if (data.datasets.length === 0) {
            return;
        }

        if (isPieChart) {
            // Pie charts: one color per slice, bound to label value
            const colors = data.labels.map((label) => this.getColorForValue(label));
            data.datasets[0].backgroundColor = colors;
            data.datasets[0].borderColor = colors;
            data.datasets[0].borderWidth = 2;
        } else {
            // Bar/line charts: one color per dataset, bound to dataset label
            data.datasets.forEach((dataset) => {
                const label = dataset.label || 'Data';
                const color = this.getColorForValue(label);
                dataset.backgroundColor = color;
                dataset.borderColor = color;
                dataset.borderWidth = 2;
                dataset.label = label;
            });
        }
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
        const data = this.props.data;
        const widget = this.props.widget;

        this.applyDatasetColorsAndLabel(data, chartType);

        const config = {
            type: chartType,
            data: data,
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: false,
                plugins: {
                    legend: {
                        display: widget.show_legend !== false,
                        position: widget.legend_position || 'right',
                    },
                    tooltip: {
                        enabled: true,
                    }
                },
                scales: this.getScaleConfig(chartType, data),
            }
        };

        return config;
    }
}
