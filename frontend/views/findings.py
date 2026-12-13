"""Findings management interface for Project Control Room."""

from datetime import datetime, time

import streamlit as st
import requests

from frontend.api_client import (
    get_findings,
    get_finding,
    create_finding,
    update_finding,
    assign_finding,
    update_finding_status,
    archive_finding
)

from frontend.styles import style_table


def render_create_finding_form() -> None:
    """Display the form for creating an audit finding."""

    token = st.session_state.access_token
    employee = st.session_state.employee

    # Restrict creation to authorized employees
    if employee["role"] not in ["analyst", "manager", "admin"]:
        return

    form_version = st.session_state.get("finding_form_version", 0)

    with st.expander("Create Finding"):
        with st.form(
            f"create_finding_form_{form_version}",
            clear_on_submit=False
        ):

            col1, col2 = st.columns(2)

            with col1:
                client = st.text_input("Client", max_chars=255)

                topic = st.text_input("Topic *", max_chars=255)

                remediation_deadline = st.date_input(
                    "Remediation Deadline *"
                )

                risk_level = st.selectbox(
                    "Risk Level *",
                    options=["Critical", "High", "Medium", "Low"],
                    index=None,
                    placeholder="Select risk level"
                )

                group = st.text_input("Group", max_chars=100)

            with col2:
                business_unit = st.text_input(
                    "Business Unit",
                    max_chars=100
                )

                pm_assigned_id = st.number_input(
                    "PM Assigned (Employee ID)",
                    min_value=0,
                    value=0,
                    step=1
                )

                assigned_to_id = st.number_input(
                    "Assigned To (Employee ID)",
                    min_value=0,
                    value=0,
                    step=1
                )

                response_by_id = st.number_input(
                    "Response By (Employee ID) *",
                    min_value=1,
                    value=employee["id"],
                    step=1
                )

            details = st.text_area("Finding Details")

            st.caption(
                "* Required fields. Use 0 for optional "
                "employee assignments that are not yet assigned."
            )

            submitted = st.form_submit_button(
                "Create Finding",
                type="primary"
            )

            if submitted:

                if not topic.strip() or not risk_level:
                    st.warning("Please complete all required fields.")
                    return

                finding_data = {
                    "client": client.strip() or None,
                    "topic": topic.strip(),
                    "remediation_deadline": datetime.combine(
                        remediation_deadline,
                        time.min
                    ).isoformat(),
                    "risk_level": risk_level,
                    "pm_assigned_id": pm_assigned_id or None,
                    "assigned_to_id": assigned_to_id or None,
                    "response_by_id": response_by_id,
                    "group": group.strip() or None,
                    "business_unit": business_unit.strip() or None,
                    "details": details.strip() or None
                }

                try:
                    with st.spinner("Creating finding..."):
                        created_finding = create_finding(
                            token,
                            finding_data
                        )

                    st.session_state.finding_message = (
                        f"Finding #{created_finding['id']} "
                        "created successfully!"
                    )

                    st.session_state.finding_form_version = form_version + 1

                    st.rerun()

                except requests.HTTPError as exc:
                    st.error(
                        f"Unable to create finding: "
                        f"{exc.response.status_code}"
                    )

                except requests.RequestException:
                    st.error(
                        "Unable to communicate with the backend. "
                        "Please try again later."
                    )
