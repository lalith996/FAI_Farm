/**
 * FAI-Farm Advanced D3.js Visualizations
 *
 * Provides interactive charts and visualizations for simulation data:
 * - Time series charts
 * - Heatmaps
 * - Network graphs
 * - Sankey diagrams
 * - Radial charts
 */

// Color schemes
const COLORS = {
    primary: '#2c3e50',
    secondary: '#3498db',
    success: '#27ae60',
    warning: '#f39c12',
    danger: '#e74c3c',
    info: '#16a085',
    purple: '#9b59b6',
    orange: '#e67e22',

    // Status colors
    excellent: '#27ae60',
    good: '#2ecc71',
    warning: '#f39c12',
    critical: '#e74c3c',

    // Sequential scale
    sequential: ['#ecf0f1', '#bdc3c7', '#95a5a6', '#7f8c8d', '#34495e'],

    // Categorical scale
    categorical: ['#3498db', '#e74c3c', '#27ae60', '#f39c12', '#9b59b6', '#16a085', '#e67e22', '#2c3e50']
};

/**
 * Base chart class with common functionality
 */
class BaseChart {
    constructor(containerId, options = {}) {
        this.container = d3.select(`#${containerId}`);
        this.options = {
            margin: { top: 20, right: 30, bottom: 40, left: 50 },
            width: 800,
            height: 400,
            ...options
        };

        this.width = this.options.width - this.options.margin.left - this.options.margin.right;
        this.height = this.options.height - this.options.margin.top - this.options.margin.bottom;

        this.svg = null;
        this.tooltip = this._createTooltip();
    }

    _createTooltip() {
        return d3.select('body')
            .append('div')
            .attr('class', 'd3-tooltip')
            .style('opacity', 0);
    }

    _showTooltip(html, event) {
        this.tooltip
            .html(html)
            .style('left', (event.pageX + 10) + 'px')
            .style('top', (event.pageY - 10) + 'px')
            .classed('show', true)
            .style('opacity', 1);
    }

    _hideTooltip() {
        this.tooltip
            .classed('show', false)
            .style('opacity', 0);
    }

    _initSvg() {
        this.container.selectAll('*').remove();

        this.svg = this.container
            .append('svg')
            .attr('width', this.options.width)
            .attr('height', this.options.height)
            .append('g')
            .attr('transform', `translate(${this.options.margin.left},${this.options.margin.top})`);
    }

    destroy() {
        if (this.tooltip) {
            this.tooltip.remove();
        }
        if (this.container) {
            this.container.selectAll('*').remove();
        }
    }
}

/**
 * Time series line chart
 */
class TimeSeriesChart extends BaseChart {
    constructor(containerId, options = {}) {
        super(containerId, options);
    }

