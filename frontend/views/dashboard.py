
"""
Project Control Room - Dashboard View

Displays findings, employee tasks, questionnaire metrics,
and prioritized employee tasks.
"""

import streamlit as st
import requests

from frontend.api_client import get_dashboard

from frontend.styles import style_table


def render_dashboard() -> None:
    """Display the authenticated employee's dashboard."""

    st.subheader("Dashboard")
    st.caption("Overview of audit and compliance activity.")

    token = st.session_state.access_token

    # --- Reporting Period Filters ---

    period_options = {
        "All Time": "all",
        "Month": "month",
        "Quarter": "quarter",
        "Year": "year",
    }

    filter_col1, filter_col2 = st.columns(2)

    with filter_col1:
        report_period = st.selectbox(
            "Findings Reporting Period",
            options=list(period_options.keys()),
        )

    with filter_col2:
        report_period2 = st.selectbox(
            "Questionnaire Reporting Period",
            options=list(period_options.keys()),
        )

    findings_period = period_options[report_period]
    questionnaires_period = period_options[report_period2]

    try:
        with st.spinner("Loading dashboard..."):
            dashboard = get_dashboard(
                token,
                findings_period=findings_period,
                questionnaires_period=questionnaires_period,
            )

        # --- Findings Metrics ---

        st.subheader("Findings")

        findings = dashboard["findings"]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Total Findings",
            findings["total"],
            border=True,
        )

        col2.metric(
            "Open Findings",
            findings["open"],
            border=True,
        )

        col3.metric(
            "Closed Findings",
            findings["closed"],
            border=True,
        )

        # --- Employee Task Metrics ---

        st.subheader("My Tasks")

        tasks = dashboard["tasks"]

        task_col1, task_col2, task_col3 = st.columns(3)

        task_col1.metric(
            "Total Tasks",
            tasks["total"],
            border=True,
        )

        task_col2.metric(
            "Open Tasks",
            tasks["open"],
            border=True,
        )

        task_col3.metric(
            "Closed Tasks",
            tasks["closed"],
            border=True,
        )

        # --- Questionnaire Metrics ---

        st.subheader("Questionnaires")

        questionnaires = dashboard["questionnaires"]

        qnr_col1, qnr_col2, qnr_col3 = st.columns(3)

        qnr_col1.metric(
            "Total Questionnaires",
            questionnaires["total"],
            border=True,
        )

        qnr_col2.metric(
            "Open Questionnaires",
            questionnaires["open"],
            border=True,
        )

        qnr_col3.metric(
            "Closed Questionnaires",
            questionnaires["closed"],
            border=True,
        )

        # --- Prioritized Employee Tasks ---

        st.divider()

        st.subheader("My Top 5 Tasks")
        st.caption("Outstanding tasks ordered by due date and priority.")

        top_tasks = dashboard["top_tasks"]

        if not top_tasks:
            st.info("No outstanding tasks assigned to you.")

        else:
            st.dataframe(
                style_table(top_tasks),
                hide_index=True,
                width="stretch",
            )

    except requests.RequestException:
        st.error(
            "Unable to load dashboard at this time. "
            "Please try again later."
        )
