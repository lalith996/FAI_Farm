/**
 * FAI-Farm Dashboard Controller
 *
 * Manages data loading, chart rendering, and real-time updates
 */

class Dashboard {
    constructor() {
        this.charts = {};
        this.data = null;
        this.wsConnection = null;
        this.refreshInterval = null;

        this.init();
    }

    async init() {
        console.log('Initializing dashboard...');

        // Initialize charts
        this.initializeCharts();

        // Load initial data
        await this.loadData();

        // Setup event listeners
        this.setupEventListeners();

        // Setup WebSocket for real-time updates
        this.setupWebSocket();

        // Setup auto-refresh
        this.setupAutoRefresh();

        console.log('Dashboard initialized successfully');
    }

    initializeCharts() {
        // Time series chart
        this.charts.harvestTrend = new TimeSeriesChart('harvestTrendChart', {
            width: 1200,
            height: 400
        });

        // Heatmap
        this.charts.diseaseHeatmap = new HeatmapChart('diseaseHeatmap', {
            width: 400,
            height: 400
        });

        // Radial chart
        this.charts.agentRadial = new RadialChart('agentRadialChart', {
            width: 400,
            height: 400
        });

        // Stacked area chart
        this.charts.cellState = new StackedAreaChart('cellStateChart', {
            width: 1200,
            height: 400
        });
    }

    async loadData() {
        try {
            this.showLoading();

            const timeRange = document.getElementById('timeRangeSelect').value;
            const scenario = document.getElementById('scenarioSelect').value;
            const simulation = document.getElementById('simulationSelect').value;

            // Fetch data from API
            const [kpiData, simulationData, mlData] = await Promise.all([
                this.fetchKPIs(timeRange),
                this.fetchSimulationData(simulation, scenario),
                this.fetchMLPredictions(simulation)
            ]);

            this.data = {
                kpis: kpiData,
                simulation: simulationData,
                ml: mlData
            };

            // Update dashboard
            this.updateKPIs();
            this.updateCharts();
            this.updateInsights();
            this.updateSystemStatus();

            this.hideLoading();
        } catch (error) {
            console.error('Error loading data:', error);
            this.showError('Failed to load data. Please try again.');
            this.hideLoading();
        }
    }

    async fetchKPIs(timeRange) {
        // Parse time range
        const hours = timeRange === '24h' ? 24 :
                     timeRange === '7d' ? 168 :
                     timeRange === '30d' ? 720 : 9999;

        try {
            const response = await fetch(`/api/analytics/kpis?time_window_hours=${hours}`);
            if (!response.ok) throw new Error('Failed to fetch KPIs');
            return await response.json();
        } catch (error) {
            console.error('Error fetching KPIs:', error);
            return this.getMockKPIs();
        }
    }

    async fetchSimulationData(simulation, scenario) {
        try {
            let url = '/api/simulations';
            if (simulation === 'latest') {
                url += '?limit=1&order=desc';
            } else if (scenario !== 'all') {
                url += `?scenario=${scenario}`;
            }

            const response = await fetch(url);
            if (!response.ok) throw new Error('Failed to fetch simulation data');
            return await response.json();
        } catch (error) {
            console.error('Error fetching simulation data:', error);
            return this.getMockSimulationData();
        }
    }

    async fetchMLPredictions(simulation) {
        try {
            const response = await fetch(`/api/ml/predictions/${simulation}`);
            if (!response.ok) throw new Error('Failed to fetch ML predictions');
            return await response.json();
        } catch (error) {
            console.error('Error fetching ML predictions:', error);
            return this.getMockMLPredictions();
        }
    }

    updateKPIs() {
        const kpis = this.data.kpis;

        // Total Harvested
        if (kpis.harvest_efficiency) {
            document.getElementById('kpiTotalHarvested').textContent =
                (kpis.harvest_efficiency.value * 100).toFixed(0);
        }

        // Harvest Efficiency
        if (kpis.harvest_efficiency) {
            document.getElementById('kpiHarvestEfficiency').textContent =
                kpis.harvest_efficiency.value.toFixed(2);

            const change = document.getElementById('kpiEfficiencyChange');
            this.updateKPIChange(change, kpis.harvest_efficiency.status);
        }

        // Disease Rate
        if (kpis.disease_rate) {
            document.getElementById('kpiDiseaseRate').textContent =
                (kpis.disease_rate.value * 100).toFixed(1) + '%';

            const change = document.getElementById('kpiDiseaseChange');
            this.updateKPIChange(change, kpis.disease_rate.status, true);
        }

        // Agent Utilization
        if (kpis.agent_utilization) {
            document.getElementById('kpiAgentUtil').textContent =
                (kpis.agent_utilization.value * 100).toFixed(0) + '%';

            const change = document.getElementById('kpiUtilChange');
            this.updateKPIChange(change, kpis.agent_utilization.status);
        }
    }

