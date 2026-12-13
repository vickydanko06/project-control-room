"""
Project Control Room - Document Repository View

Displays repository documents, filtering options,
and document management functionality.
"""
from datetime import datetime, time

import streamlit as st
import requests

from frontend.api_client import (
    get_documents,
    get_document,
    upload_document,
    download_document,
    update_document_metadata,
    replace_document,
    archive_document,
    delete_document
)

from frontend.styles import style_table

def render_document_upload_form() -> None:
    """Allow authorized employees to upload repository documents."""

    token = st.session_state.access_token
    employee = st.session_state.employee

    if employee["role"] not in ["manager", "admin"]:
        return

    form_version = st.session_state.get("document_form_version", 0)

    with st.expander("Upload Repository Document"):

        with st.form(
            f"upload_document_form_{form_version}",
            clear_on_submit=False
        ):

            title = st.text_input(
                "Document Title",
                max_chars=255
            )

            col1, col2 = st.columns(2)

            with col1:
                version = st.text_input(
                    "Version",
                    max_chars=50
                )

            with col2:
                date_published = st.date_input(
                    "Date Published",
                    value=datetime.today().date()
                )

            uploaded_file = st.file_uploader(
                "Select Document",
                type=[
                    "pdf", "txt", "doc", "docx",
                    "xls", "xlsx", "ppt", "pptx",
                    "png", "jpg", "jpeg"
                ]
            )

            st.caption(
                "PDF, TXT and DOCX documents are supported "
                "for AI indexing. Other accepted file types "
                "can be stored in the repository."
            )

            submitted = st.form_submit_button(
                "Upload Document",
                type="primary"
            )

            if submitted:

                if not title.strip() or not version.strip():
                    st.warning("Document title and version are required.")
                    return

                if uploaded_file is None:
                    st.warning("Please select a document.")
                    return

                if uploaded_file.size == 0:
                    st.warning("The selected document is empty.")
                    return

                if uploaded_file.size > 25 * 1024 * 1024:
                    st.warning("Documents cannot exceed 25 MB.")
                    return

                try:
                    with st.spinner(
                        "Uploading document and processing indexing..."
                    ):
                        document = upload_document(
                            token=token,
                            title=title.strip(),
                            version=version.strip(),
                            date_published=datetime.combine(
                                date_published,
                                time.min
                            ).isoformat(),
                            file_name=uploaded_file.name,
                            file_content=uploaded_file.getvalue(),
                            content_type=(
                                uploaded_file.type
                                or "application/octet-stream"
                            )
                        )

                    st.session_state.document_message = (
                        f"Document uploaded successfully. "
                        f"Document ID: {document['id']}"
                    )

                    st.session_state.document_indexing_message = (
                        document["indexing_status"]
                    )

                    st.session_state.document_form_version = form_version + 1

                    st.rerun()

                except requests.HTTPError as error:
                    st.error(
                        f"Document upload failed "
                        f"(HTTP {error.response.status_code})."
                    )

                except requests.Timeout:
                    st.warning(
                        "The upload request timed out. Check the "
                        "repository before attempting another upload."
                    )

                except requests.RequestException:
                    st.error(
                        "Unable to communicate with the backend."
                    )


