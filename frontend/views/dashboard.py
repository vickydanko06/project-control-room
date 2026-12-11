"""
Project Control Room - Dashboard View

Displays findings, employee tasks, questionnaire metrics
and prioritized employee tasks.
"""

import streamlit as st
import requests

from frontend.api_client import get_dashboard


def render_dashboard() -> None:
    """Display the authenticated employee's dashboard."""

    st.subheader("Dashboard")

    token = st.session_state.access_token

    period_options = {
        "All Time": "all",
        "Month": "month",
        "Quarter": "quarter",
        "Year": "year",
    }

    report_period = st.selectbox(
        "Findings Reporting Period",
        options=list(period_options.keys())
    )

    findings_period = period_options[report_period]

    report_period2 = st.selectbox("Questionnaire Reporting Period", options=list(period_options.keys()))

    questionnaires_period = period_options[report_period2]
    try:
        with st.spinner("Loading dashboard..."):
            dashboard = get_dashboard(
                token,
                findings_period=findings_period,
                questionnaires_period =questionnaires_period
            )


        st.subheader("Findings")


        findings = dashboard["findings"]

        # Create three columns
        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Total Findings:",findings["total"])

        with col2:

            st.metric("Open Findings",findings["open"])

        with col3:
            st.metric("Closed Findings",findings["closed"])


        st.divider()

        st.subheader("My Tasks")

        tasks = dashboard["tasks"]

        task_col1, task_col2, task_col3 = st.columns(3)

        with task_col1:
            st.metric("Total Tasks", tasks["total"])

        with task_col2:
            st.metric("Open Tasks", tasks["open"])
        with task_col3:
            st.metric("Closed Tasks", tasks["closed"])

        st.divider()

        st.subheader("Questionnaires")

        questionnaires = dashboard["questionnaires"]

        qnr_col1, qnr_col2, qnr_col3 = st.columns(3)

        with qnr_col1:
            st.metric("Total Questionnaires", questionnaires["total"])

        with qnr_col2:
            st.metric("Open Questionnaires", questionnaires["open"])

        with qnr_col3:
            st.metric("Closed Questionnaires", questionnaires["closed"])


        st.divider()

        st.subheader("Top 5 Priority Tasks")


        top_tasks = dashboard["top_tasks"]

        if not top_tasks:
            st.info("No outstanding tasks assigned to you.")
        else:
            st.dataframe(top_tasks, hide_index=True)

    except requests.RequestException:
        st.error(
            "Unable to load dashboard at this time. "
            "Please try again later."
        )