    render(data, config = {}) {
        this._initSvg();

        const {
            xKey = 'step',
            yKeys = ['total_harvested'],
            yLabels = null,
            xLabel = 'Step',
            yLabel = 'Value',
            showLegend = true,
            animate = true
        } = config;

        // Scales
        const x = d3.scaleLinear()
            .domain(d3.extent(data, d => d[xKey]))
            .range([0, this.width]);

        const yValues = data.flatMap(d => yKeys.map(k => d[k]));
        const y = d3.scaleLinear()
            .domain([0, d3.max(yValues)])
            .nice()
            .range([this.height, 0]);

        // Axes
        const xAxis = d3.axisBottom(x);
        const yAxis = d3.axisLeft(y);

        this.svg.append('g')
            .attr('class', 'x-axis')
            .attr('transform', `translate(0,${this.height})`)
            .call(xAxis)
            .append('text')
            .attr('x', this.width / 2)
            .attr('y', 35)
            .attr('fill', COLORS.primary)
            .style('text-anchor', 'middle')
            .text(xLabel);

        this.svg.append('g')
            .attr('class', 'y-axis')
            .call(yAxis)
            .append('text')
            .attr('transform', 'rotate(-90)')
            .attr('y', -40)
            .attr('x', -this.height / 2)
            .attr('fill', COLORS.primary)
            .style('text-anchor', 'middle')
            .text(yLabel);

        // Line generator
        const line = d3.line()
            .x(d => x(d[xKey]))
            .y(d => y(d.value))
            .curve(d3.curveMonotoneX);

        // Draw lines
        yKeys.forEach((key, i) => {
            const lineData = data.map(d => ({
                [xKey]: d[xKey],
                value: d[key]
            }));

            const path = this.svg.append('path')
                .datum(lineData)
                .attr('class', `line line-${i}`)
                .attr('fill', 'none')
                .attr('stroke', COLORS.categorical[i % COLORS.categorical.length])
                .attr('stroke-width', 2)
                .attr('d', line);

            if (animate) {
                const totalLength = path.node().getTotalLength();
                path
                    .attr('stroke-dasharray', totalLength + ' ' + totalLength)
                    .attr('stroke-dashoffset', totalLength)
                    .transition()
                    .duration(1500)
                    .ease(d3.easeLinear)
                    .attr('stroke-dashoffset', 0);
            }

            // Add points
            this.svg.selectAll(`.point-${i}`)
                .data(lineData)
                .enter()
                .append('circle')
                .attr('class', `point point-${i}`)
                .attr('cx', d => x(d[xKey]))
                .attr('cy', d => y(d.value))
                .attr('r', 3)
                .attr('fill', COLORS.categorical[i % COLORS.categorical.length])
                .style('opacity', 0)
                .on('mouseover', (event, d) => {
                    d3.select(event.target).attr('r', 6);
                    this._showTooltip(
                        `<strong>${yLabels ? yLabels[i] : key}</strong><br/>` +
                        `${xLabel}: ${d[xKey]}<br/>` +
                        `Value: ${d.value.toFixed(2)}`,
                        event
                    );
                })
                .on('mouseout', (event) => {
                    d3.select(event.target).attr('r', 3);
                    this._hideTooltip();
                })
                .transition()
                .delay((d, j) => animate ? j * 2 : 0)
                .duration(300)
                .style('opacity', 1);
        });

        // Legend
        if (showLegend) {
            const legend = this.svg.append('g')
                .attr('class', 'legend')
                .attr('transform', `translate(${this.width - 150}, 0)`);

            yKeys.forEach((key, i) => {
                const legendRow = legend.append('g')
                    .attr('transform', `translate(0, ${i * 20})`);

                legendRow.append('rect')
                    .attr('width', 15)
                    .attr('height', 15)
                    .attr('fill', COLORS.categorical[i % COLORS.categorical.length]);

                legendRow.append('text')
                    .attr('x', 20)
                    .attr('y', 12)
                    .text(yLabels ? yLabels[i] : key)
                    .style('font-size', '12px');
            });
        }
    }
}

/**
 * Heatmap chart
 */
class HeatmapChart extends BaseChart {
    constructor(containerId, options = {}) {
        super(containerId, options);
    }

