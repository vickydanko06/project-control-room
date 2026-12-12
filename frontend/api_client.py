"""
Project Control Room - API Client

Centralized Communication between frontend and backend of Project Control Room
"""

import os
import requests

API_BASE_URL = os.getenv("API_BASE_URL","http://localhost:8001")

def check_backend_health() -> bool:
    """Check whether the backend is reachable."""
    try:
        response=requests.get(API_BASE_URL, timeout=5)
        if response.status_code == 200:
            return True
        else:
            return False
    except requests.RequestException:
        return False

def login_employee(email: str, password: str) -> str:
    """Authenticate an employee and return their JWT access token."""

    # TODO: Send POST request with employee credentials
    response = requests.post(
    f"{API_BASE_URL}/auth/login",
    json={
        "email": email,
        "password": password
    },
    timeout=5
)
    response.raise_for_status()
    data=response.json()

    # TODO: Return the access token from the JSON response
    return data["access_token"]

def get_employee_profile(token: str) -> dict:
    """Retrieve the authenticated employee's profile."""

    response = requests.get(
        f"{API_BASE_URL}/auth/me",
        headers={"Authorization": f"Bearer {token}"},
        timeout=5
    )

    response.raise_for_status()

    # TODO: Return the JSON response
    return response.json()

def get_dashboard(
    token: str,
    findings_period: str = "all",
    questionnaires_period: str = "all"
) -> dict:
    """Retrieve dashboard metrics for the authenticated employee."""

    response = requests.get(
            f"{API_BASE_URL}/dashboard",
            headers={"Authorization": f"Bearer {token}"},
            params={"findings_period":findings_period, "questionnaires_period":questionnaires_period},
            timeout=5,
        )

    response.raise_for_status()

    return response.json()

def get_findings(
    token: str,
    finding_status: str | None = None,
    risk_level: str | None = None,
    assigned_to_id: int | None = None,
    include_archived: bool = False
) -> list[dict]:
    """Retrieve findings with optional filters."""

    params = {
    "finding_status": finding_status,
    "risk_level": risk_level,
    "assigned_to_id": assigned_to_id,
    "include_archived": include_archived
    }
    findings = requests.get(f"{API_BASE_URL}/findings",
                            headers={"Authorization": f"Bearer {token}"},
                            params=params,
                            timeout=5)
    findings.raise_for_status()
    return findings.json()

def get_finding(token: str, finding_id: int) -> dict:
    """Retrieve an individual finding by its ID."""

    finding = requests.get(f"{API_BASE_URL}/findings/{finding_id}",
                           headers={"Authorization": f"Bearer {token}"},
                           timeout=5)

    finding.raise_for_status()
    return finding.json()

def create_finding(token: str, finding_data: dict) -> dict:
    """Create a new audit finding."""

    cfinding = requests.post(f"{API_BASE_URL}/findings",
                            headers={"Authorization": f"Bearer {token}"},
                            json=finding_data,
                            timeout=5)

    cfinding.raise_for_status()
    return cfinding.json()

def update_finding(
    token: str,
    finding_id: int,
    finding_data: dict
) -> dict:
    """Update an existing audit finding."""

    ufinding = requests.patch(f"{API_BASE_URL}/findings/{finding_id}",
                            headers={"Authorization": f"Bearer {token}"},
                            json=finding_data,
                            timeout=5,
                              )
    ufinding.raise_for_status()
    return ufinding.json()

def assign_finding(
    token: str,
    finding_id: int,
    assignment_data: dict
) -> dict:
    """Assign an audit finding to an employee."""
    afinding = requests.patch(f"{API_BASE_URL}/findings/{finding_id}/assign",
                            headers={"Authorization": f"Bearer {token}"},
                            json=assignment_data,
                            timeout=5
                            )
    afinding.raise_for_status()
    return afinding.json()

def update_finding_status(
    token: str,
    finding_id: int,
    status_data: dict
) -> dict:
    """Update the status of an audit finding."""

    update_status = requests.patch(f"{API_BASE_URL}/findings/{finding_id}/status",
                                headers={"Authorization": f"Bearer {token}"},
                                json=status_data,
                                timeout=5
                                )

    update_status.raise_for_status()
    return update_status.json()

def archive_finding(token: str, finding_id: int) -> dict:
    """Archive an existing audit finding."""

    archive = requests.patch(f"{API_BASE_URL}/findings/{finding_id}/archive",
                            headers={"Authorization": f"Bearer {token}"},
                            timeout=5
                            )
    archive.raise_for_status()
    return archive.json()

# ====== Tasks API ======

