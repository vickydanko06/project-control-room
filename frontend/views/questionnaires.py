"""
Project Control Room - Questionnaire Management

Displays questionnaires with filtering and management capabilities.
"""

from datetime import datetime, time

import streamlit as st
import requests

from frontend.api_client import (
    get_questionnaires,
    create_questionnaire,
    get_questionnaire,
    update_questionnaire,
    update_questionnaire_status,
    assign_questionnaire,
    get_questionnaire_attachments,
    upload_questionnaire_attachment,
    download_questionnaire_attachment,
    delete_questionnaire_attachment
)

from frontend.styles import style_table

def render_create_questionnaire_form() -> None:
    """Allow authorized employees to create questionnaires."""

    token = st.session_state.access_token
    employee = st.session_state.employee

    if employee["role"].lower() not in [
        "analyst", "manager", "admin"
    ]:
        return

    form_version = st.session_state.get("questionnaire_form_version", 0)

    with st.expander("Create Questionnaire"):

        with st.form(
            f"create_questionnaire_form_{form_version}",
            clear_on_submit=False
        ):

            col1, col2 = st.columns(2)

            with col1:
                client = st.text_input(
                    "Client",
                    max_chars=255
                )

                line_of_business = st.text_input(
                    "Line of Business",
                    max_chars=100
                )

                application_in_scope = st.text_input(
                    "Application in Scope",
                    max_chars=255
                )

            with col2:
                deadline = st.date_input(
                    "Deadline",
                    value=datetime.today().date()
                )

                analyst_assigned_id = st.number_input(
                    "Assigned Analyst ID",
                    min_value=1,
                    value=employee["id"],
                    step=1
                )

            questions = st.text_area("Questions")

            submitted = st.form_submit_button(
                "Create Questionnaire",
                type="primary"
            )

        if submitted:

            if not all([
                client.strip(),
                line_of_business.strip(),
                application_in_scope.strip()
            ]):
                st.warning(
                    "Client, Line of Business and "
                    "Application in Scope are required."
                )
                return

            questionnaire_data = {
                "client": client.strip(),
                "line_of_business": line_of_business.strip(),
                "application_in_scope": application_in_scope.strip(),
                "deadline": datetime.combine(
                    deadline,
                    time.min
                ).isoformat(),
                "questions": questions.strip() or None,
                "analyst_assigned_id": int(analyst_assigned_id)
            }

            try:
                questionnaire = create_questionnaire(
                    token,
                    questionnaire_data
                )

                st.session_state.questionnaire_message = (
                    f"Questionnaire #{questionnaire['id']} "
                    "created successfully."
                )

                st.session_state.questionnaire_form_version = form_version + 1

                st.rerun()

            except requests.exceptions.HTTPError as error:
                st.error(
                    f"Unable to create questionnaire: "
                    f"{error.response.status_code}"
                )

            except requests.exceptions.RequestException as error:
                st.error(
                    f"Unable to communicate with the backend: {error}"
                )