    updateKPIChange(element, status, inverted = false) {
        const statusMap = {
            'excellent': '🟢 Excellent',
            'good': '🟢 Good',
            'warning': '🟡 Warning',
            'critical': '🔴 Critical'
        };

        element.textContent = statusMap[status] || '';

        element.className = 'kpi-change';
        if ((status === 'excellent' || status === 'good') !== inverted) {
            element.classList.add('positive');
        } else if (status === 'critical' || status === 'warning') {
            element.classList.add('negative');
        }
    }

    updateCharts() {
        // Harvest Trend
        if (this.data.simulation && this.data.simulation.items) {
            const metrics = this.data.simulation.items[0]?.metrics || this.generateMockMetrics();

            this.charts.harvestTrend.render(metrics, {
                xKey: 'step',
                yKeys: ['total_harvested', 'cells_growing', 'cells_diseased'],
                yLabels: ['Total Harvested', 'Growing Cells', 'Diseased Cells'],
                xLabel: 'Simulation Step',
                yLabel: 'Count',
                showLegend: true,
                animate: true
            });

            // Cell State Distribution
            this.charts.cellState.render(metrics, {
                xKey: 'step',
                keys: ['cells_ploughed', 'cells_sown', 'cells_growing', 'cells_harvested'],
                xLabel: 'Simulation Step',
                yLabel: 'Number of Cells',
                colors: ['#3498db', '#27ae60', '#f39c12', '#9b59b6']
            });
        }

        // Disease Heatmap
        const heatmapData = this.generateDiseaseHeatmapData();
        this.charts.diseaseHeatmap.render(heatmapData, {
            xKey: 'x',
            yKey: 'y',
            valueKey: 'disease_probability',
            colorScale: 'diverging',
            xLabel: 'X Position',
            yLabel: 'Y Position',
            cellSize: 15
        });

        // Agent Performance Radial
        const agentData = this.getAgentPerformanceData();
        this.charts.agentRadial.render(agentData, {
            labelKey: 'agent_type',
            valueKey: 'efficiency',
            maxValue: 100,
            innerRadius: 60
        });
    }

    updateInsights() {
        const insightsList = document.getElementById('insightsList');
        insightsList.innerHTML = '';

        const insights = this.data.simulation?.insights || this.generateInsights();

        insights.forEach(insight => {
            const li = document.createElement('li');
            li.textContent = insight;
            li.style.padding = '8px 0';
            li.style.borderBottom = '1px solid #ecf0f1';
            insightsList.appendChild(li);
        });
    }

    updateSystemStatus() {
        document.getElementById('activeSimsCount').textContent =
            this.data.simulation?.total_count || 0;

        document.getElementById('totalAgentsCount').textContent =
            this.data.simulation?.total_agents || 0;

        document.getElementById('cacheHitRate').textContent =
            '92.5%'; // Would come from API

        document.getElementById('lastUpdate').textContent =
            new Date().toLocaleTimeString();

        // ML Predictions
        if (this.data.ml) {
            document.getElementById('lowRiskCount').textContent = this.data.ml.low_risk || 0;
            document.getElementById('mediumRiskCount').textContent = this.data.ml.medium_risk || 0;
            document.getElementById('highRiskCount').textContent = this.data.ml.high_risk || 0;
            document.getElementById('modelAccuracy').textContent =
                (this.data.ml.accuracy * 100).toFixed(1) + '%';
        }
    }

    generateInsights() {
        return [
            '✅ Harvest rate is 15% above average',
            '⚠️ Disease outbreaks detected in 3 sectors',
            '✅ Water efficiency improved by 22%',
            '💡 Consider adding 2 more obstacle agents for disease control',
            '✅ Agent utilization is at optimal levels'
        ];
    }

    generateDiseaseHeatmapData() {
        const data = [];
        for (let x = 0; x < 20; x++) {
            for (let y = 0; y < 20; y++) {
                data.push({
                    x,
                    y,
                    disease_probability: Math.random() * Math.exp(-(x - 10) ** 2 / 50) * Math.exp(-(y - 10) ** 2 / 50)
                });
            }
        }
        return data;
    }

    getAgentPerformanceData() {
        return [
            { agent_type: 'Plough', efficiency: 85 },
            { agent_type: 'Sowing', efficiency: 92 },
            { agent_type: 'Water', efficiency: 78 },
            { agent_type: 'Obstacle', efficiency: 88 },
            { agent_type: 'Harvest', efficiency: 95 },
            { agent_type: 'Drone', efficiency: 82 }
        ];
    }

