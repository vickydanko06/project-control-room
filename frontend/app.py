
"""
Project Control Room - Streamlit Application

Provides the main application interface, employee authentication,
sidebar navigation, system health monitoring, and page routing.
"""

import streamlit as st

from frontend.api_client import check_backend_health
from frontend.auth import (
    initialize_session_state,
    render_login_form,
    logout_employee,
    validate_employee_session,
)
from frontend.views.dashboard import render_dashboard
from frontend.views.findings import render_findings
from frontend.views.tasks import render_tasks
from frontend.views.questionnaires import render_questionnaires
from frontend.views.documents import render_documents
from frontend.views.ai_chat import render_ai_chat


# --- Application Configuration ---

st.set_page_config(
    page_title="Project Control Room",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


# --- Employee Session Management ---

initialize_session_state()
validate_employee_session()


# --- Sidebar Controls ---

with st.sidebar:
    st.title("🛡️ Control Room")
    st.caption("Audit & Compliance Platform")

    st.divider()

    if st.session_state.authenticated:
        employee = st.session_state.employee

        # Display employee information
        st.write(f"{employee['first_name']} {employee['last_name']}")
        st.caption(employee["role"].title())

        # Navigation options
        navigation_options = [
            "Dashboard",
            "Findings",
            "My Tasks",
            "Questionnaires",
            "Document Repository",
            "AI Assistant",
        ]

        navigation_icons = {
            "Dashboard": "📊",
            "Findings": "📋",
            "My Tasks": "✅",
            "Questionnaires": "📝",
            "Document Repository": "📁",
            "AI Assistant": "🤖",
        }

        selected_page = st.radio(
            "Go to",
            navigation_options,
            format_func=lambda page: f"{navigation_icons[page]}  {page}",
            label_visibility="collapsed",
        )

        # Employee logout
        if st.button("Logout", width="stretch"):
            logout_employee()


    st.divider()

    # Backend system health
    st.caption("System Status")

    if check_backend_health():
        st.success("Backend Connected")
    else:
        st.error("Backend Unavailable")


# --- Main Content ---

st.title("Project Control Room")
st.caption("Audit & Compliance Management Platform")

if not st.session_state.authenticated:
    render_login_form()

else:
    st.caption(
        f"Welcome, {st.session_state.employee['first_name']}!"
    )

    # Authenticated page routing
    if selected_page == "Dashboard":
        render_dashboard()

    elif selected_page == "Findings":
        render_findings()

    elif selected_page == "My Tasks":
        render_tasks()

    elif selected_page == "Questionnaires":
        render_questionnaires()

    elif selected_page == "Document Repository":
        render_documents()

    elif selected_page == "AI Assistant":
        render_ai_chat()