def render_questionnaire_attachments(
    questionnaire_id: int
) -> None:
    """Manage questionnaire attachments based on employee permissions."""

    token = st.session_state.access_token
    employee = st.session_state.employee
    role = employee["role"].lower()

    st.divider()
    st.subheader("Questionnaire Attachments")

    # ====== Upload Attachment ======

    if role in ["analyst", "manager", "admin"]:

        with st.expander("Upload Attachment"):

            with st.form(
                f"upload_attachment_{questionnaire_id}",
                clear_on_submit=True
            ):

                uploaded_file = st.file_uploader(
                    "Select Attachment",
                    type=[
                        "pdf", "txt", "doc", "docx",
                        "xls", "xlsx", "ppt", "pptx",
                        "png", "jpg", "jpeg"
                    ]
                )

                submitted = st.form_submit_button(
                    "Upload Attachment",
                    type="primary"
                )

            if submitted:

                if uploaded_file is None:
                    st.warning("Please select a file.")

                elif uploaded_file.size > 25 * 1024 * 1024:
                    st.warning("File size cannot exceed 25 MB.")

                else:
                    try:
                        with st.spinner("Uploading attachment..."):

                            upload_questionnaire_attachment(
                                token,
                                questionnaire_id,
                                uploaded_file.name,
                                uploaded_file.getvalue(),
                                uploaded_file.type
                                or "application/octet-stream"
                            )

                        st.session_state.questionnaire_message = (
                            "Attachment uploaded successfully."
                        )

                        st.rerun()

                    except requests.exceptions.RequestException as error:
                        st.error(f"Unable to upload attachment: {error}")

    # ====== Retrieve Attachments ======

    try:
        attachments = get_questionnaire_attachments(
            token,
            questionnaire_id
        )

    except requests.exceptions.RequestException as error:
        st.error(f"Unable to retrieve attachments: {error}")
        return

    st.caption(f"Total attachments: {len(attachments)}")

    if not attachments:
        st.info("No attachments have been uploaded.")
        return

    st.dataframe(
        attachments,
        hide_index=True,
        column_order=[
            "id",
            "file_name",
            "file_type",
            "uploaded_by_id",
            "uploaded_at"
        ],
        column_config={
            "id": "Attachment ID",
            "file_name": "File Name",
            "file_type": "File Type",
            "uploaded_by_id": "Uploaded By",
            "uploaded_at": "Uploaded At"
        }
    )

    # ====== Select Attachment ======

    attachment_options = {
        attachment["id"]: attachment["file_name"]
        for attachment in attachments
    }

    selected_attachment_id = st.selectbox(
        "Select Attachment",
        options=list(attachment_options.keys()),
        format_func=lambda attachment_id: (
            f"#{attachment_id} - "
            f"{attachment_options[attachment_id]}"
        ),
        index=None,
        key=f"select_attachment_{questionnaire_id}"
    )

    if selected_attachment_id is None:
        return

    # ====== Download Attachment ======

    download_key = (
        f"attachment_download_{questionnaire_id}_"
        f"{selected_attachment_id}"
    )

    if st.button(
        "Prepare Download",
        key=f"prepare_{download_key}"
    ):

        try:
            with st.spinner("Preparing download..."):

                st.session_state[download_key] = (
                    download_questionnaire_attachment(
                        token,
                        questionnaire_id,
                        selected_attachment_id
                    )
                )

        except requests.exceptions.RequestException as error:
            st.session_state.pop(download_key, None)
            st.error(f"Unable to download attachment: {error}")

    if download_key in st.session_state:

        st.download_button(
            "Download Attachment",
            data=st.session_state[download_key],
            file_name=attachment_options[selected_attachment_id],
            mime="application/octet-stream",
            key=f"download_{download_key}"
        )

    # ====== Delete Attachment ======

    if role in ["manager", "admin"]:

        with st.expander("Delete Attachment"):

            st.warning(
                "Deleting an attachment is permanent."
            )

            confirmed = st.checkbox(
                "I confirm that I want to delete this attachment.",
                key=f"confirm_delete_{download_key}"
            )

            if st.button(
                "Delete Attachment",
                disabled=not confirmed,
                key=f"delete_{download_key}"
            ):

                try:
                    delete_questionnaire_attachment(
                        token,
                        questionnaire_id,
                        selected_attachment_id
                    )

                    st.session_state.pop(download_key, None)

                    st.session_state.questionnaire_message = (
                        "Attachment deleted successfully."
                    )

                    st.rerun()

                except requests.exceptions.RequestException as error:
                    st.error(f"Unable to delete attachment: {error}")

