# src/email_assistant/tools/outlook/__init__.py
"""Outlook tools for email assistant.

Summary: Lightweight wrappers exposing Outlook and Calendar tools used by the
email assistant (fetch, send, calendar check/scheduling).
"""

from email_assistant.tools.outlook.outlook_tools import (
    fetch_emails_tool,
    send_email_tool,
    check_calendar_tool,
    schedule_meeting_tool,
    mark_as_read
)

from email_assistant.tools.outlook.prompt_templates import OUTLOOK_TOOLS_PROMPT

__all__ = [
    "fetch_emails_tool",
    "send_email_tool",
    "check_calendar_tool",
    "schedule_meeting_tool",
    "mark_as_read",
    "OUTLOOK_TOOLS_PROMPT"
]