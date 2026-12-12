"""
Project Control Room - Shared UI Styles

Provides consistent risk, priority, and workflow
status colors across application tables.
"""

import pandas as pd


RISK_COLORS = {
    "Critical": ("#FEE2E2", "#991B1B"),
    "High": ("#FFEDD5", "#9A3412"),
    "Medium": ("#FEF3C7", "#92400E"),
    "Low": ("#DCFCE7", "#166534"),
    "Very Low": ("#F1F5F9", "#475569"),
}


STATUS_COLORS = {
    "Open": ("#F1F5F9", "#475569"),
    "Not Started": ("#F1F5F9", "#475569"),
    "In Progress": ("#DBEAFE", "#1E40AF"),
    "Pending Review": ("#FEF3C7", "#92400E"),
    "In Review": ("#FEF3C7", "#92400E"),
    "Closed": ("#DCFCE7", "#166534"),
    "Completed": ("#DCFCE7", "#166534"),
    "Archived": ("#E2E8F0", "#475569"),
    "Pending": ("#F1F5F9", "#475569"),
    "Processing": ("#DBEAFE", "#1E40AF"),
    "Indexed": ("#DCFCE7", "#166534"),
    "Failed": ("#FEE2E2", "#991B1B"),
    "Unsupported": ("#FEF3C7", "#92400E"),
}

def risk_style(value: str) -> str:
    """Return CSS styling for a risk or priority value."""

    if value in RISK_COLORS:
        background, foreground = RISK_COLORS[value]

        return f"background-color: {background}; color: {foreground};"
    return ""

def status_style(value: str) -> str:
    """Return CSS styling for a workflow or indexing status."""
    if value in STATUS_COLORS:
            background, foreground = STATUS_COLORS[value]

            return f"background-color: {background}; color: {foreground};"
    return ""

def style_table(records: list[dict]):
    """Apply consistent colors to application tables."""

    df = pd.DataFrame(records)
    styled = df.style

    # Apply risk and priority colors
    for column in ["risk_level", "priority"]:
        if column in df.columns:
            styled = styled.map(
                risk_style,
                subset=[column],
            )

    # Apply workflow and indexing status colors
    for column in ["status", "indexing_status"]:
        if column in df.columns:
            styled = styled.map(
                status_style,
                subset=[column],
            )

    return styled