def render_questionnaire_management(
    questionnaires: list[dict]
) -> None:
    """Display and manage an individual questionnaire."""

    if not questionnaires:
        return

    token = st.session_state.access_token
    employee = st.session_state.employee
    role = employee["role"].lower()

    st.divider()
    st.subheader("Questionnaire Details")

    questionnaire_options = {
        q["id"]: f"#{q['id']} - {q['client']} - {q['application_in_scope']}"
        for q in questionnaires
    }

    selected_id = st.selectbox(
        "Select Questionnaire",
        options=list(questionnaire_options.keys()),
        format_func=lambda q_id: questionnaire_options[q_id],
        index=None
    )

    if selected_id is None:
        return

    try:
        questionnaire = get_questionnaire(
            token,
            selected_id
        )

    except requests.exceptions.RequestException as error:
        st.error(f"Unable to retrieve questionnaire: {error}")
        return

    # ====== Questionnaire Details ======

    col1, col2, col3 = st.columns(3)

    col1.metric("Questionnaire ID", questionnaire["id"])
    col2.metric("Status", questionnaire["status"])
    col3.metric(
        "Assigned Analyst",
        questionnaire["analyst_assigned_id"]
    )

    st.write("**Client:**", questionnaire["client"])
    st.write("**Line of Business:**", questionnaire["line_of_business"])
    st.write("**Application in Scope:**", questionnaire["application_in_scope"])
    st.write("**Deadline:**", questionnaire["deadline"])
    st.write("**Date Entered:**", questionnaire["date_entered"])
    st.write(
        "**Date Completed:**",
        questionnaire["date_completed"] or "Not completed"
    )
    st.write(
        "**Questions:**",
        questionnaire["questions"] or "No questions entered."
    )

    if role not in ["analyst", "manager", "admin"]:
        render_questionnaire_attachments(selected_id)
        return

    render_questionnaire_attachments(selected_id)
    # ====== Edit Questionnaire ======

    with st.expander("Edit Questionnaire"):

        with st.form(f"edit_questionnaire_{selected_id}"):

            client = st.text_input(
                "Client",
                value=questionnaire["client"],
                max_chars=255
            )

            line_of_business = st.text_input(
                "Line of Business",
                value=questionnaire["line_of_business"],
                max_chars=100
            )

            application_in_scope = st.text_input(
                "Application in Scope",
                value=questionnaire["application_in_scope"],
                max_chars=255
            )

            original_deadline = datetime.fromisoformat(
                questionnaire["deadline"]
            )

            deadline = st.date_input(
                "Deadline",
                value=original_deadline.date()
            )

            questions = st.text_area(
                "Questions",
                value=questionnaire["questions"] or ""
            )

            submitted = st.form_submit_button(
                "Save Changes",
                type="primary"
            )

        if submitted:

            if not all([
                client.strip(),
                line_of_business.strip(),
                application_in_scope.strip()
            ]):
                st.warning(
                    "Client, Line of Business and "
                    "Application in Scope are required."
                )

            else:
                update_data = {
                    "client": client.strip(),
                    "line_of_business": line_of_business.strip(),
                    "application_in_scope": application_in_scope.strip(),
                    "deadline": datetime.combine(
                        deadline,
                        original_deadline.timetz()
                    ).isoformat(),
                    "questions": questions.strip() or None
                }

                try:
                    update_questionnaire(
                        token,
                        selected_id,
                        update_data
                    )

                    st.session_state.questionnaire_message = (
                        "Questionnaire updated successfully."
                    )

                    st.rerun()

                except requests.exceptions.RequestException as error:
                    st.error(f"Unable to update questionnaire: {error}")

    # ====== Update Status ======

    with st.expander("Update Status"):

        with st.form(f"questionnaire_status_{selected_id}"):

            status_options = [
                "Not Started",
                "In Progress",
                "In Review",
                "Completed"
            ]

            selected_status = st.selectbox(
                "Status",
                status_options,
                index=status_options.index(
                    questionnaire["status"]
                )
            )

            submitted = st.form_submit_button(
                "Update Status"
            )

        if submitted:

            try:
                update_questionnaire_status(
                    token,
                    selected_id,
                    {"status": selected_status}
                )

                st.session_state.questionnaire_message = (
                    "Questionnaire status updated successfully."
                )

                st.rerun()

            except requests.exceptions.RequestException as error:
                st.error(f"Unable to update status: {error}")

    # ====== Assignment Management ======

    if role in ["manager", "admin"]:

        with st.expander("Manage Assignment"):

            with st.form(f"questionnaire_assignment_{selected_id}"):

                analyst_assigned_id = st.number_input(
                    "Assigned Analyst ID",
                    min_value=1,
                    value=questionnaire["analyst_assigned_id"],
                    step=1
                )

                submitted = st.form_submit_button(
                    "Update Assignment"
                )

            if submitted:

                try:
                    assign_questionnaire(
                        token,
                        selected_id,
                        {
                            "analyst_assigned_id": int(
                                analyst_assigned_id
                            )
                        }
                    )

                    st.session_state.questionnaire_message = (
                        "Questionnaire assignment updated successfully."
                    )

                    st.rerun()

                except requests.exceptions.RequestException as error:
                    st.error(f"Unable to update assignment: {error}")

def render_questionnaires() -> None:
    """Render the questionnaire management page."""

    st.subheader("Questionnaires")

    message = st.session_state.pop(
        "questionnaire_message",
        None
    )

    if message:
        st.success(message)

    token = st.session_state.access_token
    employee = st.session_state.employee

    render_create_questionnaire_form()

    # ====== Filters ======

    status_options = [
        "All",
        "Not Started",
        "In Progress",
        "In Review",
        "Completed"
    ]

    col1, col2 = st.columns(2)

    with col1:
        selected_status = st.selectbox(
            "Status",
            status_options
        )

        client = st.text_input("Client")

    with col2:
        selected_assignment = st.selectbox(
            "Assignment",
            ["All Questionnaires", "Assigned to Me"]
        )

        line_of_business = st.text_input("Line of Business")

    questionnaire_status = (
        None if selected_status == "All"
        else selected_status
    )

    analyst_assigned_id = (
        employee["id"]
        if selected_assignment == "Assigned to Me"
        else None
    )

    # ====== Retrieve Questionnaires ======

    try:
        with st.spinner("Loading questionnaires..."):
            questionnaires = get_questionnaires(
                token,
                questionnaire_status=questionnaire_status,
                analyst_assigned_id=analyst_assigned_id,
                client=client.strip() or None,
                line_of_business=line_of_business.strip() or None
            )

        st.caption(
            f"Matching questionnaires: {len(questionnaires)}"
        )

        if not questionnaires:
            st.info("No questionnaires match the selected filters.")

        else:
            st.dataframe(
                style_table(questionnaires),
                hide_index=True,
                column_order=[
                    "id",
                    "client",
                    "line_of_business",
                    "application_in_scope",
                    "status",
                    "deadline",
                    "analyst_assigned_id",
                    "date_entered",
                    "date_completed"
                ],
                column_config={
                    "id": "Questionnaire ID",
                    "client": "Client",
                    "line_of_business": "Line of Business",
                    "application_in_scope": "Application in Scope",
                    "status": "Status",
                    "deadline": "Deadline",
                    "analyst_assigned_id": "Assigned Analyst",
                    "date_entered": "Date Entered",
                    "date_completed": "Date Completed"
                }
            )
        render_questionnaire_management(questionnaires)

    except requests.exceptions.RequestException as error:
        st.error(f"Unable to retrieve questionnaires: {error}")