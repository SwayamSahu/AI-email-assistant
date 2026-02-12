# src/email_assistant/tools/__init__.py
"""Tools package: registry and common tools for the email assistant.

Summary: Exposes the core tool-loading functions and default mock tools
used by the agents (email sending, triage, and calendar helpers).
"""

from email_assistant.tools.base import get_tools, get_tools_by_name
from email_assistant.tools.default.email_tools import write_email, triage_email, Done
from email_assistant.tools.default.calendar_tools import schedule_meeting, check_calendar_availability

__all__ = [
    "get_tools",
    "get_tools_by_name",
    "write_email",
    "triage_email",
    "Done",
    "schedule_meeting",
    "check_calendar_availability",
]