"""Employee task management interface for Project Control Room."""

from datetime import datetime, time

import streamlit as st
import requests

from frontend.api_client import (
    get_my_tasks,
    get_task,
    create_task,
    update_task,
    update_task_priority,
    update_task_status,
    delete_task
)

from frontend.styles import style_table


def render_create_task_form() -> None:
    """Display the form for creating an employee task."""

    token = st.session_state.access_token
    employee = st.session_state.employee

    if employee["role"] not in ["analyst", "manager", "admin"]:
        return

    form_version = st.session_state.get("task_form_version", 0)

    with st.expander("Create Task"):
        with st.form(
            f"create_task_form_{form_version}",
            clear_on_submit=False
        ):

            title = st.text_input("Task Title *", max_chars=255)
            description = st.text_area("Description")

            col1, col2 = st.columns(2)

            with col1:
                priority = st.selectbox(
                    "Priority *",
                    options=[
                        "Critical",
                        "High",
                        "Medium",
                        "Low",
                        "Very Low"
                    ],
                    index=None,
                    placeholder="Select priority"
                )

                finding_id = st.number_input(
                    "Related Finding ID",
                    min_value=0,
                    value=0,
                    step=1
                )

            with col2:
                due_date = st.date_input("Due Date *")

                questionnaire_id = st.number_input(
                    "Related Questionnaire ID",
                    min_value=0,
                    value=0,
                    step=1
                )

            st.caption(
                "Tasks are assigned to you automatically. "
                "Use 0 when no related record is required."
            )

            submitted = st.form_submit_button(
                "Create Task",
                type="primary"
            )

            if submitted:

                if not title.strip() or not priority:
                    st.warning("Please complete all required fields.")
                    return

                task_data = {
                    "title": title.strip(),
                    "description": description.strip() or None,
                    "priority": priority,
                    "due_date": datetime.combine(
                        due_date,
                        time.min
                    ).isoformat(),
                    "finding_id": finding_id or None,
                    "questionnaire_id": questionnaire_id or None
                }

                try:
                    with st.spinner("Creating task..."):
                        created_task = create_task(token, task_data)

                    st.session_state.task_message = (
                        f"Task #{created_task['id']} "
                        "created successfully!"
                    )

                    st.session_state.task_form_version = form_version + 1

                    st.rerun()

                except requests.HTTPError as exc:
                    st.error(
                        f"Unable to create task "
                        f"({exc.response.status_code})."
                    )

                except requests.RequestException:
                    st.error(
                        "Unable to communicate with the backend."
                    )

