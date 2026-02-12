# src/email_assistant/tools/gmail/__init__.py
"""Gmail tools for email assistant.

Summary: Lightweight wrappers exposing Gmail and Calendar tools used by the
email assistant (fetch, send, calendar check/scheduling).
"""

from email_assistant.tools.gmail.gmail_tools import (
    fetch_emails_tool,
    send_email_tool,
    check_calendar_tool,
    schedule_meeting_tool
)

from email_assistant.tools.gmail.prompt_templates import GMAIL_TOOLS_PROMPT

__all__ = [
    "fetch_emails_tool",
    "send_email_tool",
    "check_calendar_tool",
    "schedule_meeting_tool",
    "GMAIL_TOOLS_PROMPT"
]