    render(data, config = {}) {
        this._initSvg();

        const {
            xKey = 'x',
            yKey = 'y',
            valueKey = 'value',
            colorScale = 'sequential',
            xLabel = 'X',
            yLabel = 'Y',
            cellSize = 20
        } = config;

        // Get unique x and y values
        const xValues = [...new Set(data.map(d => d[xKey]))].sort((a, b) => a - b);
        const yValues = [...new Set(data.map(d => d[yKey]))].sort((a, b) => a - b);

        // Color scale
        const colorRange = colorScale === 'sequential' ? COLORS.sequential :
                          colorScale === 'diverging' ? ['#e74c3c', '#ecf0f1', '#27ae60'] :
                          COLORS.categorical;

        const color = d3.scaleQuantize()
            .domain([d3.min(data, d => d[valueKey]), d3.max(data, d => d[valueKey])])
            .range(colorRange);

        // Scales
        const x = d3.scaleBand()
            .domain(xValues)
            .range([0, xValues.length * cellSize])
            .padding(0.05);

        const y = d3.scaleBand()
            .domain(yValues)
            .range([0, yValues.length * cellSize])
            .padding(0.05);

        // Draw cells
        this.svg.selectAll('rect')
            .data(data)
            .enter()
            .append('rect')
            .attr('x', d => x(d[xKey]))
            .attr('y', d => y(d[yKey]))
            .attr('width', x.bandwidth())
            .attr('height', y.bandwidth())
            .attr('fill', d => color(d[valueKey]))
            .style('opacity', 0)
            .on('mouseover', (event, d) => {
                d3.select(event.target).style('stroke', '#000').style('stroke-width', 2);
                this._showTooltip(
                    `<strong>${xLabel}: ${d[xKey]}, ${yLabel}: ${d[yKey]}</strong><br/>` +
                    `Value: ${d[valueKey].toFixed(2)}`,
                    event
                );
            })
            .on('mouseout', (event) => {
                d3.select(event.target).style('stroke', 'none');
                this._hideTooltip();
            })
            .transition()
            .duration(500)
            .delay((d, i) => i * 5)
            .style('opacity', 1);

        // Axes
        this.svg.append('g')
            .attr('transform', `translate(0,${yValues.length * cellSize})`)
            .call(d3.axisBottom(x).tickValues(xValues.filter((_, i) => i % 5 === 0)))
            .append('text')
            .attr('x', xValues.length * cellSize / 2)
            .attr('y', 30)
            .attr('fill', COLORS.primary)
            .style('text-anchor', 'middle')
            .text(xLabel);

        this.svg.append('g')
            .call(d3.axisLeft(y).tickValues(yValues.filter((_, i) => i % 5 === 0)))
            .append('text')
            .attr('transform', 'rotate(-90)')
            .attr('y', -30)
            .attr('x', -yValues.length * cellSize / 2)
            .attr('fill', COLORS.primary)
            .style('text-anchor', 'middle')
            .text(yLabel);

        // Color legend
        const legendHeight = 200;
        const legendWidth = 20;
        const legend = this.svg.append('g')
            .attr('class', 'legend')
            .attr('transform', `translate(${xValues.length * cellSize + 40}, 0)`);

        const legendScale = d3.scaleLinear()
            .domain([d3.min(data, d => d[valueKey]), d3.max(data, d => d[valueKey])])
            .range([legendHeight, 0]);

        const legendAxis = d3.axisRight(legendScale).ticks(5);

        // Gradient
        const defs = this.svg.append('defs');
        const linearGradient = defs.append('linearGradient')
            .attr('id', 'legend-gradient')
            .attr('x1', '0%')
            .attr('y1', '100%')
            .attr('x2', '0%')
            .attr('y2', '0%');

        colorRange.forEach((color, i) => {
            linearGradient.append('stop')
                .attr('offset', `${(i / (colorRange.length - 1)) * 100}%`)
                .attr('stop-color', color);
        });

        legend.append('rect')
            .attr('width', legendWidth)
            .attr('height', legendHeight)
            .style('fill', 'url(#legend-gradient)');

        legend.append('g')
            .attr('transform', `translate(${legendWidth}, 0)`)
            .call(legendAxis);
    }
}

/**
 * Radial bar chart (for KPIs)
 */
class RadialChart extends BaseChart {
    constructor(containerId, options = {}) {
        super(containerId, {
            ...options,
            margin: { top: 20, right: 20, bottom: 20, left: 20 }
        });
        this.radius = Math.min(this.width, this.height) / 2;
    }