def render_task_management(tasks: list[dict]) -> None:
    """Display task details and management controls."""

    if not tasks:
        return

    token = st.session_state.access_token
    employee = st.session_state.employee

    st.divider()
    st.subheader("Task Details")

    task_options = {
        task["id"]: f"#{task['id']} - {task['title']}"
        for task in tasks
    }

    selected_id = st.selectbox(
        "Select Task",
        options=list(task_options.keys()),
        format_func=lambda task_id: task_options[task_id],
        index=None,
        placeholder="Select a task to manage"
    )

    if selected_id is None:
        return

    try:
        task = get_task(token, selected_id)

        col1, col2, col3 = st.columns(3)

        col1.metric("Task ID", task["id"])
        col2.metric("Priority", task["priority"])
        col3.metric("Status", task["status"])

        st.write("**Title:**", task["title"])
        st.write("**Description:**", task["description"] or "None")
        st.write("**Due Date:**", task["due_date"])
        st.write("**Date Created:**", task["created_at"])
        st.write("**Assigned To:**", task["assigned_to_id"])
        st.write("**Related Finding:**", task["finding_id"] or "None")
        st.write(
            "**Related Questionnaire:**",
            task["questionnaire_id"] or "None"
        )

        if employee["role"] not in ["analyst", "manager", "admin"]:
            return

        # Edit task details
        with st.expander("Edit Task"):

            with st.form(f"edit_task_{selected_id}"):

                title = st.text_input(
                    "Task Title *",
                    value=task["title"],
                    max_chars=255
                )

                description = st.text_area(
                    "Description",
                    value=task["description"] or ""
                )

                original_due_date = datetime.fromisoformat(
                    task["due_date"]
                )

                due_date = st.date_input(
                    "Due Date",
                    value=original_due_date.date()
                )

                finding_id = st.number_input(
                    "Related Finding ID",
                    min_value=0,
                    value=task["finding_id"] or 0,
                    step=1
                )

                questionnaire_id = st.number_input(
                    "Related Questionnaire ID",
                    min_value=0,
                    value=task["questionnaire_id"] or 0,
                    step=1
                )

                st.caption("Use 0 when no related record is required.")

                if st.form_submit_button("Save Changes"):

                    if not title.strip():
                        st.warning("Task title is required.")
                    else:
                        update_data = {
                            "title": title.strip(),
                            "description": description.strip() or None,
                            "due_date": datetime.combine(
                                due_date,
                                original_due_date.timetz()
                            ).isoformat(),
                            "finding_id": finding_id or None,
                            "questionnaire_id": questionnaire_id or None
                        }

                        update_task(
                            token,
                            selected_id,
                            update_data
                        )

                        st.session_state.task_message = (
                            "Task updated successfully."
                        )

                        st.rerun()

        # Update priority
        with st.expander("Update Priority"):

            with st.form(f"task_priority_{selected_id}"):

                priorities = [
                    "Critical", "High", "Medium",
                    "Low", "Very Low"
                ]

                priority = st.selectbox(
                    "Priority",
                    options=priorities,
                    index=priorities.index(task["priority"])
                )

                if st.form_submit_button("Update Priority"):

                    update_task_priority(
                        token,
                        selected_id,
                        {"priority": priority}
                    )

                    st.session_state.task_message = (
                        "Task priority updated successfully."
                    )

                    st.rerun()

        # Update status
        with st.expander("Update Status"):

            with st.form(f"task_status_{selected_id}"):

                statuses = [
                    "Open", "In Progress", "Closed"
                ]

                status = st.selectbox(
                    "Status",
                    options=statuses,
                    index=statuses.index(task["status"])
                )

                if st.form_submit_button("Update Status"):

                    update_task_status(
                        token,
                        selected_id,
                        {"status": status}
                    )

                    st.session_state.task_message = (
                        "Task status updated successfully."
                    )

                    st.rerun()

        # Permanently delete task
        with st.expander("Delete Task"):

            st.warning(
                "Deleting this task is permanent "
                "and cannot be undone."
            )

            confirmed = st.checkbox(
                "I confirm that I want to delete this task.",
                key=f"confirm_delete_task_{selected_id}"
            )

            if st.button(
                "Delete Task",
                key=f"delete_task_{selected_id}",
                disabled=not confirmed
            ):

                delete_task(token, selected_id)

                st.session_state.task_message = (
                    "Task deleted successfully."
                )

                st.rerun()

    except requests.HTTPError as exc:
        st.error(
            f"Unable to complete task operation "
            f"({exc.response.status_code})."
        )

    except requests.RequestException:
        st.error("Unable to communicate with the backend.")

def render_tasks() -> None:
    """Display tasks belonging to the authenticated employee."""

    st.subheader("My Tasks")

    message = st.session_state.pop("task_message", None)

    if message:
        st.success(message)

    render_create_task_form()

    st.divider()

    token = st.session_state.access_token

    status_options = [
        "All", "Open", "In Progress", "Closed"
    ]

    priority_options = [
        "All", "Critical", "High", "Medium", "Low", "Very Low"
    ]

    # Task filters
    col1, col2 = st.columns(2)

    with col1:
        selected_status = st.selectbox(
            "Status",
            options=status_options
        )

    with col2:
        selected_priority = st.selectbox(
            "Priority",
            options=priority_options
        )

    # Prepare API filter parameters
    if selected_status == "All":
        task_status = None
    else:
        task_status = selected_status

    if selected_priority == "All":
        priority = None
    else:
        priority = selected_priority

    # Retrieve and display employee tasks
    try:
        with st.spinner("Loading tasks..."):
            tasks = get_my_tasks(
                token,
                task_status=task_status,
                priority=priority
            )

        st.caption(f"Matching tasks: {len(tasks)}")

        if not tasks:
            st.info("No tasks match the selected filters.")
        else:
            st.dataframe(
                style_table(tasks),
                hide_index=True,
                column_order=[
                    "id",
                    "title",
                    "priority",
                    "status",
                    "due_date",
                    "finding_id",
                    "questionnaire_id",
                    "created_at"
                ],
                column_config={
                    "id": "Task ID",
                    "title": "Title",
                    "priority": "Priority",
                    "status": "Status",
                    "due_date": "Due Date",
                    "finding_id": "Related Finding",
                    "questionnaire_id": "Related Questionnaire",
                    "created_at": "Date Created"
                }
            )
        render_task_management(tasks)
    except requests.RequestException:
        st.error(
            "Tasks are currently unavailable. "
            "Please try again later."
        )