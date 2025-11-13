"""Streamlit dashboard for FAI-Farm visualization."""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))


def create_grid_heatmap(grid_state, title="Farm Grid State"):
    """
    Create a heatmap visualization of the grid.

    Args:
        grid_state: 2D array of cell states
        title: Plot title

    Returns:
        Plotly figure
    """
    fig = px.imshow(
        grid_state,
        labels=dict(x="X", y="Y", color="State"),
        title=title,
        color_continuous_scale="RdYlGn",
        aspect="equal"
    )
    return fig


def create_metrics_dashboard(metrics_df):
    """
    Create comprehensive metrics dashboard.

    Args:
        metrics_df: DataFrame with metrics over time

    Returns:
        Plotly figure
    """
    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=(
            'Total Harvested Over Time',
            'Water Usage Over Time',
            'Cell States Distribution',
            'Agent Activity'
        )
    )

    # Total Harvested
    if 'Total_Harvested' in metrics_df.columns:
        fig.add_trace(
            go.Scatter(
                x=metrics_df.index,
                y=metrics_df['Total_Harvested'],
                mode='lines',
                name='Harvested'
            ),
            row=1, col=1
        )

    # Water Usage
    if 'Total_Water_Used' in metrics_df.columns:
        fig.add_trace(
            go.Scatter(
                x=metrics_df.index,
                y=metrics_df['Total_Water_Used'],
                mode='lines',
                name='Water Used',
                line=dict(color='blue')
            ),
            row=1, col=2
        )

    # Cell States
    state_columns = [
        'Unprepared_Cells', 'Ploughed_Cells', 'Growing_Cells',
        'Ready_Harvest_Cells', 'Harvested_Cells', 'Diseased_Cells'
    ]
    for col in state_columns:
        if col in metrics_df.columns:
            fig.add_trace(
                go.Scatter(
                    x=metrics_df.index,
                    y=metrics_df[col],
                    mode='lines',
                    name=col.replace('_Cells', '')
                ),
                row=2, col=1
            )

    # Agent Activity
    if 'Active_Agents' in metrics_df.columns and 'Completed_Tasks' in metrics_df.columns:
        fig.add_trace(
            go.Scatter(
                x=metrics_df.index,
                y=metrics_df['Active_Agents'],
                mode='lines',
                name='Active Agents'
            ),
            row=2, col=2
        )
        fig.add_trace(
            go.Scatter(
                x=metrics_df.index,
                y=metrics_df['Completed_Tasks'],
                mode='lines',
                name='Tasks Completed'
            ),
            row=2, col=2
        )

    fig.update_layout(height=800, showlegend=True)
    return fig


def main():
    """Main Streamlit application."""
    st.set_page_config(
        page_title="FAI-Farm Dashboard",
        page_icon="🚜",
        layout="wide"
    )

    st.title("🚜 FAI-Farm Multi-Agent Simulation Dashboard")
    st.markdown("---")

    # Sidebar controls
    st.sidebar.header("Simulation Controls")

    # Check if simulation data exists
    data_file = Path("data/simulation_results.csv")

    if not data_file.exists():
        st.warning("⚠️ No simulation data found. Please run the simulation first:")
        st.code("python run.py --scenario small", language="bash")
        st.info("The dashboard will automatically load data once the simulation is run.")
        return

    # Load data
    try:
        metrics_df = pd.read_csv(data_file)

        if metrics_df.empty:
            st.error("Simulation data file is empty.")
            return

        # Main content
        col1, col2, col3, col4 = st.columns(4)

        with col1:
            st.metric(
                "Total Harvested",
                f"{metrics_df['Total_Harvested'].iloc[-1]:.2f}" if 'Total_Harvested' in metrics_df else "N/A"
            )

        with col2:
            st.metric(
                "Water Used",
                f"{metrics_df['Total_Water_Used'].iloc[-1]:.2f}" if 'Total_Water_Used' in metrics_df else "N/A"
            )

        with col3:
            st.metric(
                "Tasks Completed",
                f"{int(metrics_df['Completed_Tasks'].iloc[-1])}" if 'Completed_Tasks' in metrics_df else "N/A"
            )

        with col4:
            st.metric(
                "Disease Incidents",
                f"{int(metrics_df['Disease_Incidents'].iloc[-1])}" if 'Disease_Incidents' in metrics_df else "N/A"
            )

        st.markdown("---")

        # Metrics Dashboard
        st.subheader("📊 Metrics Over Time")
        fig = create_metrics_dashboard(metrics_df)
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")

        # Cell State Details
        st.subheader("🌾 Cell State Breakdown")

        state_cols = st.columns(3)

        with state_cols[0]:
            if 'Growing_Cells' in metrics_df:
                st.line_chart(metrics_df['Growing_Cells'], height=200)
                st.caption("Growing Cells")

        with state_cols[1]:
            if 'Ready_Harvest_Cells' in metrics_df:
                st.line_chart(metrics_df['Ready_Harvest_Cells'], height=200)
                st.caption("Ready to Harvest")

        with state_cols[2]:
            if 'Diseased_Cells' in metrics_df:
                st.line_chart(metrics_df['Diseased_Cells'], height=200)
                st.caption("Diseased Cells")

        st.markdown("---")

        # Data Table
        with st.expander("📋 View Raw Data"):
            st.dataframe(metrics_df, use_container_width=True)

        # Download button
        csv = metrics_df.to_csv(index=False).encode('utf-8')
        st.download_button(
            label="📥 Download Metrics CSV",
            data=csv,
            file_name="farm_metrics.csv",
            mime="text/csv",
        )

        # Reasoning Trace
        st.markdown("---")
        st.subheader("🧠 Reasoning Trace")

        trace_file = Path("data/reasoning_trace.txt")
        if trace_file.exists():
            with open(trace_file, 'r') as f:
                trace_content = f.read()
            st.text_area("Reasoning Steps", trace_content, height=300)
        else:
            st.info("No reasoning trace available yet.")

    except Exception as e:
        st.error(f"Error loading data: {e}")
        st.exception(e)


if __name__ == "__main__":
    main()