    render(data, config = {}) {
        this._initSvg();

        const {
            labelKey = 'label',
            valueKey = 'value',
            maxValue = 100,
            innerRadius = 60,
            colors = COLORS.categorical
        } = config;

        // Move to center
        this.svg.attr('transform',
            `translate(${this.options.margin.left + this.width / 2},${this.options.margin.top + this.height / 2})`
        );

        // Scales
        const x = d3.scaleBand()
            .domain(data.map(d => d[labelKey]))
            .range([0, 2 * Math.PI])
            .padding(0.1);

        const y = d3.scaleRadial()
            .domain([0, maxValue])
            .range([innerRadius, this.radius]);

        // Draw bars
        this.svg.selectAll('path')
            .data(data)
            .enter()
            .append('path')
            .attr('fill', (d, i) => colors[i % colors.length])
            .attr('d', d3.arc()
                .innerRadius(innerRadius)
                .outerRadius(d => y(d[valueKey]))
                .startAngle(d => x(d[labelKey]))
                .endAngle(d => x(d[labelKey]) + x.bandwidth())
                .padAngle(0.01)
                .padRadius(innerRadius)
            )
            .style('opacity', 0)
            .on('mouseover', (event, d) => {
                d3.select(event.target).style('opacity', 0.8);
                this._showTooltip(
                    `<strong>${d[labelKey]}</strong><br/>` +
                    `Value: ${d[valueKey].toFixed(1)}`,
                    event
                );
            })
            .on('mouseout', (event) => {
                d3.select(event.target).style('opacity', 1);
                this._hideTooltip();
            })
            .transition()
            .duration(1000)
            .delay((d, i) => i * 100)
            .style('opacity', 1);

        // Labels
        this.svg.selectAll('text')
            .data(data)
            .enter()
            .append('text')
            .attr('text-anchor', 'middle')
            .attr('transform', d => {
                const angle = x(d[labelKey]) + x.bandwidth() / 2;
                const labelRadius = this.radius + 20;
                return `rotate(${(angle * 180 / Math.PI) - 90}) translate(${labelRadius},0)`;
            })
            .text(d => d[labelKey])
            .style('font-size', '10px')
            .style('opacity', 0)
            .transition()
            .duration(500)
            .delay(1000)
            .style('opacity', 1);
    }
}

/**
 * Stacked area chart
 */
class StackedAreaChart extends BaseChart {
    constructor(containerId, options = {}) {
        super(containerId, options);
    }

    render(data, config = {}) {
        this._initSvg();

        const {
            xKey = 'step',
            keys = [],
            xLabel = 'Step',
            yLabel = 'Value',
            colors = COLORS.categorical
        } = config;

        // Stack the data
        const stack = d3.stack()
            .keys(keys)
            .order(d3.stackOrderNone)
            .offset(d3.stackOffsetNone);

        const series = stack(data);

        // Scales
        const x = d3.scaleLinear()
            .domain(d3.extent(data, d => d[xKey]))
            .range([0, this.width]);

        const y = d3.scaleLinear()
            .domain([0, d3.max(series, d => d3.max(d, d => d[1]))])
            .nice()
            .range([this.height, 0]);

        // Area generator
        const area = d3.area()
            .x(d => x(d.data[xKey]))
            .y0(d => y(d[0]))
            .y1(d => y(d[1]))
            .curve(d3.curveMonotoneX);

        // Draw areas
        this.svg.selectAll('.layer')
            .data(series)
            .enter()
            .append('path')
            .attr('class', 'layer')
            .attr('fill', (d, i) => colors[i % colors.length])
            .attr('d', area)
            .style('opacity', 0.7)
            .on('mouseover', (event, d) => {
                d3.select(event.target).style('opacity', 1);
            })
            .on('mouseout', (event) => {
                d3.select(event.target).style('opacity', 0.7);
            });

        // Axes
        this.svg.append('g')
            .attr('transform', `translate(0,${this.height})`)
            .call(d3.axisBottom(x))
            .append('text')
            .attr('x', this.width / 2)
            .attr('y', 35)
            .attr('fill', COLORS.primary)
            .style('text-anchor', 'middle')
            .text(xLabel);

        this.svg.append('g')
            .call(d3.axisLeft(y))
            .append('text')
            .attr('transform', 'rotate(-90)')
            .attr('y', -40)
            .attr('x', -this.height / 2)
            .attr('fill', COLORS.primary)
            .style('text-anchor', 'middle')
            .text(yLabel);

        // Legend
        const legend = this.svg.append('g')
            .attr('class', 'legend')
            .attr('transform', `translate(${this.width - 150}, 0)`);

        keys.forEach((key, i) => {
            const legendRow = legend.append('g')
                .attr('transform', `translate(0, ${i * 20})`);

            legendRow.append('rect')
                .attr('width', 15)
                .attr('height', 15)
                .attr('fill', colors[i % colors.length]);

            legendRow.append('text')
                .attr('x', 20)
                .attr('y', 12)
                .text(key)
                .style('font-size', '12px');
        });
    }
}

// Export classes
if (typeof module !== 'undefined' && module.exports) {
    module.exports = {
        TimeSeriesChart,
        HeatmapChart,
        RadialChart,
        StackedAreaChart,
        COLORS
    };
}