def render_finding_management(findings: list[dict]) -> None:
    """Display finding details and authorized management actions."""

    if not findings:
        return

    token = st.session_state.access_token
    role = st.session_state.employee["role"]

    st.divider()
    st.subheader("Finding Details")

    finding_options = {
        item["id"]: f"#{item['id']} - {item['topic']}"
        for item in findings
    }

    selected_id = st.selectbox(
        "Select a finding",
        options=list(finding_options.keys()),
        format_func=lambda item: finding_options[item],
        index=None,
        placeholder="Select a finding to view"
    )

    if selected_id is None:
        return

    try:
        finding = get_finding(token, selected_id)

        col1, col2, col3 = st.columns(3)

        col1.metric("Finding ID", finding["id"])
        col2.metric("Risk Level", finding["risk_level"])
        col3.metric("Status", finding["status"])

        st.write("**Topic:**", finding["topic"])
        st.write("**Client:**", finding["client"] or "Not specified")
        st.write("**Group:**", finding["group"] or "Not specified")
        st.write(
            "**Business Unit:**",
            finding["business_unit"] or "Not specified"
        )
        st.write("**Date Entered:**", finding["date_entered"])
        st.write(
            "**Remediation Deadline:**",
            finding["remediation_deadline"]
        )
        st.write(
            "**PM Assigned:**",
            finding["pm_assigned_id"] or "Unassigned"
        )
        st.write(
            "**Assigned To:**",
            finding["assigned_to_id"] or "Unassigned"
        )
        st.write("**Response By:**", finding["response_by_id"])
        st.write(
            "**Date Closed:**",
            finding["date_closed"] or "Not closed"
        )
        st.write(
            "**Details:**",
            finding["details"] or "No details provided."
        )

        if finding["is_archived"]:
            st.info("This finding has been archived.")
            return

        # Readers can view findings but cannot modify them.
        if role not in ["analyst", "manager", "admin"]:
            return

        # Edit finding information
        with st.expander("Edit Finding"):
            with st.form(f"edit_finding_{selected_id}"):

                client = st.text_input(
                    "Client",
                    value=finding["client"] or "",
                    max_chars=255
                )

                topic = st.text_input(
                    "Topic",
                    value=finding["topic"],
                    max_chars=255
                )

                original_deadline = datetime.fromisoformat(
                    finding["remediation_deadline"]
                )

                deadline = st.date_input(
                    "Remediation Deadline",
                    value=original_deadline.date()
                )

                risks = ["Critical", "High", "Medium", "Low"]

                risk = st.selectbox(
                    "Risk Level",
                    options=risks,
                    index=risks.index(finding["risk_level"])
                )

                group = st.text_input(
                    "Group",
                    value=finding["group"] or "",
                    max_chars=100
                )

                business_unit = st.text_input(
                    "Business Unit",
                    value=finding["business_unit"] or "",
                    max_chars=100
                )

                details = st.text_area(
                    "Details",
                    value=finding["details"] or ""
                )

                if st.form_submit_button("Save Changes"):

                    if not topic.strip():
                        st.warning("Topic is required.")
                    else:
                        update_data = {
                            "client": client.strip() or None,
                            "topic": topic.strip(),
                            "remediation_deadline": datetime.combine(
                                deadline,
                                original_deadline.timetz()
                            ).isoformat(),
                            "risk_level": risk,
                            "group": group.strip() or None,
                            "business_unit": business_unit.strip() or None,
                            "details": details.strip() or None
                        }

                        update_finding(
                            token,
                            selected_id,
                            update_data
                        )

                        st.session_state.finding_message = (
                            "Finding updated successfully."
                        )
                        st.rerun()

        # Update employee assignments
        with st.expander("Manage Assignments"):
            with st.form(f"assign_finding_{selected_id}"):

                pm_id = st.number_input(
                    "PM Assigned (Employee ID)",
                    min_value=0,
                    value=finding["pm_assigned_id"] or 0,
                    step=1
                )

                assigned_id = st.number_input(
                    "Assigned To (Employee ID)",
                    min_value=0,
                    value=finding["assigned_to_id"] or 0,
                    step=1
                )

                response_id = st.number_input(
                    "Response By (Employee ID)",
                    min_value=1,
                    value=finding["response_by_id"],
                    step=1
                )

                st.caption("Use 0 for optional unassigned employees.")

                if st.form_submit_button("Save Assignments"):

                    assignment_data = {
                        "pm_assigned_id": pm_id or None,
                        "assigned_to_id": assigned_id or None,
                        "response_by_id": response_id
                    }

                    assign_finding(
                        token,
                        selected_id,
                        assignment_data
                    )

                    st.session_state.finding_message = (
                        "Finding assignments updated successfully."
                    )
                    st.rerun()

        # Update finding status
        with st.expander("Update Status"):
            with st.form(f"status_finding_{selected_id}"):

                statuses = [
                    "Open",
                    "In Progress",
                    "Pending Review",
                    "Closed"
                ]

                new_status = st.selectbox(
                    "Finding Status",
                    options=statuses,
                    index=statuses.index(finding["status"])
                )

                if st.form_submit_button("Save Status"):

                    update_finding_status(
                        token,
                        selected_id,
                        {"status": new_status}
                    )

                    st.session_state.finding_message = (
                        "Finding status updated successfully."
                    )
                    st.rerun()

        # Only managers and admins can archive findings.
        if role in ["manager", "admin"]:

            with st.expander("Archive Finding"):

                st.warning(
                    "Archiving removes this finding from "
                    "active findings without permanently deleting it."
                )

                confirmed = st.checkbox(
                    "I confirm that I want to archive this finding.",
                    key=f"confirm_archive_{selected_id}"
                )

                if st.button(
                    "Archive Finding",
                    key=f"archive_{selected_id}",
                    disabled=not confirmed
                ):

                    archive_finding(token, selected_id)

                    st.session_state.finding_message = (
                        "Finding archived successfully."
                    )
                    st.rerun()

    except requests.HTTPError as exc:
        st.error(
            f"Unable to complete finding operation "
            f"({exc.response.status_code})."
        )

    except requests.RequestException:
        st.error(
            "Unable to communicate with the backend. "
            "Please try again later."
        )

