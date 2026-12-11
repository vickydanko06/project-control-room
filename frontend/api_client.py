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