def render_document_management(documents: list[dict]) -> None:
    """Display and manage individual repository documents."""

    if not documents:
        return

    token = st.session_state.access_token
    employee = st.session_state.employee
    role = employee["role"]

    st.divider()
    st.subheader("Document Details")

    document_options = {
        document["id"]: (
            f"#{document['id']} - {document['title']}"
        )
        for document in documents
    }

    selected_id = st.selectbox(
        "Select Document",
        options=list(document_options.keys()),
        format_func=lambda document_id: document_options[document_id],
        index=None,
        placeholder="Choose a repository document"
    )

    if selected_id is None:
        return

    try:
        document = get_document(token, selected_id)

    except requests.RequestException:
        st.error("Unable to retrieve document details.")
        return

    col1, col2, col3 = st.columns(3)

    col1.metric("Document ID", document["id"])
    col2.metric("Version", document["version"])
    col3.metric("Indexing Status", document["indexing_status"])

    st.write("**Title:**", document["title"])
    st.write("**File Name:**", document["file_name"])
    st.write("**File Type:**", document["file_type"])
    st.write("**Date Published:**", document["date_published"])
    st.write("**Date Uploaded:**", document["date_uploaded"])
    st.write("**Uploaded By:**", document["uploaded_by_id"])
    st.write("**Archived:**", document["is_archived"])

    # ====== Document Download ======

    with st.expander("Download Document"):

        download_identity = (
            employee["id"],
            selected_id,
            document["version"],
            document["file_name"]
        )

        cached_download = st.session_state.get(
            "repository_download"
        )

        if (
            cached_download
            and cached_download["identity"] != download_identity
        ):
            st.session_state.pop("repository_download", None)

        if st.button(
            "Prepare Download",
            key=f"prepare_document_{selected_id}"
        ):
            try:
                with st.spinner("Preparing document..."):
                    file_content = download_document(
                        token,
                        selected_id
                    )

                st.session_state.repository_download = {
                    "identity": download_identity,
                    "content": file_content
                }

            except requests.RequestException:
                st.error("Unable to download the document.")

        cached_download = st.session_state.get(
            "repository_download"
        )

        if (
            cached_download
            and cached_download["identity"] == download_identity
        ):
            st.download_button(
                "Download File",
                data=cached_download["content"],
                file_name=document["file_name"],
                mime="application/octet-stream",
                key=f"download_document_{selected_id}"
            )

    # ====== Role-Based Management ======

    if role not in ["manager", "admin"]:
        return

    if document["is_archived"]:
        st.info("This document has been archived.")

    else:

        # ====== Edit Metadata ======

        with st.expander("Edit Document Metadata"):

            with st.form(f"edit_document_{selected_id}"):

                title = st.text_input(
                    "Document Title",
                    value=document["title"],
                    max_chars=255
                )

                version = st.text_input(
                    "Version",
                    value=document["version"],
                    max_chars=50
                )

                original_date = datetime.fromisoformat(
                    document["date_published"]
                )

                date_published = st.date_input(
                    "Date Published",
                    value=original_date.date()
                )

                submitted = st.form_submit_button(
                    "Save Metadata"
                )

                if submitted:

                    if not title.strip() or not version.strip():
                        st.warning("Title and version are required.")

                    else:
                        document_data = {
                            "title": title.strip(),
                            "version": version.strip(),
                            "date_published": datetime.combine(
                                date_published,
                                original_date.timetz()
                            ).isoformat()
                        }

                        try:
                            with st.spinner("Updating metadata..."):
                                updated_document = update_document_metadata(
                                    token,
                                    selected_id,
                                    document_data
                                )

                            st.session_state.pop(
                                "repository_download", None
                            )

                            st.session_state.document_message = (
                                "Document metadata updated successfully. "
                                f"Indexing status: "
                                f"{updated_document['indexing_status']}"
                            )

                            st.rerun()

                        except requests.HTTPError as error:
                            st.error(
                                "Metadata update failed "
                                f"(HTTP {error.response.status_code})."
                            )

                        except requests.RequestException:
                            st.error(
                                "Unable to confirm the metadata update. "
                                "Refresh the repository before retrying."
                            )

        # ====== Replace Document ======

        with st.expander("Replace Document File"):

            st.warning(
                "Replacing this document removes the previous "
                "file and updates its AI indexing."
            )

            with st.form(f"replace_document_{selected_id}"):

                replacement_version = st.text_input(
                    "Replacement Version",
                    max_chars=50
                )

                replacement_date = st.date_input(
                    "Replacement Publication Date",
                    value=datetime.today().date()
                )

                replacement_file = st.file_uploader(
                    "Select Replacement File",
                    type=[
                        "pdf", "txt", "doc", "docx",
                        "xls", "xlsx", "ppt", "pptx",
                        "png", "jpg", "jpeg"
                    ]
                )

                submitted = st.form_submit_button(
                    "Replace Document"
                )

                if submitted:

                    if not replacement_version.strip():
                        st.warning("A replacement version is required.")

                    elif replacement_file is None:
                        st.warning("Please select a replacement file.")

                    elif replacement_file.size == 0:
                        st.warning("The replacement file is empty.")

                    elif replacement_file.size > 25 * 1024 * 1024:
                        st.warning("Documents cannot exceed 25 MB.")

                    else:
                        try:
                            with st.spinner(
                                "Replacing document and updating indexing..."
                            ):
                                updated_document = replace_document(
                                    token=token,
                                    document_id=selected_id,
                                    version=replacement_version.strip(),
                                    date_published=datetime.combine(
                                        replacement_date,
                                        time.min
                                    ).isoformat(),
                                    file_name=replacement_file.name,
                                    file_content=replacement_file.getvalue(),
                                    content_type=(
                                        replacement_file.type
                                        or "application/octet-stream"
                                    )
                                )

                            st.session_state.pop(
                                "repository_download", None
                            )

                            st.session_state.document_message = (
                                "Document replaced successfully. "
                                f"Indexing status: "
                                f"{updated_document['indexing_status']}"
                            )

                            st.rerun()

                        except requests.HTTPError as error:
                            st.error(
                                "Document replacement failed "
                                f"(HTTP {error.response.status_code})."
                            )

                        except requests.RequestException:
                            st.error(
                                "Unable to confirm document replacement. "
                                "Refresh the repository before retrying."
                            )

        # ====== Archive Document ======

        with st.expander("Archive Document"):

            st.warning(
                "Archiving preserves the document and its file "
                "but removes it from active AI retrieval."
            )

            confirmed = st.checkbox(
                "Confirm document archive",
                key=f"confirm_archive_document_{selected_id}"
            )

            if st.button(
                "Archive Document",
                disabled=not confirmed,
                key=f"archive_document_{selected_id}"
            ):
                try:
                    archive_document(token, selected_id)

                    st.session_state.pop(
                        "repository_download", None
                    )

                    st.session_state.document_message = (
                        "Document archived successfully."
                    )

                    st.rerun()

                except requests.HTTPError as error:
                    st.error(
                        "Document archive failed "
                        f"(HTTP {error.response.status_code})."
                    )

                except requests.RequestException:
                    st.error("Unable to confirm document archive.")

    # ====== Permanently Delete Document ======

    with st.expander("Delete Document"):

        st.warning(
            "This permanently deletes the document, "
            "its physical file and indexed content. "
            "This action cannot be undone."
        )

        confirmed = st.checkbox(
            "I understand this action is permanent.",
            key=f"confirm_delete_document_{selected_id}"
        )

        if st.button(
            "Permanently Delete Document",
            disabled=not confirmed,
            key=f"delete_document_{selected_id}"
        ):
            try:
                delete_document(token, selected_id)

                st.session_state.pop(
                    "repository_download", None
                )

                st.session_state.document_message = (
                    "Document deleted successfully."
                )

                st.rerun()

            except requests.HTTPError as error:
                st.error(
                    "Document deletion failed "
                    f"(HTTP {error.response.status_code})."
                )

            except requests.RequestException:
                st.error("Unable to confirm document deletion.")


