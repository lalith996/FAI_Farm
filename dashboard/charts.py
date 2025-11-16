"""Chart generation utilities for dashboard."""

import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import pandas as pd
from typing import Dict, Any, List
import numpy as np


def create_kpi_cards(metrics: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate KPI card data.

    Args:
        metrics: Metrics dictionary

    Returns:
        Dictionary with KPI data
    """
    return {
        "total_harvested": metrics.get("total_harvested", 0),
        "water_efficiency": metrics.get("total_harvested", 0) / max(metrics.get("total_water", 1), 1),
        "completion_rate": metrics.get("completion_rate", 0) * 100,
        "makespan": metrics.get("makespan", 0)
    }


def create_agent_activity_chart(agent_data: List[Dict[str, Any]]) -> go.Figure:
    """
    Create agent activity Gantt chart.

    Args:
        agent_data: List of agent activity records

    Returns:
        Plotly figure
    """
    if not agent_data:
        return go.Figure()

    df = pd.DataFrame(agent_data)

    fig = px.timeline(
        df,
        x_start="start_time",
        x_end="end_time",
        y="agent_id",
        color="task_type",
        title="Agent Activity Timeline"
    )

    fig.update_yaxes(autorange="reversed")
    return fig


def create_resource_utilization_chart(resource_data: Dict[str, List[float]]) -> go.Figure:
    """
    Create resource utilization chart.

    Args:
        resource_data: Dictionary mapping resource types to utilization over time

    Returns:
        Plotly figure
    """
    fig = go.Figure()

    for resource_type, utilization in resource_data.items():
        fig.add_trace(go.Scatter(
            y=utilization,
            mode='lines',
            name=resource_type,
            stackgroup='one'
        ))

    fig.update_layout(
        title="Resource Utilization Over Time",
        xaxis_title="Time Step",
        yaxis_title="Utilization",
        hovermode="x unified"
    )

    return fig


def create_cell_state_pie_chart(state_counts: Dict[str, int]) -> go.Figure:
    """
    Create pie chart of cell states.

    Args:
        state_counts: Dictionary mapping states to counts

    Returns:
        Plotly figure
    """
    labels = list(state_counts.keys())
    values = list(state_counts.values())

    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=values,
        hole=0.3
    )])

    fig.update_layout(title="Cell State Distribution")

    return fig


def create_performance_comparison(scenarios: Dict[str, Dict[str, float]]) -> go.Figure:
    """
    Create comparison chart across scenarios.

    Args:
        scenarios: Dictionary mapping scenario names to metrics

    Returns:
        Plotly figure
    """
    metrics = ['Total Harvested', 'Water Used', 'Makespan', 'Tasks Completed']
    scenarios_list = list(scenarios.keys())

    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=metrics
    )

    for i, metric in enumerate(metrics):
        row = i // 2 + 1
        col = i % 2 + 1

        values = [scenarios[s].get(metric.lower().replace(' ', '_'), 0) for s in scenarios_list]

        fig.add_trace(
            go.Bar(x=scenarios_list, y=values, name=metric),
            row=row, col=col
        )

    fig.update_layout(height=600, showlegend=False, title_text="Scenario Comparison")

    return fig


def create_heatmap(grid_state: np.ndarray, title: str = "Farm Grid") -> go.Figure:
    """
    Create grid heatmap.

    Args:
        grid_state: 2D numpy array
        title: Chart title

    Returns:
        Plotly figure
    """
    fig = go.Figure(data=go.Heatmap(
        z=grid_state,
        colorscale='Viridis'
    ))

    fig.update_layout(
        title=title,
        xaxis_title="X Position",
        yaxis_title="Y Position"
    )

    return fig
