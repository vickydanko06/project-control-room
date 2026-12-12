"""
Project Control Room - Frontend Authentication

Manages employee authentication and session state.
"""

import streamlit as st
import requests

from frontend.api_client import(
    login_employee,
    get_employee_profile
)


def initialize_session_state() -> None:
    """Initialize employee authentication session variables."""

    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if "access_token" not in st.session_state:
        st.session_state.access_token = None

    if "employee" not in st.session_state:
        st.session_state.employee = None


def render_login_form() -> None:
    """Display the employee login form."""

    st.subheader("Employee Login")

    auth_message = st.session_state.pop("auth_message", None)

    if auth_message:
        st.warning(auth_message)

    with st.form("login_form", clear_on_submit=True):
        email = st.text_input("Email address")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login")

    if submitted:
        if not email.strip() or not password:
            st.warning("Please enter your email and password.")
            return

        try:
            token = login_employee(email.strip(), password)
            employee = get_employee_profile(token)

            st.session_state.access_token = token
            st.session_state.employee=employee
            st.session_state.authenticated = True
            st.rerun()

        except requests.HTTPError as exc:
            if exc.response.status_code == 401:
                st.error("Invalid email or password.")
            elif exc.response.status_code == 403:
                st.error("Account is inactive or access is denied.")
            else:
                st.error("Unable to complete login.")

        except requests.RequestException:
            st.error("Unable to communicate with the backend.")

def logout_employee() -> None:
    """Clear employee authentication and session information."""

    # Preserve authentication notification
    auth_message = st.session_state.get("auth_message")

    # Clear all session data
    st.session_state.clear()

    # Reset authentication state
    st.session_state.authenticated = False
    st.session_state.access_token = None
    st.session_state.employee = None

    # Restore authentication notification
    if auth_message:
        st.session_state.auth_message = auth_message

    st.rerun()

def validate_employee_session() -> None:
    """Validate the authenticated employee's current session."""

    if not st.session_state.authenticated:
        return

    try:
        token = st.session_state.access_token
        employee = get_employee_profile(token)

        st.session_state.employee = employee

    except requests.HTTPError as exc:
        if exc.response.status_code in (401, 403):
            st.session_state.auth_message = (
                "Your session has expired or access has been revoked. "
                "Please log in again."
            )
            logout_employee()

        else:
            st.warning("Unable to validate employee session.")
            st.stop()

    except requests.RequestException:
        st.warning("Unable to communicate with the backend.")
        st.stop()