def render_documents() -> None:
    """Render the document repository."""

    st.subheader("Document Repository")

    message = st.session_state.pop("document_message", None)

    if message:
        st.success(message)

    indexing_message = st.session_state.pop(
        "document_indexing_message", None
    )

    if indexing_message == "Indexed":
        st.success(
            "Document is indexed and available "
            "to the AI assistant."
        )

    elif indexing_message == "Unsupported":
        st.info(
            "Document stored successfully. "
            "This file type does not support AI indexing."
        )

    elif indexing_message == "Failed":
        st.warning(
            "Document uploaded, but AI indexing failed."
        )

    elif indexing_message:
        st.info(f"Indexing status: {indexing_message}")

    render_document_upload_form()

    token = st.session_state.access_token

    col1, col2 = st.columns(2)

    with col1:
        selected_file_type = st.selectbox(
            "File Type",
            [
                "All",
                "pdf",
                "txt",
                "docx",
                "doc",
                "xls",
                "xlsx",
                "ppt",
                "pptx",
                "png",
                "jpg"
            ]
        )

    with col2:
        selected_indexing_status = st.selectbox(
            "Indexing Status",
            [
                "All",
                "Pending",
                "Processing",
                "Indexed",
                "Failed",
                "Unsupported",
                "Archived"
            ]
        )

    include_archived = st.checkbox(
        "Include archived documents",
        value=False
    )

    file_type = (
        None if selected_file_type == "All"
        else selected_file_type
    )

    indexing_status = (
        None if selected_indexing_status == "All"
        else selected_indexing_status
    )

    try:
        with st.spinner("Loading repository documents..."):
            documents = get_documents(
                token,
                file_type=file_type,
                indexing_status=indexing_status,
                include_archived=include_archived
            )

        documents = sorted(
            documents,
            key=lambda document: document["title"].casefold()
        )

        st.caption(f"Matching documents: {len(documents)}")

        if not documents:
            st.info("No documents match the selected filters.")

        else:
            st.dataframe(
                style_table(documents),
                hide_index=True,
                column_order=[
                    "id",
                    "title",
                    "file_name",
                    "version",
                    "file_type",
                    "date_published",
                    "date_uploaded",
                    "uploaded_by_id",
                    "indexing_status",
                    "is_archived"
                ],
                column_config={
                    "id": "Document ID",
                    "title": "Document Title",
                    "file_name": "File Name",
                    "version": "Version",
                    "file_type": "File Type",
                    "date_published": "Date Published",
                    "date_uploaded": "Date Uploaded",
                    "uploaded_by_id": "Uploaded By",
                    "indexing_status": "Indexing Status",
                    "is_archived": "Archived"
                }
            )
        render_document_management(documents)

    except requests.RequestException:
        st.error("Unable to retrieve repository documents.")
