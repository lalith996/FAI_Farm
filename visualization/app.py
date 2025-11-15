"""Flask application for advanced visualization dashboard.

Serves the D3.js-powered dashboard with real-time data integration.
"""

from flask import Flask, render_template, jsonify, request, send_from_directory
from flask_cors import CORS
import logging
from pathlib import Path

from config import get_config
from core.database import DatabaseManager
from analytics.analyzer import SimulationAnalyzer, PerformanceAnalyzer
from analytics.kpi_tracker import KPITracker
from analytics.reporter import ReportGenerator, ReportType, ReportFormat

logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(
    __name__,
    template_folder='templates',
    static_folder='static'
)
CORS(app)

# Configuration
config = get_config()
db_manager = DatabaseManager(config.database.url)

# Initialize analytics
analyzer = SimulationAnalyzer(db_manager)
perf_analyzer = PerformanceAnalyzer(db_manager)
kpi_tracker = KPITracker(db_manager)
report_generator = ReportGenerator(db_manager)


@app.route('/')
def index():
    """Render the main dashboard."""
    return render_template('dashboard.html')


@app.route('/api/analytics/kpis')
def get_kpis():
    """Get current KPIs."""
    time_window_hours = request.args.get('time_window_hours', 24, type=int)
    kpis = kpi_tracker.get_current_kpis(time_window_hours)
    return jsonify(kpis)


@app.route('/api/analytics/kpis/summary')
def get_kpi_summary():
    """Get comprehensive KPI summary."""
    summary = kpi_tracker.get_kpi_summary()
    return jsonify(summary)


@app.route('/api/analytics/trends/<kpi_type>')
def get_kpi_trends(kpi_type):
    """Get KPI trends."""
    days = request.args.get('days', 7, type=int)
    granularity = request.args.get('granularity', 'day')

    from analytics.kpi_tracker import KPIType

    try:
        kpi_enum = KPIType[kpi_type.upper()]
        trends_df = kpi_tracker.get_kpi_trends(kpi_enum, days, granularity)
        return jsonify(trends_df.to_dict(orient='records'))
    except KeyError:
        return jsonify({'error': f'Invalid KPI type: {kpi_type}'}), 400


@app.route('/api/simulations/<int:simulation_id>/analysis')
def get_simulation_analysis(simulation_id):
    """Get detailed simulation analysis."""
    try:
        analysis = analyzer.analyze_simulation(simulation_id)
        return jsonify(analysis)
    except Exception as e:
        logger.error(f"Failed to analyze simulation {simulation_id}: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/simulations/compare')
def compare_simulations():
    """Compare multiple simulations."""
    sim_ids = request.args.get('ids', '').split(',')
    try:
        sim_ids = [int(sid) for sid in sim_ids if sid]
        comparison_df = analyzer.compare_simulations(sim_ids)
        return jsonify(comparison_df.to_dict(orient='records'))
    except ValueError:
        return jsonify({'error': 'Invalid simulation IDs'}), 400


@app.route('/api/analytics/agent-performance')
def get_agent_performance():
    """Get agent performance analysis."""
    scenario = request.args.get('scenario')
    analysis = perf_analyzer.analyze_agent_types(scenario)
    return jsonify(analysis)


@app.route('/api/analytics/scenario-benchmarks')
def get_scenario_benchmarks():
    """Get scenario performance benchmarks."""
    benchmarks = perf_analyzer.benchmark_scenario_performance()
    return jsonify(benchmarks)


@app.route('/api/reports/generate', methods=['POST'])
def generate_report():
    """Generate a report."""
    try:
        data = request.get_json()
        report_type_str = data.get('report_type', 'executive_summary')
        format_str = data.get('format', 'markdown')

        report_type = ReportType[report_type_str.upper()]
        report_format = ReportFormat[format_str.upper()]

        # Generate report
        report_path = report_generator.generate_report(
            report_type,
            report_format,
            **data.get('params', {})
        )

        # Send file
        report_dir = Path(report_path).parent
        filename = Path(report_path).name

        return send_from_directory(report_dir, filename, as_attachment=True)

    except Exception as e:
        logger.error(f"Failed to generate report: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/ml/predictions/<int:simulation_id>')
def get_ml_predictions(simulation_id):
    """Get ML disease predictions for a simulation."""
    try:
        # This would integrate with the ML model
        # For now, return mock data
        return jsonify({
            'simulation_id': simulation_id,
            'low_risk': 234,
            'medium_risk': 45,
            'high_risk': 12,
            'accuracy': 0.923,
            'model_name': 'disease_ensemble',
            'timestamp': 'now'
        })
    except Exception as e:
        logger.error(f"Failed to get ML predictions: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/api/health')
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'service': 'visualization',
        'version': '2.0.0'
    })


@app.errorhandler(404)
def not_found(error):
    """404 error handler."""
    return jsonify({'error': 'Not found'}), 404


@app.errorhandler(500)
def internal_error(error):
    """500 error handler."""
    logger.error(f"Internal error: {error}")
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    app.run(
        host='0.0.0.0',
        port=5001,
        debug=config.environment == 'development'
    )