    generateMockMetrics() {
        const metrics = [];
        for (let step = 0; step < 100; step++) {
            metrics.push({
                step,
                total_harvested: Math.floor(step * 2.5 + Math.random() * 10),
                cells_ploughed: Math.max(0, 50 - step / 2 + Math.random() * 5),
                cells_sown: Math.min(80, step + Math.random() * 10),
                cells_growing: Math.min(60, step * 0.8 + Math.random() * 8),
                cells_harvested: Math.floor(step * 0.5 + Math.random() * 5),
                cells_diseased: Math.floor(Math.random() * 5 + Math.sin(step / 10) * 2),
                active_agents: 6 + Math.floor(Math.random() * 2)
            });
        }
        return metrics;
    }

    getMockKPIs() {
        return {
            harvest_efficiency: { value: 0.85, status: 'good', unit: 'harvest/step' },
            water_efficiency: { value: 1.5, status: 'excellent', unit: 'harvest/water' },
            disease_rate: { value: 0.08, status: 'good', unit: 'percentage' },
            agent_utilization: { value: 0.88, status: 'excellent', unit: 'percentage' }
        };
    }

    getMockSimulationData() {
        return {
            items: [{
                id: 1,
                scenario: 'medium',
                metrics: this.generateMockMetrics()
            }],
            total_count: 1,
            total_agents: 12,
            insights: this.generateInsights()
        };
    }

    getMockMLPredictions() {
        return {
            low_risk: 234,
            medium_risk: 45,
            high_risk: 12,
            accuracy: 0.923
        };
    }

    setupEventListeners() {
        document.getElementById('refreshBtn').addEventListener('click', () => {
            this.loadData();
        });

        document.getElementById('exportBtn').addEventListener('click', () => {
            this.exportReport();
        });

        document.getElementById('timeRangeSelect').addEventListener('change', () => {
            this.loadData();
        });

        document.getElementById('scenarioSelect').addEventListener('change', () => {
            this.loadData();
        });

        document.getElementById('simulationSelect').addEventListener('change', () => {
            this.loadData();
        });
    }

    setupWebSocket() {
        try {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const wsUrl = `${protocol}//${window.location.host}/ws/dashboard_${Date.now()}`;

            this.wsConnection = new WebSocket(wsUrl);

            this.wsConnection.onopen = () => {
                console.log('WebSocket connected');
                // Subscribe to simulation updates
                this.wsConnection.send(JSON.stringify({
                    type: 'subscribe',
                    channels: ['simulation_updates', 'metrics']
                }));
            };

            this.wsConnection.onmessage = (event) => {
                const message = JSON.parse(event.data);
                this.handleWebSocketMessage(message);
            };

            this.wsConnection.onerror = (error) => {
                console.error('WebSocket error:', error);
            };

            this.wsConnection.onclose = () => {
                console.log('WebSocket disconnected, reconnecting in 5s...');
                setTimeout(() => this.setupWebSocket(), 5000);
            };
        } catch (error) {
            console.error('WebSocket setup failed:', error);
        }
    }

    handleWebSocketMessage(message) {
        console.log('WebSocket message:', message);

        if (message.type === 'simulation_progress') {
            // Update progress indicators
            this.updateProgress(message.data);
        } else if (message.type === 'metrics_update') {
            // Update charts with new data
            this.updateChartsIncremental(message.data);
        }
    }

    updateProgress(data) {
        // Update progress indicators
        console.log('Progress update:', data);
    }

    updateChartsIncremental(data) {
        // Incrementally update charts
        console.log('Metrics update:', data);
    }

    setupAutoRefresh() {
        // Refresh every 30 seconds
        this.refreshInterval = setInterval(() => {
            console.log('Auto-refreshing dashboard...');
            this.loadData();
        }, 30000);
    }

    async exportReport() {
        try {
            const response = await fetch('/api/reports/generate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    report_type: 'executive_summary',
                    format: 'html'
                })
            });

            if (response.ok) {
                const blob = await response.blob();
                const url = window.URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `fai-farm-report-${new Date().toISOString().split('T')[0]}.html`;
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                window.URL.revokeObjectURL(url);
            } else {
                throw new Error('Export failed');
            }
        } catch (error) {
            console.error('Error exporting report:', error);
            alert('Failed to export report. Please try again.');
        }
    }

    showLoading() {
        // Show loading indicators
        const containers = document.querySelectorAll('.chart-container');
        containers.forEach(container => {
            container.innerHTML = '<div class="loading"><div class="spinner"></div></div>';
        });
    }

    hideLoading() {
        // Loading is hidden when charts are rendered
    }

    showError(message) {
        alert(message);
    }

    destroy() {
        // Cleanup
        if (this.wsConnection) {
            this.wsConnection.close();
        }

        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }

        Object.values(this.charts).forEach(chart => chart.destroy());
    }
}

// Initialize dashboard when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.dashboard = new Dashboard();
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
    if (window.dashboard) {
        window.dashboard.destroy();
    }
});