def render_findings() -> None:
    """Display the audit findings management page."""

    st.subheader("Findings")
    message = st.session_state.pop("finding_message", None)

    if message:
        st.success(message)

    # Display finding creation form
    render_create_finding_form()

    st.divider()

    token = st.session_state.access_token

    status_options = [
        "All", "Open", "In Progress", "Pending Review", "Closed"
    ]

    risk_options = [
        "All", "Critical", "High", "Medium", "Low"
    ]

    assignment_options = [
        "All Findings", "Assigned to Me"
    ]

    # Findings filter controls
    col1, col2, col3 = st.columns(3)

    with col1:
        selected_status = st.selectbox(
            "Status",
            options=status_options
        )

    with col2:
        selected_risk = st.selectbox(
            "Risk Level",
            options=risk_options
        )

    with col3:
        selected_assignment = st.selectbox(
            "Assignment",
            options=assignment_options
        )

    include_archived = st.checkbox(
        "Include archived findings",
        value=False
    )

    # Prepare API filter parameters
    if selected_status == "All":
        finding_status = None
    else:
        finding_status = selected_status

    if selected_risk == "All":
        risk_level = None
    else:
        risk_level = selected_risk

    me = st.session_state.employee["id"]

    if selected_assignment == "Assigned to Me":
        assigned_to_id = me
    else:
        assigned_to_id = None

    # Retrieve and display findings
    try:
        with st.spinner("Loading findings..."):
            finding = get_findings(
                token,
                finding_status=finding_status,
                risk_level=risk_level,
                assigned_to_id=assigned_to_id,
                include_archived=include_archived
            )

        st.caption(f"Matching findings: {len(finding)}")

        if not finding:
            st.info("No findings match the selected filters.")
        else:
            st.dataframe(
                style_table(finding),
                hide_index=True,
                column_order=[
                    "id",
                    "client",
                    "topic",
                    "risk_level",
                    "status",
                    "remediation_deadline",
                    "assigned_to_id",
                    "is_archived"
                ],
                column_config={
                    "id": "Finding ID",
                    "client": "Client",
                    "topic": "Topic",
                    "risk_level": "Risk Level",
                    "status": "Status",
                    "remediation_deadline": "Remediation Deadline",
                    "assigned_to_id": "Assigned To",
                    "is_archived": "Archived"
                }
            )
        render_finding_management(finding)
    except requests.RequestException:
        st.error(
            "Findings are currently unavailable. "
            "Please try again later."
        )