def get_my_tasks(
    token: str,
    task_status: str | None = None,
    priority: str | None = None
) -> list[dict]:
    """Retrieve tasks belonging to the authenticated employee."""

    params = {
        "task_status": task_status,
        "priority": priority
    }

    response = requests.get(
        f"{API_BASE_URL}/tasks/me",
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def get_task(token: str, task_id: int) -> dict:
    """Retrieve an individual employee task."""

    response = requests.get(
        f"{API_BASE_URL}/tasks/{task_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def create_task(token: str, task_data: dict) -> dict:
    """Create a new task for the authenticated employee."""

    response = requests.post(
        f"{API_BASE_URL}/tasks",
        headers={"Authorization": f"Bearer {token}"},
        json=task_data,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def update_task(
    token: str,
    task_id: int,
    task_data: dict
) -> dict:
    """Update an existing employee task."""

    response = requests.patch(
        f"{API_BASE_URL}/tasks/{task_id}",
        headers={"Authorization": f"Bearer {token}"},
        json=task_data,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def update_task_priority(
    token: str,
    task_id: int,
    priority_data: dict
) -> dict:
    """Update the priority of an employee task."""

    response = requests.patch(
        f"{API_BASE_URL}/tasks/{task_id}/priority",
        headers={"Authorization": f"Bearer {token}"},
        json=priority_data,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def update_task_status(
    token: str,
    task_id: int,
    status_data: dict
) -> dict:
    """Update the status of an employee task."""

    response = requests.patch(
        f"{API_BASE_URL}/tasks/{task_id}/status",
        headers={"Authorization": f"Bearer {token}"},
        json=status_data,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def delete_task(token: str, task_id: int) -> None:
    """Permanently delete an employee task."""

    response = requests.delete(
        f"{API_BASE_URL}/tasks/{task_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=5
    )

    response.raise_for_status()

# ====== Questionnaires API ======

def get_questionnaires(
    token: str,
    questionnaire_status: str | None = None,
    analyst_assigned_id: int | None = None,
    client: str | None = None,
    line_of_business: str | None = None
) -> list[dict]:
    """Retrieve questionnaires with optional filters."""

    params = {
        "questionnaire_status": questionnaire_status,
        "analyst_assigned_id": analyst_assigned_id,
        "client": client,
        "line_of_business": line_of_business
    }

    response = requests.get(
        f"{API_BASE_URL}/questionnaires",
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def get_questionnaire(
    token: str,
    questionnaire_id: int
) -> dict:
    """Retrieve an individual questionnaire."""

    response = requests.get(
        f"{API_BASE_URL}/questionnaires/{questionnaire_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def create_questionnaire(
    token: str,
    questionnaire_data: dict
) -> dict:
    """Create a new questionnaire."""

    response = requests.post(
        f"{API_BASE_URL}/questionnaires",
        headers={"Authorization": f"Bearer {token}"},
        json=questionnaire_data,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def update_questionnaire(
    token: str,
    questionnaire_id: int,
    questionnaire_data: dict
) -> dict:
    """Update questionnaire details."""

    response = requests.patch(
        f"{API_BASE_URL}/questionnaires/{questionnaire_id}",
        headers={"Authorization": f"Bearer {token}"},
        json=questionnaire_data,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def update_questionnaire_status(
    token: str,
    questionnaire_id: int,
    status_data: dict
) -> dict:
    """Update questionnaire status."""

    response = requests.patch(
        f"{API_BASE_URL}/questionnaires/{questionnaire_id}/status",
        headers={"Authorization": f"Bearer {token}"},
        json=status_data,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def assign_questionnaire(
    token: str,
    questionnaire_id: int,
    assignment_data: dict
) -> dict:
    """Reassign a questionnaire."""

    response = requests.patch(
        f"{API_BASE_URL}/questionnaires/{questionnaire_id}/assign",
        headers={"Authorization": f"Bearer {token}"},
        json=assignment_data,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def get_questionnaire_attachments(
    token: str,
    questionnaire_id: int
) -> list[dict]:
    """Retrieve questionnaire attachment metadata."""

    response = requests.get(
        f"{API_BASE_URL}/questionnaires/{questionnaire_id}/attachments",
        headers={"Authorization": f"Bearer {token}"},
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def delete_questionnaire_attachment(
    token: str,
    questionnaire_id: int,
    attachment_id: int
) -> None:
    """Permanently delete a questionnaire attachment."""

    response = requests.delete(
        f"{API_BASE_URL}/questionnaires/{questionnaire_id}/attachments/{attachment_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=5
    )

    response.raise_for_status()

def upload_questionnaire_attachment(
    token: str,
    questionnaire_id: int,
    file_name: str,
    file_content: bytes,
    content_type: str
) -> dict:
    """Upload a file to an existing questionnaire."""

    files = {
        "file": (
            file_name,
            file_content,
            content_type
        )
    }

    response = requests.post(
        f"{API_BASE_URL}/questionnaires/{questionnaire_id}/attachments",
        headers={"Authorization": f"Bearer {token}"},
        files=files,
        timeout=60
    )

    response.raise_for_status()
    return response.json()

def download_questionnaire_attachment(
    token: str,
    questionnaire_id: int,
    attachment_id: int
) -> bytes:
    """Download a questionnaire attachment."""

    download = requests.get(
        f"{API_BASE_URL}/questionnaires/{questionnaire_id}/attachments/{attachment_id}/download",
        headers={"Authorization": f"Bearer {token}"},
        timeout=60
    )

    download.raise_for_status()
    return download.content


# ====== Document Repository API ======

def get_documents(
    token: str,
    file_type: str | None = None,
    indexing_status: str | None = None,
    include_archived: bool = False
) -> list[dict]:
    """Retrieve repository documents with optional filters."""

    params = {
        "file_type": file_type,
        "indexing_status": indexing_status,
        "include_archived": include_archived
    }

    response = requests.get(
        f"{API_BASE_URL}/documents",
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def get_document(
    token: str,
    document_id: int
) -> dict:
    """Retrieve metadata for an individual document."""

    response = requests.get(
        f"{API_BASE_URL}/documents/{document_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=5
    )

    response.raise_for_status()
    return response.json()


def upload_document(
    token: str,
    title: str,
    version: str,
    date_published: str,
    file_name: str,
    file_content: bytes,
    content_type: str
) -> dict:
    """Upload a repository document and its metadata."""

    data = {
        "title": title,
        "version": version,
        "date_published": date_published
    }

    files = {
        "file": (file_name, file_content, content_type)
    }

    response = requests.post(
        f"{API_BASE_URL}/documents",
        headers={"Authorization": f"Bearer {token}"},
        data=data,
        files=files,
        timeout=180
    )

    response.raise_for_status()
    return response.json()


def download_document(
    token: str,
    document_id: int
) -> bytes:
    """Download the physical repository document."""

    response = requests.get(
        f"{API_BASE_URL}/documents/{document_id}/download",
        headers={"Authorization": f"Bearer {token}"},
        timeout=60
    )

    response.raise_for_status()
    return response.content


def update_document_metadata(
    token: str,
    document_id: int,
    document_data: dict
) -> dict:
    """Update existing document metadata."""

    response = requests.patch(
        f"{API_BASE_URL}/documents/{document_id}/metadata",
        headers={"Authorization": f"Bearer {token}"},
        json=document_data,
        timeout=180
    )

    response.raise_for_status()
    return response.json()


def replace_document(
    token: str,
    document_id: int,
    version: str,
    date_published: str,
    file_name: str,
    file_content: bytes,
    content_type: str
) -> dict:
    """Replace an existing document with an updated file."""

    data = {
        "version": version,
        "date_published": date_published
    }

    files = {
        "file": (file_name, file_content, content_type)
    }

    response = requests.patch(
        f"{API_BASE_URL}/documents/{document_id}/replace",
        headers={"Authorization": f"Bearer {token}"},
        data=data,
        files=files,
        timeout=180
    )

    response.raise_for_status()
    return response.json()


def archive_document(
    token: str,
    document_id: int
) -> dict:
    """Archive a repository document."""

    response = requests.patch(
        f"{API_BASE_URL}/documents/{document_id}/archive",
        headers={"Authorization": f"Bearer {token}"},
        timeout=60
    )

    response.raise_for_status()
    return response.json()


def delete_document(
    token: str,
    document_id: int
) -> None:
    """Permanently delete a repository document."""

    response = requests.delete(
        f"{API_BASE_URL}/documents/{document_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=60
    )

    response.raise_for_status()

# ============================================================
# AI Assistant API
# ============================================================

def get_ai_health(token: str) -> dict:
    """Retrieve AI service health information."""

    response = requests.get(
        f"{API_BASE_URL}/ai/health",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10
    )

    response.raise_for_status()
    return response.json()


def get_ai_stats(token: str) -> dict:
    """Retrieve AI repository statistics."""

    response = requests.get(
        f"{API_BASE_URL}/ai/stats",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10
    )

    response.raise_for_status()
    return response.json()


def ask_ai(token: str, question: str) -> dict:
    """Submit an employee question to the AI assistant."""

    response = requests.post(
        f"{API_BASE_URL}/ai/ask",
        headers={"Authorization": f"Bearer {token}"},
        json={"question": question},
        timeout=180
    )

    response.raise_for_status()
    return response.json()
