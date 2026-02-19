# src/email_assistant/tools/outlook/prompt_templates.py
"""Tool prompt templates for Outlook (Microsoft Graph) integration."""

# Outlook tools prompt for insertion into agent system prompts
OUTLOOK_TOOLS_PROMPT = """
1. fetch_emails_tool(email_address, minutes_since) - Fetch recent emails from Outlook
2. send_email_tool(email_id, response_text, email_address, additional_recipients) - Send a reply to an Outlook email thread
3. check_calendar_tool(dates) - Check Outlook Calendar availability for specific dates
4. schedule_meeting_tool(attendees, title, start_time, end_time, organizer_email, timezone) - Schedule a meeting and send invites via Outlook
5. triage_email(ignore, notify, respond) - Triage emails into one of three categories
6. Done - E-mail has been sent
"""

# Combined tools prompt (default + Outlook) for full integration
COMBINED_TOOLS_PROMPT = """
1. fetch_emails_tool(email_address, minutes_since) - Fetch recent emails from Outlook
2. send_email_tool(email_id, response_text, email_address, additional_recipients) - Send a reply to an Outlook email thread
3. check_calendar_tool(dates) - Check Outlook Calendar availability for specific dates
4. schedule_meeting_tool(attendees, title, start_time, end_time, organizer_email, timezone) - Schedule a meeting and send invites via Outlook
5. write_email(to, subject, content) - Draft emails to specified recipients
6. triage_email(ignore, notify, respond) - Triage emails into one of three categories
7. check_calendar_availability(day) - Check available time slots for a given day
8. Done - E-mail has been sent
"""
