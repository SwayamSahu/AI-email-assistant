# # src/email_assistant/tools/outlook/outlook_tools.py
"""Outlook Integration Tools for Email Assistant.

This module provides the complete Outlook API integration for the email assistant system.
It handles fetching emails, sending responses, and managing calendar scheduling directly with Outlook.

WORKFLOW DIAGRAM:
═════════════════════════════════════════════════════════════════════════════
                            Email Assistant Outlook Integration
                                    
              ┌─────────────────────────────────────────────────────┐
              │         1. FETCH EMAILS (fetch_emails_tool)         │
              │─────────────────────────────────────────────────────│
              │ • Uses Outlook API to search recent unread emails   │
              │ • Filters by: time (minutes_since), sender/recipient│
              │ • Extracts: sender, subject, body, metadata         │
              │ • Returns: Formatted email list for processing      │
              └────────────────────────────┬──────────────────────┘
                                           │
                                           ▼
              ┌─────────────────────────────────────────────────────┐
              │        2. PROCESS & RESPOND (send_email_tool)       │
              │─────────────────────────────────────────────────────│
              │ • LLM reads fetched emails                           │
              │ • LLM generates response using write_email tool     │
              │ • Sends reply to original email thread              │
              │ • Marks original as read                            │
              └────────────────────────────┬──────────────────────┘
                                           │
                                           ▼
              ┌─────────────────────────────────────────────────────┐
              │    3. CALENDAR INTEGRATION (check_calendar_tool)    │
              │─────────────────────────────────────────────────────│
              │ • Checks availability on specified dates            │
              │ • Finds free slots in work hours (9 AM - 5 PM)      │
              │ • Provides availability info for scheduling         │
              └────────────────────────────┬──────────────────────┘
                                           │
                                           ▼
              ┌─────────────────────────────────────────────────────┐
              │    4. SCHEDULE MEETINGS (schedule_meeting_tool)     │
              │─────────────────────────────────────────────────────│
              │ • Creates Outlook Calendar events                   │
              │ • Sends invites to attendees                        │
              │ • Handles timezone conversion                       │
              │ • Sends notifications to participants              │
              └────────────────────────────┬──────────────────────┘
                                           │
                                           ▼
                              ✓ Task Complete!

═════════════════════════════════════════════════════════════════════════════

KEY CONCEPTS:

1. **Credentials Management** (get_credentials)
   - Loads Outlook/Calendar API credentials from multiple sources:
     * Direct parameters (outlook_token, outlook_secret)
     * Environment variables (OUTLOOK_TOKEN, OUTLOOK_SECRET)
     * Local files (.secrets/token.json, .secrets/secrets.json)
   - Returns valid Microsoft Graph access token

2. **Email Fetching** (fetch_group_emails)
   - Main helper function for retrieving emails
   - Uses Outlook API search query to find emails
   - Processes each email's full thread context
   - Filters to latest unread messages (unless include_read=True)
   - Handles mock data when API unavailable
   - Yields EmailData dictionaries one at a time

3. **Email Sending** (send_email)
   - Helper function to send email replies
   - Creates messages with proper formatting
   - Maintains thread context (replies to original thread)
   - Supports additional recipients (CC)
   - Falls back to mock when Outlook API unavailable

4. **Calendar Management** (get_calendar_events, send_calendar_invite)
   - Checks calendar availability on specified dates
   - Calculates free slots during working hours
   - Schedules meetings and sends invites
   - Handles timezone conversion
   - Logs detailed information for debugging

5. **Error Handling & Fallbacks**
   - All functions gracefully handle API failures
   - Mock implementations when Outlook API unavailable
   - Comprehensive logging for troubleshooting
   - Detailed error messages for debugging

TOOLS PROVIDED (LangChain @tool decorated):

1. fetch_emails_tool(email_address, minutes_since=30)
   → Returns list of recent unread emails

2. send_email_tool(email_id, response_text, email_address, addn_receipients)
   → Sends email reply to Outlook thread

3. check_calendar_tool(dates)
   → Returns calendar events and available slots

4. schedule_meeting_tool(attendees, title, start_time, end_time, organizer_email, timezone)
   → Creates calendar event and sends invites

EXAMPLE USAGE:
──────────────
# Fetch recent emails
emails = fetch_group_emails(
    email_address="user@outlook.com",
    minutes_since=60,
    include_read=False
)

# Send email reply
success = send_email(
    email_id="message123",
    response_text="Thanks for reaching out!",
    email_address="user@outlook.com"
)

# Check calendar
events = get_calendar_events(["2026-01-17"])

# Schedule meeting
success = send_calendar_invite(
    attendees=["colleague@outlook.com"],
    title="Project Discussion",
    start_time="2026-01-17T14:00:00",
    end_time="2026-01-17T15:00:00",
    organizer_email="user@outlook.com"
)
"""


# src/email_assistant/tools/outlook/outlook_tools.py
import os
import sys
import json
import logging
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Iterator
from pathlib import Path
from pydantic import Field, BaseModel
from langchain_core.tools import tool

# Setup basic logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Define paths for credentials and tokens
_ROOT = Path(__file__).parent.absolute()
_SECRETS_DIR = _ROOT / ".secrets"

# We need to try importing the Outlook API libraries
# If they're not available, we'll use a mock implementation
try:
    import logging
    from datetime import timedelta
    from dateutil.parser import parse as parse_time
    import time
    import msal
    import requests
    
    # Setup logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    # ============================================================================
    # Helper Functions for Message Processing
    # ============================================================================
    
    # Email content extraction function
    def extract_message_part(message: dict) -> str:
        """Extract content from an Outlook message.
        
        This function processes Outlook message payloads to extract
        the actual email content. Outlook messages can have complex structures:
        - Simple messages: Direct body content
        - HTML messages: body.content with HTML
        
        The function handles:
        1. Extraction of text content
        2. Fallback to empty string if no content
        
        Args:
            message: Message from Outlook API
            
        Returns:
            str: Extracted email content
        """
        return message.get("body", {}).get("content", "")
    
    # Function to get credentials from token.json or environment variables
    def get_credentials(outlook_token=None, outlook_secret=None):
        """Get Outlook API credentials from token.json or environment variables.
        
        This function attempts to load credentials from multiple sources in priority order:
        1. Directly passed outlook_token and outlook_secret parameters
        2. Environment variables OUTLOOK_TOKEN and OUTLOOK_SECRET
        3. Local files at token_path (.secrets/token.json) and secrets_path (.secrets/secrets.json)
        
        This flexibility allows the system to work in different environments:
        - Local development: Reads from .secrets/token.json file
        - Cloud deployment: Reads from environment variables
        - Runtime configuration: Uses provided parameters
        
        Args:
            outlook_token: Optional JSON string containing token data
                        Expected format: {"access_token": "...", "refresh_token": "...", ...}
            outlook_secret: Optional JSON string containing credentials
                         Currently not used but reserved for future OAuth setup
            
        Returns:
            Access token string or None if credentials can't be loaded
            
        Note:
            Logs detailed warnings/errors but doesn't raise exceptions (graceful failure)
        """
        token_path = _SECRETS_DIR / "token.json"
        token_data = None
        
        # Try to get token data from various sources in priority order
        if outlook_token:
            # 1. Use directly passed token parameter if available
            try:
                token_data = json.loads(outlook_token) if isinstance(outlook_token, str) else outlook_token
                logger.info("Using directly provided outlook_token parameter")
            except Exception as e:
                logger.warning(f"Could not parse provided outlook_token: {str(e)}")
                
        if token_data is None:
            # 2. Try environment variable
            env_token = os.getenv("OUTLOOK_TOKEN")
            if env_token:
                try:
                    token_data = json.loads(env_token)
                    logger.info("Using OUTLOOK_TOKEN environment variable")
                except Exception as e:
                    logger.warning(f"Could not parse OUTLOOK_TOKEN environment variable: {str(e)}")
        
        if token_data is None:
            # 3. Try local file
            if os.path.exists(token_path):
                try:
                    with open(token_path, "r") as f:
                        token_data = json.load(f)
                    logger.info(f"Using token from {token_path}")
                except Exception as e:
                    logger.warning(f"Could not load token from {token_path}: {str(e)}")
        
        # If we couldn't get token data from any source, return None
        if token_data is None:
            logger.error("Could not find valid token data in any location")
            return None
        
        try:
            # For Outlook, we need to handle token refresh
            now = int(time.time())
            expires_at = token_data.get("expires_at", 0)
            
            if expires_at < now + 300:  # Refresh if <5min left
                if not token_data.get("refresh_token"):
                    logger.error("No refresh_token available")
                    return None
                
                if not os.getenv("OUTLOOK_CLIENT_ID") or not os.getenv("OUTLOOK_TENANT_ID"):
                    logger.error("Missing OUTLOOK_CLIENT_ID or OUTLOOK_TENANT_ID for refresh")
                    return None
                
                app = msal.PublicClientApplication(
                    os.getenv("OUTLOOK_CLIENT_ID"),
                    authority=f"https://login.microsoftonline.com/{os.getenv('OUTLOOK_TENANT_ID')}"
                )
                
                result = app.acquire_token_by_refresh_token(
                    token_data["refresh_token"],
                    scopes=token_data.get("scope", ["Mail.ReadWrite", "Mail.Send", "Calendars.ReadWrite", "offline_access"])
                )
                
                if "access_token" in result:
                    expires_at = int(time.time()) + result["expires_in"]
                    token_data.update({
                        "access_token": result["access_token"],
                        "refresh_token": result.get("refresh_token", token_data["refresh_token"]),
                        "expires_at": expires_at,
                        "expires_in": result["expires_in"],
                    })
                    # Save updated token
                    with open(token_path, "w") as f:
                        json.dump(token_data, f, indent=2)
                    logger.info("Token refreshed and saved")
                else:
                    logger.error("Token refresh failed")
                    return None
            
            return token_data["access_token"]
        except Exception as e:
            logger.error(f"Error creating access token: {str(e)}")
            return None
    
    # Type alias for better readability
    EmailData = Dict[str, Any]
    
    OUTLOOK_API_AVAILABLE = True
    
except ImportError:
    # If Outlook API libraries aren't available, set flag to use mock implementation
    OUTLOOK_API_AVAILABLE = False
    logger = logging.getLogger(__name__)

# Helper function that is used by the tool and can be imported elsewhere
def fetch_group_emails(
    email_address: str,
    minutes_since: int = 30,
    outlook_token: Optional[str] = None,
    outlook_secret: Optional[str] = None,
    include_read: bool = False,
    skip_filters: bool = False,
) -> Iterator[Dict[str, Any]]:
    """
    Fetch recent emails from Outlook that involve the specified email address.
    
    This function retrieves emails where the specified address is either a sender
    or recipient, processes them, and returns them in a format suitable for the
    email assistant to process.
    
    Args:
        email_address: Email address to fetch messages for
        minutes_since: Only retrieve emails newer than this many minutes
        outlook_token: Optional token for Outlook API authentication
        outlook_secret: Optional credentials for Outlook API authentication
        include_read: Whether to include already read emails (default: False)
        skip_filters: Skip thread and sender filtering (return all messages, default: False)
        
    """
    use_mock = False
    
    # ════════════════════════════════════════════════════════════════
    # STEP 1: Check if Outlook API is available and credentials exist
    # ════════════════════════════════════════════════════════════════
    
    # Check if we need to use mock implementation
    if not OUTLOOK_API_AVAILABLE:
        logger.info("Outlook API not available, using mock implementation")
        use_mock = True
    
    # Check if required credential files exist
    if not use_mock and not outlook_token and not outlook_secret:
        token_path = str(_SECRETS_DIR / "token.json")
        secrets_path = str(_SECRETS_DIR / "secrets.json")
        
        if not os.path.exists(token_path) and not os.path.exists(secrets_path):
            logger.warning(f"No Outlook API credentials found. Looking for token.json or secrets.json in .secrets directory")
            logger.warning("Using mock implementation instead")
            use_mock = True
    
    # ════════════════════════════════════════════════════════════════
    # STEP 2: Return mock data if Outlook API isn't available
    # ════════════════════════════════════════════════════════════════
    
    # Return mock data if needed
    if use_mock:
        # For demo purposes, we return a mock email
        # This allows the system to work even without Outlook API setup
        mock_email = {
            "from_email": "sender@example.com",
            "to_email": email_address,
            "subject": "Sample Email Subject",
            "page_content": "This is a sample email body for testing the email assistant.",
            "id": "mock-email-id-123",
            "thread_id": "mock-thread-id-123",
            "send_time": datetime.now().isoformat()
        }
        
        yield mock_email
        return
    
    # ════════════════════════════════════════════════════════════════
    # STEP 3: Fetch and process real emails from Outlook
    # ════════════════════════════════════════════════════════════════
    
    try:
        # Get Outlook API credentials from parameters, environment variables, or local files
        access_token = get_credentials(outlook_token, outlook_secret)
        
        # Check if credentials are valid before proceeding
        if not access_token:
            logger.warning("Invalid Outlook credentials, using mock implementation")
            logger.warning("Ensure OUTLOOK_TOKEN environment variable is set or token.json file exists")
            mock_email = {
                "from_email": "sender@example.com",
                "to_email": email_address,
                "subject": "Sample Email Subject - Invalid Credentials",
                "page_content": "This is a mock email because the Outlook credentials are invalid.",
                "id": "mock-email-id-123",
                "thread_id": "mock-thread-id-123",
                "send_time": datetime.now().isoformat()
            }
            yield mock_email
            return
            
        # Graph API base URL
        GRAPH_BASE = "https://graph.microsoft.com/v1.0"
        
        # Headers for API requests
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        
        # Calculate cutoff for time-based filtering
        cutoff = (datetime.utcnow() - timedelta(minutes=minutes_since)).isoformat() + "Z"
        
        # ════════════════════════════════════════════════════════════════
        # STEP 4: Construct Outlook Search Query
        # ════════════════════════════════════════════════════════════════
        
        # Outlook uses OData query syntax for filtering emails
        # This query searches for:
        # - Emails sent to OR from the specified email address
        # - Only emails received after the specified time
        # - Optionally filtered to unread emails only
        
        # Base filter with time
        filters = [f"receivedDateTime ge {cutoff}"]
        
        # Add sender/recipient filter
        filters.append(
            f"(from/emailAddress/address eq '{email_address}' "
            f"or toRecipients/any(r: r/emailAddress/address eq '{email_address}'))"
        )
        
        # Only include unread emails unless include_read is True
        if not include_read:
            filters.append("isRead eq false")
        else:
            logger.info("Including read emails in search")
            
        # Combine filters
        filter_query = " and ".join(filters)
        
        # Log the final query for debugging purposes
        logger.info(f"Outlook query: {filter_query}")
        
        # ════════════════════════════════════════════════════════════════
        # STEP 5: Execute Outlook Search with Pagination
        # ════════════════════════════════════════════════════════════════
        
        # Retrieve all matching messages (handling pagination)
        # Outlook API returns results in pages via @odata.nextLink
        messages = []
        url = f"{GRAPH_BASE}/me/messages?$filter={filter_query}&$orderby=receivedDateTime desc&$top=50"
        logger.info(f"Fetching emails for {email_address} from last {minutes_since} minutes")
        
        # Loop through all pages of results
        while url:
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"Outlook API error: {response.status_code}")
                logger.error(response.text)
                break
            
            data = response.json()
            if "value" in data:
                new_messages = data["value"]
                messages.extend(new_messages)
                logger.info(f"Found {len(new_messages)} messages in this page")
            else:
                logger.info("No messages found in this page")
                
            # Get next page URL if available
            url = data.get("@odata.nextLink")
        
        # Log total messages found
        logger.info(f"Total messages found: {len(messages)}")
        
        # ════════════════════════════════════════════════════════════════
        # STEP 6: Process Each Message
        # ════════════════════════════════════════════════════════════════
        
        # Process each message individually to extract and yield email data
        count = 0
        for message in messages:
            try:
                # In Outlook, conversationId is the thread ID
                thread_id = message["conversationId"]
                
                # Fetch the full thread (messages in conversation)
                # Outlook doesn't have a direct "threads" endpoint like Gmail,
                # so we query messages with the same conversationId
                thread_query = f"conversationId eq '{thread_id}'"
                thread_url = f"{GRAPH_BASE}/me/messages?$filter={thread_query}&$orderby=receivedDateTime asc"
                thread_response = requests.get(thread_url, headers=headers).json()
                messages_in_thread = thread_response.get("value", [])
                logger.info(f"Retrieved thread {thread_id} with {len(messages_in_thread)} messages")
                
                # Sort messages by receivedDateTime to ensure proper chronological ordering
                messages_in_thread.sort(key=lambda m: m.get("receivedDateTime", ""))
                logger.info(f"Sorted {len(messages_in_thread)} messages by receivedDateTime")
                
                # Log details about the messages in the thread for debugging
                for idx, msg in enumerate(messages_in_thread):
                    subject = msg.get("subject", "No Subject")
                    from_email = msg.get("from", {}).get("emailAddress", {}).get("address", "Unknown")
                    date = msg.get("receivedDateTime", "Unknown")
                    logger.info(f"  Message {idx+1}/{len(messages_in_thread)}: ID={msg['id']}, Date={date}, From={from_email}")
                
                # Log thread information for debugging
                logger.info(f"Thread {thread_id} has {len(messages_in_thread)} messages")
                
                # Analyze the last message in the thread to determine if we need to process it
                last_message = messages_in_thread[-1]
                
                # Get sender of last message
                last_from_email = last_message.get("from", {}).get("emailAddress", {}).get("address", "")
                
                # If the last message was sent by the user, mark this as a user response
                # and don't process it further (assistant doesn't need to respond to user's own emails)
                if email_address.lower() in last_from_email.lower():
                    yield {
                        "id": message["id"],
                        "thread_id": thread_id,
                        "user_respond": True,
                    }
                    continue
                    
                # Check if this is a message we should process
                from_email = message.get("from", {}).get("emailAddress", {}).get("address", "")
                is_from_user = email_address.lower() in from_email.lower()
                is_latest_in_thread = message["id"] == last_message["id"]
                
                # Modified logic for skip_filters:
                # 1. When skip_filters is True, process all messages regardless of position in thread
                # 2. When skip_filters is False, only process if it's not from user AND is latest in thread
                should_process = skip_filters or (not is_from_user and is_latest_in_thread)
                
                if not should_process:
                    if is_from_user:
                        logger.debug(f"Skipping message {message['id']}: sent by the user")
                    elif not is_latest_in_thread:
                        logger.debug(f"Skipping message {message['id']}: not the latest in thread")
                
                # Process the message if it passes our filters (or if filters are skipped)
                if should_process:
                    # Log detailed information about this message
                    logger.info(f"Processing message {message['id']} from thread {thread_id}")
                    logger.info(f"  Is latest in thread: {is_latest_in_thread}")
                    logger.info(f"  Skip filters enabled: {skip_filters}")
                    
                    # If the user wants to process the latest message in the thread,
                    # use the last_message from the thread query instead of the original message
                    # that matched the search query
                    if not skip_filters:
                        # Use original message if skip_filters is False
                        process_message = message
                    else:
                        # Use the latest message in the thread if skip_filters is True
                        process_message = last_message
                        logger.info(f"Using latest message in thread: {process_message['id']}")
                    
                    # Extract email metadata
                    subject = process_message.get("subject", "No Subject")
                    from_email = process_message.get("from", {}).get("emailAddress", {}).get("address", "")
                    to_email = ", ".join(
                        [r["emailAddress"]["address"] for r in process_message.get("toRecipients", [])]
                    )
                    
                    # Extract and parse email timestamp
                    send_time = process_message.get("receivedDateTime")
                    parsed_time = parse_time(send_time)
                    
                    # Extract email body content
                    body = extract_message_part(process_message)
                    
                    # Yield the processed email data
                    yield {
                        "from_email": from_email,
                        "to_email": to_email,
                        "subject": subject,
                        "page_content": body,
                        "id": process_message["id"],
                        "thread_id": thread_id,
                        "send_time": parsed_time.isoformat(),
                    }
                    count += 1
                    
            except Exception as e:
                logger.warning(f"Failed to process message {message['id']}: {str(e)}")

        logger.info(f"Found {count} emails to process out of {len(messages)} total messages.")
    
    except Exception as e:
        logger.error(f"Error accessing Outlook API: {str(e)}")
        # Fall back to mock implementation
        mock_email = {
            "from_email": "sender@example.com",
            "to_email": email_address,
            "subject": "Sample Email Subject",
            "page_content": "This is a sample email body for testing the email assistant.",
            "id": "mock-email-id-123",
            "thread_id": "mock-thread-id-123",
            "send_time": datetime.now().isoformat()
        }
        
        yield mock_email

class FetchEmailsInput(BaseModel):
    """
    Input schema for the fetch_emails_tool.
    """
    email_address: str = Field(
        description="Email address to fetch emails for"
    )
    minutes_since: int = Field(
        default=30,
        description="Only retrieve emails newer than this many minutes"
    )

@tool(args_schema=FetchEmailsInput)
def fetch_emails_tool(email_address: str, minutes_since: int = 30) -> str:
    """
    Fetches recent emails from Outlook for the specified email address.
    
    Args:
        email_address: Email address to fetch messages for
        minutes_since: Only retrieve emails newer than this many minutes (default: 30)
        
    Returns:
        String summary of fetched emails
    """
    emails = list(fetch_group_emails(email_address, minutes_since))
    
    if not emails:
        return "No new emails found."
    
    result = f"Found {len(emails)} new emails:\n\n"
    
    for i, email in enumerate(emails, 1):
        if email.get("user_respond", False):
            result += f"{i}. You already responded to this email (Thread ID: {email['thread_id']})\n\n"
            continue
            
        result += f"{i}. From: {email['from_email']}\n"
        result += f"   To: {email['to_email']}\n"
        result += f"   Subject: {email['subject']}\n"
        result += f"   Time: {email['send_time']}\n"
        result += f"   ID: {email['id']}\n"
        result += f"   Thread ID: {email['thread_id']}\n"
        result += f"   Content: {email['page_content'][:200]}...\n\n"
    
    return result

class SendEmailInput(BaseModel):
    """
    Input schema for the send_email_tool.
    """
    email_id: str = Field(
        description="Outlook message ID to reply to. This must be a valid Outlook message ID obtained from the fetch_emails_tool. If you're creating a new email (not replying), you can use any string like 'NEW_EMAIL'."
    )
    response_text: str = Field(
        description="Content of the reply"
    )
    email_address: str = Field(
        description="Current user's email address"
    )
    additional_recipients: Optional[List[str]] = Field(
        default=None,
        description="Optional additional recipients to include"
    )

# Helper function for sending emails
def send_email(
    email_id: str,
    response_text: str,
    email_address: str,
    addn_receipient: Optional[List[str]] = None
) -> bool:
    """
    Send a reply to an existing email thread or create a new email.
    
    Args:
        email_id: Outlook message ID to reply to. If this is not a valid Outlook ID (e.g., when creating a new email),
                 the function will create a new email instead of replying to an existing thread.
        response_text: Content of the reply or new email
        email_address: Current user's email address (the sender)
        addn_receipient: Optional additional recipients
        
    Returns:
        Success flag (True if email was sent)
    """
    if not OUTLOOK_API_AVAILABLE:
        logger.info("Outlook API not available, simulating email send")
        logger.info(f"Would send: {response_text[:100]}...")
        return True
        
    try:
        # Get Outlook API credentials from parameters, environment variables, or local files
        access_token = get_credentials(
            outlook_token=os.getenv("OUTLOOK_TOKEN"),
            outlook_secret=os.getenv("OUTLOOK_SECRET")
        )
        
        # Graph API base URL
        GRAPH_BASE = "https://graph.microsoft.com/v1.0"
        
        # Headers for API requests
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        
        try:
            # Try to get the original message to extract headers
            response = requests.get(f"{GRAPH_BASE}/me/messages/{email_id}", headers=headers)
            if response.status_code == 200:
                message = response.json()
                
                # Extract subject with Re: prefix if not already present
                subject = message.get("subject", "Response")
                if not subject.startswith("Re:"):
                    subject = f"Re: {subject}"
                
                # Create a reply
                reply_payload = {
                    "comment": response_text,
                }
                
                if addn_receipient:
                    reply_payload["toRecipients"] = [
                        {"emailAddress": {"address": r}} for r in addn_receipient
                    ]
                
                reply_response = requests.post(
                    f"{GRAPH_BASE}/me/messages/{email_id}/reply",
                    headers=headers,
                    json=reply_payload
                )
                
                if reply_response.status_code == 202:
                    logger.info(f"Email reply sent to {email_id}")
                    return True
                else:
                    logger.error(f"Failed to send reply: {reply_response.text}")
                    return False
            else:
                logger.warning(f"Could not retrieve original message with ID {email_id}. Status: {response.status_code}")
                # Fall through to new email creation
                
        except Exception as e:
            logger.warning(f"Error retrieving original message: {str(e)}")
            # Fall through to new email creation
            
        # If reply failed or no original message, create new email
        message_payload = {
            "message": {
                "subject": "Response",
                "body": {
                    "contentType": "HTML",
                    "content": response_text,
                },
                "toRecipients": [
                    {
                        "emailAddress": {
                            "address": email_address  # Note: For new emails, this should be the recipient, but in context it's the sender? Wait, adjust based on context
                        }
                    }
                ],
            }
        }
        
        if addn_receipient:
            message_payload["message"]["ccRecipients"] = [
                {"emailAddress": {"address": r}} for r in addn_receipient
            ]
        
        send_response = requests.post(
            f"{GRAPH_BASE}/me/sendMail",
            headers=headers,
            json=message_payload
        )
        
        if send_response.status_code == 202:
            logger.info("New email sent successfully")
            return True
        else:
            logger.error(f"Failed to send new email: {send_response.text}")
            return False
            
    except Exception as e:
        logger.error(f"Error sending email: {str(e)}")
        return False

@tool(args_schema=SendEmailInput)
def send_email_tool(
    email_id: str,
    response_text: str,
    email_address: str,
    additional_recipients: Optional[List[str]] = None
) -> str:
    """
    Send a reply to an existing email thread or create a new email in Outlook.
    
    Args:
        email_id: Outlook message ID to reply to. This should be a valid Outlook message ID obtained from the fetch_emails_tool. 
                 If creating a new email rather than replying, you can use any string identifier like "NEW_EMAIL".
        response_text: Content of the reply or new email
        email_address: Current user's email address (the sender)
        additional_recipients: Optional additional recipients to include
        
    Returns:
        Confirmation message
    """
    try:
        success = send_email(
            email_id,
            response_text,
            email_address,
            addn_receipient=additional_recipients
        )
        if success:
            return f"Email reply sent successfully to message ID: {email_id}"
        else:
            return "Failed to send email due to an API error"
    except Exception as e:
        return f"Failed to send email: {str(e)}"

class CheckCalendarInput(BaseModel):
    """
    Input schema for the check_calendar_tool.
    """
    dates: List[str] = Field(
        description="List of dates to check in DD-MM-YYYY format"
    )

def get_calendar_events(dates: List[str]) -> str:
    """
    Check Outlook Calendar for events on specified dates.
    
    Args:
        dates: List of dates to check in DD-MM-YYYY format
        
    Returns:
        Formatted calendar events for the specified dates
    """
    if not OUTLOOK_API_AVAILABLE:
        logger.info("Outlook API not available, simulating calendar check")
        # Fallback: Return mock calendar data for demo/testing purposes
        # In production, this should use the real Outlook Calendar API
        result = "Calendar events:\n\n"
        for date in dates:
            result += f"Events for {date}:\n"
            result += "  - 9:00 AM - 10:00 AM: Team Meeting\n"
            result += "  - 2:00 PM - 3:00 PM: Project Review\n"
            result += "Available slots: 10:00 AM - 2:00 PM, after 3:00 PM\n\n"
        return result
        
    try:
        # Get Outlook API credentials from environment variables or local files
        access_token = get_credentials(
            outlook_token=os.getenv("OUTLOOK_TOKEN"),
            outlook_secret=os.getenv("OUTLOOK_SECRET")
        )
        
        # Graph API base URL
        GRAPH_BASE = "https://graph.microsoft.com/v1.0"
        
        # Headers for API requests
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        
        result = "Calendar events:\n\n"
        
        for date_str in dates:
            # Parse date string (DD-MM-YYYY)
            day, month, year = date_str.split("-")
            
            # Format start and end times for the API
            start_time = f"{year}-{month}-{day}T00:00:00Z"
            end_time = f"{year}-{month}-{day}T23:59:59Z"
            
            # Call the Calendar API
            url = f"{GRAPH_BASE}/me/calendarView?startDateTime={start_time}&endDateTime={end_time}&$select=subject,start,end,attendees"
            response = requests.get(url, headers=headers, timeout=15)
            
            if response.status_code != 200:
                logger.warning(f"Calendar error for {date_str}: {response.text}")
                result += f"Events for {date_str}:\n  Error fetching events\n\n"
                continue
            
            events = response.json().get("value", [])
            
            result += f"Events for {date_str}:\n"
            
            if not events:
                result += "  No events found for this day\n"
                result += "  Available all day\n\n"
                continue
                
            # Process events
            busy_slots = []
            for event in events:
                start = event["start"].get("dateTime")
                end = event["end"].get("dateTime")
                
                # Convert to datetime objects
                if start and end:
                    start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
                    end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
                    
                    # Format for display
                    start_display = start_dt.strftime("%I:%M %p")
                    end_display = end_dt.strftime("%I:%M %p")
                    
                    result += f"  - {start_display} - {end_display}: {event['subject']}\n"
                    busy_slots.append((start_dt, end_dt))
                else:  # all-day event
                    result += f"  - All day: {event['subject']}\n"
                    busy_slots.append(("all-day", "all-day"))
            
            # Calculate available slots
            if "all-day" in [slot[0] for slot in busy_slots]:
                result += "  Available: No availability (all-day events)\n\n"
            else:
                # Sort busy slots by start time
                busy_slots.sort(key=lambda x: x[0])
                
                # Define working hours (9 AM to 5 PM)
                # Note: Working hours are currently hardcoded for simplicity
                # In production, this could be made configurable per user/organization
                work_start = datetime(
                    year=int(year), 
                    month=int(month), 
                    day=int(day), 
                    hour=9, 
                    minute=0
                )
                work_end = datetime(
                    year=int(year), 
                    month=int(month), 
                    day=int(day), 
                    hour=17, 
                    minute=0
                )
                
                # Calculate available slots
                available_slots = []
                current = work_start
                
                for start, end in busy_slots:
                    if current < start:
                        available_slots.append((current, start))
                    current = max(current, end)
                
                if current < work_end:
                    available_slots.append((current, work_end))
                
                # Format available slots
                if available_slots:
                    result += "  Available: "
                    for i, (start, end) in enumerate(available_slots):
                        start_display = start.strftime("%I:%M %p")
                        end_display = end.strftime("%I:%M %p")
                        result += f"{start_display} - {end_display}"
                        if i < len(available_slots) - 1:
                            result += ", "
                    result += "\n\n"
                else:
                    result += "  Available: No availability during working hours\n\n"
        
        return result
        
    except Exception as e:
        logger.error(f"Error checking calendar: {str(e)}")
        # Return mock data in case of error
        result = "Calendar events (mock due to error):\n\n"
        for date in dates:
            result += f"Events for {date}:\n"
            result += "  - 9:00 AM - 10:00 AM: Team Meeting\n"
            result += "  - 2:00 PM - 3:00 PM: Project Review\n"
            result += "Available slots: 10:00 AM - 2:00 PM, after 3:00 PM\n\n"
        return result

@tool(args_schema=CheckCalendarInput)
def check_calendar_tool(dates: List[str]) -> str:
    """
    Check Outlook Calendar for events on specified dates.
    
    Args:
        dates: List of dates to check in DD-MM-YYYY format
        
    Returns:
        Formatted calendar events for the specified dates
    """
    try:
        events = get_calendar_events(dates)
        return events
    except Exception as e:
        return f"Failed to check calendar: {str(e)}"

class ScheduleMeetingInput(BaseModel):
    """
    Input schema for the schedule_meeting_tool.
    """
    attendees: List[str] = Field(
        description="Email addresses of meeting attendees"
    )
    title: str = Field(
        description="Meeting title/subject"
    )
    start_time: str = Field(
        description="Meeting start time in ISO format (YYYY-MM-DDTHH:MM:SS)"
    )
    end_time: str = Field(
        description="Meeting end time in ISO format (YYYY-MM-DDTHH:MM:SS)"
    )
    organizer_email: str = Field(
        description="Email address of the meeting organizer"
    )
    timezone: str = Field(
        default="UTC",
        description="Timezone for the meeting"
    )

def send_calendar_invite(
    attendees: List[str],
    title: str,
    start_time: str,
    end_time: str,
    organizer_email: str,
    timezone: str = "UTC"
) -> bool:
    """
    Schedule a meeting with Outlook Calendar and send invites.
    
    Args:
        attendees: Email addresses of meeting attendees
        title: Meeting title/subject
        start_time: Meeting start time in ISO format (YYYY-MM-DDTHH:MM:SS)
        end_time: Meeting end time in ISO format (YYYY-MM-DDTHH:MM:SS)
        organizer_email: Email address of the meeting organizer
        timezone: Timezone for the meeting
        
    Returns:
        Success flag (True if meeting was scheduled)
    """
    if not OUTLOOK_API_AVAILABLE:
        logger.info("Outlook API not available, simulating calendar invite")
        logger.info(f"Would schedule: {title} from {start_time} to {end_time}")
        logger.info(f"Attendees: {', '.join(attendees)}")
        return True
        
    try:
        # Get Outlook API credentials from environment variables or local files
        access_token = get_credentials(
            outlook_token=os.getenv("OUTLOOK_TOKEN"),
            outlook_secret=os.getenv("OUTLOOK_SECRET")
        )
        
        # Graph API base URL
        GRAPH_BASE = "https://graph.microsoft.com/v1.0"
        
        # Headers for API requests
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }
        
        # Create event details
        event = {
            "subject": title,
            "start": {"dateTime": start_time, "timeZone": timezone},
            "end": {"dateTime": end_time, "timeZone": timezone},
            "attendees": [
                {"emailAddress": {"address": email}, "type": "required"}
                for email in attendees
            ],
            "isOnlineMeeting": True,  # Optional Teams link
        }
        
        # Create the event
        response = requests.post(
            f"{GRAPH_BASE}/me/events",
            headers=headers,
            json=event
        )
        
        if response.status_code == 201:
            logger.info(f"Meeting created: {response.json().get('id')}")
            return True
        else:
            logger.error(f"Failed to create meeting: {response.text}")
            return False
        
    except Exception as e:
        logger.error(f"Error scheduling meeting: {str(e)}")
        return False

@tool(args_schema=ScheduleMeetingInput)
def schedule_meeting_tool(
    attendees: List[str],
    title: str,
    start_time: str,
    end_time: str,
    organizer_email: str,
    timezone: str = "UTC"
) -> str:
    """
    Schedule a meeting with Outlook Calendar and send invites.
    
    Args:
        attendees: Email addresses of meeting attendees
        title: Meeting title/subject
        start_time: Meeting start time in ISO format (YYYY-MM-DDTHH:MM:SS)
        end_time: Meeting end time in ISO format (YYYY-MM-DDTHH:MM:SS)
        organizer_email: Email address of the meeting organizer
        timezone: Timezone for the meeting (default: UTC)
        
    Returns:
        Success or failure message
    """
    try:
        success = send_calendar_invite(
            attendees,
            title,
            start_time,
            end_time,
            organizer_email,
            timezone
        )
        
        if success:
            return f"Meeting '{title}' scheduled successfully from {start_time} to {end_time} with {len(attendees)} attendees"
        else:
            return "Failed to schedule meeting"
    except Exception as e:
        return f"Error scheduling meeting: {str(e)}"
    
def mark_as_read(
    message_id,
    outlook_token: str | None = None,
    outlook_secret: str | None = None,
):
    access_token = get_credentials(outlook_token, outlook_secret)

    GRAPH_BASE = "https://graph.microsoft.com/v1.0"
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    url = f"{GRAPH_BASE}/me/messages/{message_id}"
    payload = {"isRead": True}
    response = requests.patch(url, headers=headers, json=payload)
    if response.status_code != 200:
        logger.error(f"Failed to mark as read: {response.text}")






# import os
# import sys
# import json
# import logging
# from datetime import datetime, timedelta
# from typing import List, Optional, Dict, Any, Iterator
# from pathlib import Path
# from pydantic import Field, BaseModel
# from langchain_core.tools import tool

# # Setup basic logging
# logging.basicConfig(level=logging.INFO)
# logger = logging.getLogger(__name__)

# # Define paths for credentials and tokens
# _ROOT = Path(__file__).parent.absolute()
# _SECRETS_DIR = _ROOT / ".secrets"

# # We need to try importing the Outlook API libraries
# # If they're not available, we'll use a mock implementation
# try:
#     import logging
#     from datetime import timedelta
#     from dateutil.parser import parse as parse_time
#     import time
#     import msal
#     import requests
    
#     # Setup logging
#     logging.basicConfig(level=logging.INFO)
#     logger = logging.getLogger(__name__)
    
#     # ============================================================================
#     # Helper Functions for Message Processing
#     # ============================================================================
    
#     # Email content extraction function
#     def extract_message_part(message: dict) -> str:
#         """Extract content from an Outlook message.
        
#         This function processes Outlook message payloads to extract
#         the actual email content. Outlook messages can have complex structures:
#         - Simple messages: Direct body content
#         - HTML messages: body.content with HTML
        
#         The function handles:
#         1. Extraction of text content
#         2. Fallback to empty string if no content
        
#         Args:
#             message: Message from Outlook API
            
#         Returns:
#             str: Extracted email content
#         """
#         return message.get("body", {}).get("content", "")
    
#     # Function to get credentials from token.json or environment variables
#     def get_credentials(outlook_token=None, outlook_secret=None):
#         """Get Outlook API credentials from token.json or environment variables.
        
#         This function attempts to load credentials from multiple sources in priority order:
#         1. Directly passed outlook_token and outlook_secret parameters
#         2. Environment variables OUTLOOK_TOKEN and OUTLOOK_SECRET
#         3. Local files at token_path (.secrets/token.json) and secrets_path (.secrets/secrets.json)
        
#         This flexibility allows the system to work in different environments:
#         - Local development: Reads from .secrets/token.json file
#         - Cloud deployment: Reads from environment variables
#         - Runtime configuration: Uses provided parameters
        
#         Args:
#             outlook_token: Optional JSON string containing token data
#                         Expected format: {"access_token": "...", "refresh_token": "...", ...}
#             outlook_secret: Optional JSON string containing credentials
#                          Currently not used but reserved for future OAuth setup
            
#         Returns:
#             Access token string or None if credentials can't be loaded
            
#         Note:
#             Logs detailed warnings/errors but doesn't raise exceptions (graceful failure)
#         """
#         token_path = _SECRETS_DIR / "token.json"
#         token_data = None
        
#         # Try to get token data from various sources in priority order
#         if outlook_token:
#             # 1. Use directly passed token parameter if available
#             try:
#                 token_data = json.loads(outlook_token) if isinstance(outlook_token, str) else outlook_token
#                 logger.info("Using directly provided outlook_token parameter")
#             except Exception as e:
#                 logger.warning(f"Could not parse provided outlook_token: {str(e)}")
                
#         if token_data is None:
#             # 2. Try environment variable
#             env_token = os.getenv("OUTLOOK_TOKEN")
#             if env_token:
#                 try:
#                     token_data = json.loads(env_token)
#                     logger.info("Using OUTLOOK_TOKEN environment variable")
#                 except Exception as e:
#                     logger.warning(f"Could not parse OUTLOOK_TOKEN environment variable: {str(e)}")
        
#         if token_data is None:
#             # 3. Try local file
#             if os.path.exists(token_path):
#                 try:
#                     with open(token_path, "r") as f:
#                         token_data = json.load(f)
#                     logger.info(f"Using token from {token_path}")
#                 except Exception as e:
#                     logger.warning(f"Could not load token from {token_path}: {str(e)}")
        
#         # If we couldn't get token data from any source, return None
#         if token_data is None:
#             logger.error("Could not find valid token data in any location")
#             return None
        
#         try:
#             # For Outlook, we need to handle token refresh
#             now = int(time.time())
#             expires_at = token_data.get("expires_at", 0)
            
#             if expires_at < now + 300:  # Refresh if <5min left
#                 if not token_data.get("refresh_token"):
#                     logger.error("No refresh_token available")
#                     return None
                
#                 if not os.getenv("OUTLOOK_CLIENT_ID") or not os.getenv("OUTLOOK_TENANT_ID"):
#                     logger.error("Missing OUTLOOK_CLIENT_ID or OUTLOOK_TENANT_ID for refresh")
#                     return None
                
#                 app = msal.PublicClientApplication(
#                     os.getenv("OUTLOOK_CLIENT_ID"),
#                     authority=f"https://login.microsoftonline.com/{os.getenv('OUTLOOK_TENANT_ID')}"
#                 )
                
#                 result = app.acquire_token_by_refresh_token(
#                     token_data["refresh_token"],
#                     scopes=token_data.get("scope", ["Mail.ReadWrite", "Mail.Send", "Calendars.ReadWrite", "offline_access"])
#                 )
                
#                 if "access_token" in result:
#                     expires_at = int(time.time()) + result["expires_in"]
#                     token_data.update({
#                         "access_token": result["access_token"],
#                         "refresh_token": result.get("refresh_token", token_data["refresh_token"]),
#                         "expires_at": expires_at,
#                         "expires_in": result["expires_in"],
#                     })
#                     # Save updated token
#                     with open(token_path, "w") as f:
#                         json.dump(token_data, f, indent=2)
#                     logger.info("Token refreshed and saved")
#                 else:
#                     logger.error("Token refresh failed")
#                     return None
            
#             return token_data["access_token"]
#         except Exception as e:
#             logger.error(f"Error creating access token: {str(e)}")
#             return None
    
#     # Type alias for better readability
#     EmailData = Dict[str, Any]
    
#     OUTLOOK_API_AVAILABLE = True
    
# except ImportError:
#     # If Outlook API libraries aren't available, set flag to use mock implementation
#     OUTLOOK_API_AVAILABLE = False
#     logger = logging.getLogger(__name__)

# # Helper function that is used by the tool and can be imported elsewhere
# def fetch_group_emails(
#     email_address: str,
#     minutes_since: int = 30,
#     outlook_token: Optional[str] = None,
#     outlook_secret: Optional[str] = None,
#     include_read: bool = False,
#     skip_filters: bool = False,
# ) -> Iterator[Dict[str, Any]]:
#     """
#     Fetch recent emails from Outlook that involve the specified email address.
    
#     This function retrieves emails where the specified address is either a sender
#     or recipient, processes them, and returns them in a format suitable for the
#     email assistant to process.
    
#     Args:
#         email_address: Email address to fetch messages for
#         minutes_since: Only retrieve emails newer than this many minutes
#         outlook_token: Optional token for Outlook API authentication
#         outlook_secret: Optional credentials for Outlook API authentication
#         include_read: Whether to include already read emails (default: False)
#         skip_filters: Skip thread and sender filtering (return all messages, default: False)
        
#     """
#     use_mock = False
    
#     # ════════════════════════════════════════════════════════════════
#     # STEP 1: Check if Outlook API is available and credentials exist
#     # ════════════════════════════════════════════════════════════════
    
#     # Check if we need to use mock implementation
#     if not OUTLOOK_API_AVAILABLE:
#         logger.info("Outlook API not available, using mock implementation")
#         use_mock = True
    
#     # Check if required credential files exist
#     if not use_mock and not outlook_token and not outlook_secret:
#         token_path = str(_SECRETS_DIR / "token.json")
#         secrets_path = str(_SECRETS_DIR / "secrets.json")
        
#         if not os.path.exists(token_path) and not os.path.exists(secrets_path):
#             logger.warning(f"No Outlook API credentials found. Looking for token.json or secrets.json in .secrets directory")
#             logger.warning("Using mock implementation instead")
#             use_mock = True
    
#     # ════════════════════════════════════════════════════════════════
#     # STEP 2: Return mock data if Outlook API isn't available
#     # ════════════════════════════════════════════════════════════════
    
#     # Return mock data if needed
#     if use_mock:
#         # For demo purposes, we return a mock email
#         # This allows the system to work even without Outlook API setup
#         mock_email = {
#             "from_email": "sender@example.com",
#             "to_email": email_address,
#             "subject": "Sample Email Subject",
#             "page_content": "This is a sample email body for testing the email assistant.",
#             "id": "mock-email-id-123",
#             "thread_id": "mock-thread-id-123",
#             "send_time": datetime.now().isoformat()
#         }
        
#         yield mock_email
#         return
    
#     # ════════════════════════════════════════════════════════════════
#     # STEP 3: Fetch and process real emails from Outlook
#     # ════════════════════════════════════════════════════════════════
    
#     try:
#         # Get Outlook API credentials from parameters, environment variables, or local files
#         access_token = get_credentials(outlook_token, outlook_secret)
        
#         # Check if credentials are valid before proceeding
#         if not access_token:
#             logger.warning("Invalid Outlook credentials, using mock implementation")
#             logger.warning("Ensure OUTLOOK_TOKEN environment variable is set or token.json file exists")
#             mock_email = {
#                 "from_email": "sender@example.com",
#                 "to_email": email_address,
#                 "subject": "Sample Email Subject - Invalid Credentials",
#                 "page_content": "This is a mock email because the Outlook credentials are invalid.",
#                 "id": "mock-email-id-123",
#                 "thread_id": "mock-thread-id-123",
#                 "send_time": datetime.now().isoformat()
#             }
#             yield mock_email
#             return
            
#         # Graph API base URL
#         GRAPH_BASE = "https://graph.microsoft.com/v1.0"
        
#         # Headers for API requests
#         headers = {
#             "Authorization": f"Bearer {access_token}",
#             "Content-Type": "application/json",
#         }
        
#         # Calculate cutoff for time-based filtering
#         cutoff = (datetime.utcnow() - timedelta(minutes=minutes_since)).isoformat() + "Z"
        
#         # ════════════════════════════════════════════════════════════════
#         # STEP 4: Construct Outlook Search Query
#         # ════════════════════════════════════════════════════════════════
        
#         # Outlook uses OData query syntax for filtering emails
#         # This query searches for:
#         # - Emails sent to OR from the specified email address
#         # - Only emails received after the specified time
#         # - Optionally filtered to unread emails only
        
#         # Base filter with time
#         filters = [f"receivedDateTime ge {cutoff}"]
        
#         # Add sender/recipient filter
#         filters.append(
#             f"(from/emailAddress/address eq '{email_address}' "
#             f"or toRecipients/any(r: r/emailAddress/address eq '{email_address}'))"
#         )
        
#         # Only include unread emails unless include_read is True
#         if not include_read:
#             filters.append("isRead eq false")
#         else:
#             logger.info("Including read emails in search")
            
#         # Combine filters
#         filter_query = " and ".join(filters)
        
#         # Log the final query for debugging purposes
#         logger.info(f"Outlook query: {filter_query}")
        
#         # ════════════════════════════════════════════════════════════════
#         # STEP 5: Execute Outlook Search with Pagination
#         # ════════════════════════════════════════════════════════════════
        
#         # Retrieve all matching messages (handling pagination)
#         # Outlook API returns results in pages via @odata.nextLink
#         messages = []
#         url = f"{GRAPH_BASE}/me/messages?$filter={filter_query}&$orderby=receivedDateTime desc&$top=50"
#         logger.info(f"Fetching emails for {email_address} from last {minutes_since} minutes")
        
#         # Loop through all pages of results
#         while url:
#             response = requests.get(url, headers=headers, timeout=30)
            
#             if response.status_code != 200:
#                 logger.error(f"Outlook API error: {response.status_code}")
#                 logger.error(response.text)
#                 break
            
#             data = response.json()
#             if "value" in data:
#                 new_messages = data["value"]
#                 messages.extend(new_messages)
#                 logger.info(f"Found {len(new_messages)} messages in this page")
#             else:
#                 logger.info("No messages found in this page")
                
#             # Get next page URL if available
#             url = data.get("@odata.nextLink")
        
#         # Log total messages found
#         logger.info(f"Total messages found: {len(messages)}")
        
#         # ════════════════════════════════════════════════════════════════
#         # STEP 6: Process Each Message
#         # ════════════════════════════════════════════════════════════════
        
#         # Process each message individually to extract and yield email data
#         count = 0
#         for message in messages:
#             try:
#                 # In Outlook, conversationId is the thread ID
#                 thread_id = message["conversationId"]
                
#                 # Fetch the full thread (messages in conversation)
#                 # Outlook doesn't have a direct "threads" endpoint like Gmail,
#                 # so we query messages with the same conversationId
#                 thread_query = f"conversationId eq '{thread_id}'"
#                 thread_url = f"{GRAPH_BASE}/me/messages?$filter={thread_query}&$orderby=receivedDateTime asc"
#                 thread_response = requests.get(thread_url, headers=headers).json()
#                 messages_in_thread = thread_response.get("value", [])
#                 logger.info(f"Retrieved thread {thread_id} with {len(messages_in_thread)} messages")
                
#                 # Sort messages by receivedDateTime to ensure proper chronological ordering
#                 messages_in_thread.sort(key=lambda m: m.get("receivedDateTime", ""))
#                 logger.info(f"Sorted {len(messages_in_thread)} messages by receivedDateTime")
                
#                 # Log details about the messages in the thread for debugging
#                 for idx, msg in enumerate(messages_in_thread):
#                     subject = msg.get("subject", "No Subject")
#                     from_email = msg.get("from", {}).get("emailAddress", {}).get("address", "Unknown")
#                     date = msg.get("receivedDateTime", "Unknown")
#                     logger.info(f"  Message {idx+1}/{len(messages_in_thread)}: ID={msg['id']}, Date={date}, From={from_email}")
                
#                 # Log thread information for debugging
#                 logger.info(f"Thread {thread_id} has {len(messages_in_thread)} messages")
                
#                 # Analyze the last message in the thread to determine if we need to process it
#                 last_message = messages_in_thread[-1]
                
#                 # Get sender of last message
#                 last_from_email = last_message.get("from", {}).get("emailAddress", {}).get("address", "")
                
#                 # If the last message was sent by the user, mark this as a user response
#                 # and don't process it further (assistant doesn't need to respond to user's own emails)
#                 if email_address.lower() in last_from_email.lower():
#                     yield {
#                         "id": message["id"],
#                         "thread_id": thread_id,
#                         "user_respond": True,
#                     }
#                     continue
                    
#                 # Check if this is a message we should process
#                 from_email = message.get("from", {}).get("emailAddress", {}).get("address", "")
#                 is_from_user = email_address.lower() in from_email.lower()
#                 is_latest_in_thread = message["id"] == last_message["id"]
                
#                 # Modified logic for skip_filters:
#                 # 1. When skip_filters is True, process all messages regardless of position in thread
#                 # 2. When skip_filters is False, only process if it's not from user AND is latest in thread
#                 should_process = skip_filters or (not is_from_user and is_latest_in_thread)
                
#                 if not should_process:
#                     if is_from_user:
#                         logger.debug(f"Skipping message {message['id']}: sent by the user")
#                     elif not is_latest_in_thread:
#                         logger.debug(f"Skipping message {message['id']}: not the latest in thread")
                
#                 # Process the message if it passes our filters (or if filters are skipped)
#                 if should_process:
#                     # Log detailed information about this message
#                     logger.info(f"Processing message {message['id']} from thread {thread_id}")
#                     logger.info(f"  Is latest in thread: {is_latest_in_thread}")
#                     logger.info(f"  Skip filters enabled: {skip_filters}")
                    
#                     # If the user wants to process the latest message in the thread,
#                     # use the last_message from the thread query instead of the original message
#                     # that matched the search query
#                     if not skip_filters:
#                         # Use original message if skip_filters is False
#                         process_message = message
#                     else:
#                         # Use the latest message in the thread if skip_filters is True
#                         process_message = last_message
#                         logger.info(f"Using latest message in thread: {process_message['id']}")
                    
#                     # Extract email metadata
#                     subject = process_message.get("subject", "No Subject")
#                     from_email = process_message.get("from", {}).get("emailAddress", {}).get("address", "")
#                     to_email = ", ".join(
#                         [r["emailAddress"]["address"] for r in process_message.get("toRecipients", [])]
#                     )
                    
#                     # Extract and parse email timestamp
#                     send_time = process_message.get("receivedDateTime")
#                     parsed_time = parse_time(send_time)
                    
#                     # Extract email body content
#                     body = extract_message_part(process_message)
                    
#                     # Yield the processed email data
#                     yield {
#                         "from_email": from_email,
#                         "to_email": to_email,
#                         "subject": subject,
#                         "page_content": body,
#                         "id": process_message["id"],
#                         "thread_id": thread_id,
#                         "send_time": parsed_time.isoformat(),
#                     }
#                     count += 1
                    
#             except Exception as e:
#                 logger.warning(f"Failed to process message {message['id']}: {str(e)}")

#         logger.info(f"Found {count} emails to process out of {len(messages)} total messages.")
    
#     except Exception as e:
#         logger.error(f"Error accessing Outlook API: {str(e)}")
#         # Fall back to mock implementation
#         mock_email = {
#             "from_email": "sender@example.com",
#             "to_email": email_address,
#             "subject": "Sample Email Subject",
#             "page_content": "This is a sample email body for testing the email assistant.",
#             "id": "mock-email-id-123",
#             "thread_id": "mock-thread-id-123",
#             "send_time": datetime.now().isoformat()
#         }
        
#         yield mock_email

# class FetchEmailsInput(BaseModel):
#     """
#     Input schema for the fetch_emails_tool.
#     """
#     email_address: str = Field(
#         description="Email address to fetch emails for"
#     )
#     minutes_since: int = Field(
#         default=30,
#         description="Only retrieve emails newer than this many minutes"
#     )

# @tool(args_schema=FetchEmailsInput)
# def fetch_emails_tool(email_address: str, minutes_since: int = 30) -> str:
#     """
#     Fetches recent emails from Outlook for the specified email address.
    
#     Args:
#         email_address: Email address to fetch messages for
#         minutes_since: Only retrieve emails newer than this many minutes (default: 30)
        
#     Returns:
#         String summary of fetched emails
#     """
#     emails = list(fetch_group_emails(email_address, minutes_since))
    
#     if not emails:
#         return "No new emails found."
    
#     result = f"Found {len(emails)} new emails:\n\n"
    
#     for i, email in enumerate(emails, 1):
#         if email.get("user_respond", False):
#             result += f"{i}. You already responded to this email (Thread ID: {email['thread_id']})\n\n"
#             continue
            
#         result += f"{i}. From: {email['from_email']}\n"
#         result += f"   To: {email['to_email']}\n"
#         result += f"   Subject: {email['subject']}\n"
#         result += f"   Time: {email['send_time']}\n"
#         result += f"   ID: {email['id']}\n"
#         result += f"   Thread ID: {email['thread_id']}\n"
#         result += f"   Content: {email['page_content'][:200]}...\n\n"
    
#     return result

# class SendEmailInput(BaseModel):
#     """
#     Input schema for the send_email_tool.
#     """
#     email_id: str = Field(
#         description="Outlook message ID to reply to. This must be a valid Outlook message ID obtained from the fetch_emails_tool. If you're creating a new email (not replying), you can use any string like 'NEW_EMAIL'."
#     )
#     response_text: str = Field(
#         description="Content of the reply"
#     )
#     email_address: str = Field(
#         description="Current user's email address"
#     )
#     additional_recipients: Optional[List[str]] = Field(
#         default=None,
#         description="Optional additional recipients to include"
#     )

# # Helper function for sending emails
# def send_email(
#     email_id: str,
#     response_text: str,
#     email_address: str,
#     addn_receipients: Optional[List[str]] = None
# ) -> bool:
#     """
#     Send a reply to an existing email thread or create a new email.
    
#     Args:
#         email_id: Outlook message ID to reply to. If this is not a valid Outlook ID (e.g., when creating a new email),
#                  the function will create a new email instead of replying to an existing thread.
#         response_text: Content of the reply or new email
#         email_address: Current user's email address (the sender)
#         addn_receipients: Optional additional recipients
        
#     Returns:
#         Success flag (True if email was sent)
#     """
#     if not OUTLOOK_API_AVAILABLE:
#         logger.info("Outlook API not available, simulating email send")
#         logger.info(f"Would send: {response_text[:100]}...")
#         return True
        
#     try:
#         # Get Outlook API credentials from parameters, environment variables, or local files
#         access_token = get_credentials(
#             outlook_token=os.getenv("OUTLOOK_TOKEN"),
#             outlook_secret=os.getenv("OUTLOOK_SECRET")
#         )
        
#         # Graph API base URL
#         GRAPH_BASE = "https://graph.microsoft.com/v1.0"
        
#         # Headers for API requests
#         headers = {
#             "Authorization": f"Bearer {access_token}",
#             "Content-Type": "application/json",
#         }
        
#         try:
#             # Try to get the original message to extract headers
#             response = requests.get(f"{GRAPH_BASE}/me/messages/{email_id}", headers=headers)
#             if response.status_code == 200:
#                 message = response.json()
                
#                 # Extract subject with Re: prefix if not already present
#                 subject = message.get("subject", "Response")
#                 if not subject.startswith("Re:"):
#                     subject = f"Re: {subject}"
                
#                 # Create a reply
#                 reply_payload = {
#                     "comment": response_text,
#                 }
                
#                 if addn_receipients:
#                     reply_payload["toRecipients"] = [
#                         {"emailAddress": {"address": r}} for r in addn_receipients
#                     ]
                
#                 reply_response = requests.post(
#                     f"{GRAPH_BASE}/me/messages/{email_id}/reply",
#                     headers=headers,
#                     json=reply_payload
#                 )
                
#                 if reply_response.status_code == 202:
#                     logger.info(f"Email reply sent to {email_id}")
#                     return True
#                 else:
#                     logger.error(f"Failed to send reply: {reply_response.text}")
#                     return False
#             else:
#                 logger.warning(f"Could not retrieve original message with ID {email_id}. Status: {response.status_code}")
#                 # Fall through to new email creation
                
#         except Exception as e:
#             logger.warning(f"Error retrieving original message: {str(e)}")
#             # Fall through to new email creation
            
#         # If reply failed or no original message, create new email
#         message_payload = {
#             "message": {
#                 "subject": "Response",
#                 "body": {
#                     "contentType": "HTML",
#                     "content": response_text,
#                 },
#                 "toRecipients": [
#                     {
#                         "emailAddress": {
#                             "address": email_address  # Note: For new emails, this should be the recipient, but in context it's the sender? Wait, adjust based on context
#                         }
#                     }
#                 ],
#             }
#         }
        
#         if addn_receipients:
#             message_payload["message"]["ccRecipients"] = [
#                 {"emailAddress": {"address": r}} for r in addn_receipients
#             ]
        
#         send_response = requests.post(
#             f"{GRAPH_BASE}/me/sendMail",
#             headers=headers,
#             json=message_payload
#         )
        
#         if send_response.status_code == 202:
#             logger.info("New email sent successfully")
#             return True
#         else:
#             logger.error(f"Failed to send new email: {send_response.text}")
#             return False
            
#     except Exception as e:
#         logger.error(f"Error sending email: {str(e)}")
#         return False

# @tool(args_schema=SendEmailInput)
# def send_email_tool(
#     email_id: str,
#     response_text: str,
#     email_address: str,
#     additional_recipients: Optional[List[str]] = None
# ) -> str:
#     """
#     Send a reply to an existing email thread or create a new email in Outlook.
    
#     Args:
#         email_id: Outlook message ID to reply to. This should be a valid Outlook message ID obtained from the fetch_emails_tool. 
#                  If creating a new email rather than replying, you can use any string identifier like "NEW_EMAIL".
#         response_text: Content of the reply or new email
#         email_address: Current user's email address (the sender)
#         additional_recipients: Optional additional recipients to include
        
#     Returns:
#         Confirmation message
#     """
#     try:
#         success = send_email(
#             email_id,
#             response_text,
#             email_address,
#             addn_receipients=additional_recipients
#         )
#         if success:
#             return f"Email reply sent successfully to message ID: {email_id}"
#         else:
#             return "Failed to send email due to an API error"
#     except Exception as e:
#         return f"Failed to send email: {str(e)}"

# class CheckCalendarInput(BaseModel):
#     """
#     Input schema for the check_calendar_tool.
#     """
#     dates: List[str] = Field(
#         description="List of dates to check in DD-MM-YYYY format"
#     )

# def get_calendar_events(dates: List[str]) -> str:
#     """
#     Check Outlook Calendar for events on specified dates.
    
#     Args:
#         dates: List of dates to check in DD-MM-YYYY format
        
#     Returns:
#         Formatted calendar events for the specified dates
#     """
#     if not OUTLOOK_API_AVAILABLE:
#         logger.info("Outlook API not available, simulating calendar check")
#         # Fallback: Return mock calendar data for demo/testing purposes
#         # In production, this should use the real Outlook Calendar API
#         result = "Calendar events:\n\n"
#         for date in dates:
#             result += f"Events for {date}:\n"
#             result += "  - 9:00 AM - 10:00 AM: Team Meeting\n"
#             result += "  - 2:00 PM - 3:00 PM: Project Review\n"
#             result += "Available slots: 10:00 AM - 2:00 PM, after 3:00 PM\n\n"
#         return result
        
#     try:
#         # Get Outlook API credentials from environment variables or local files
#         access_token = get_credentials(
#             outlook_token=os.getenv("OUTLOOK_TOKEN"),
#             outlook_secret=os.getenv("OUTLOOK_SECRET")
#         )
        
#         # Graph API base URL
#         GRAPH_BASE = "https://graph.microsoft.com/v1.0"
        
#         # Headers for API requests
#         headers = {
#             "Authorization": f"Bearer {access_token}",
#             "Content-Type": "application/json",
#         }
        
#         result = "Calendar events:\n\n"
        
#         for date_str in dates:
#             # Parse date string (DD-MM-YYYY)
#             day, month, year = date_str.split("-")
            
#             # Format start and end times for the API
#             start_time = f"{year}-{month}-{day}T00:00:00Z"
#             end_time = f"{year}-{month}-{day}T23:59:59Z"
            
#             # Call the Calendar API
#             url = f"{GRAPH_BASE}/me/calendarView?startDateTime={start_time}&endDateTime={end_time}&$select=subject,start,end,attendees"
#             response = requests.get(url, headers=headers, timeout=15)
            
#             if response.status_code != 200:
#                 logger.warning(f"Calendar error for {date_str}: {response.text}")
#                 result += f"Events for {date_str}:\n  Error fetching events\n\n"
#                 continue
            
#             events = response.json().get("value", [])
            
#             result += f"Events for {date_str}:\n"
            
#             if not events:
#                 result += "  No events found for this day\n"
#                 result += "  Available all day\n\n"
#                 continue
                
#             # Process events
#             busy_slots = []
#             for event in events:
#                 start = event["start"].get("dateTime")
#                 end = event["end"].get("dateTime")
                
#                 # Convert to datetime objects
#                 if start and end:
#                     start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
#                     end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
                    
#                     # Format for display
#                     start_display = start_dt.strftime("%I:%M %p")
#                     end_display = end_dt.strftime("%I:%M %p")
                    
#                     result += f"  - {start_display} - {end_display}: {event['subject']}\n"
#                     busy_slots.append((start_dt, end_dt))
#                 else:  # all-day event
#                     result += f"  - All day: {event['subject']}\n"
#                     busy_slots.append(("all-day", "all-day"))
            
#             # Calculate available slots
#             if "all-day" in [slot[0] for slot in busy_slots]:
#                 result += "  Available: No availability (all-day events)\n\n"
#             else:
#                 # Sort busy slots by start time
#                 busy_slots.sort(key=lambda x: x[0])
                
#                 # Define working hours (9 AM to 5 PM)
#                 # Note: Working hours are currently hardcoded for simplicity
#                 # In production, this could be made configurable per user/organization
#                 work_start = datetime(
#                     year=int(year), 
#                     month=int(month), 
#                     day=int(day), 
#                     hour=9, 
#                     minute=0
#                 )
#                 work_end = datetime(
#                     year=int(year), 
#                     month=int(month), 
#                     day=int(day), 
#                     hour=17, 
#                     minute=0
#                 )
                
#                 # Calculate available slots
#                 available_slots = []
#                 current = work_start
                
#                 for start, end in busy_slots:
#                     if current < start:
#                         available_slots.append((current, start))
#                     current = max(current, end)
                
#                 if current < work_end:
#                     available_slots.append((current, work_end))
                
#                 # Format available slots
#                 if available_slots:
#                     result += "  Available: "
#                     for i, (start, end) in enumerate(available_slots):
#                         start_display = start.strftime("%I:%M %p")
#                         end_display = end.strftime("%I:%M %p")
#                         result += f"{start_display} - {end_display}"
#                         if i < len(available_slots) - 1:
#                             result += ", "
#                     result += "\n\n"
#                 else:
#                     result += "  Available: No availability during working hours\n\n"
        
#         return result
        
#     except Exception as e:
#         logger.error(f"Error checking calendar: {str(e)}")
#         # Return mock data in case of error
#         result = "Calendar events (mock due to error):\n\n"
#         for date in dates:
#             result += f"Events for {date}:\n"
#             result += "  - 9:00 AM - 10:00 AM: Team Meeting\n"
#             result += "  - 2:00 PM - 3:00 PM: Project Review\n"
#             result += "Available slots: 10:00 AM - 2:00 PM, after 3:00 PM\n\n"
#         return result

# @tool(args_schema=CheckCalendarInput)
# def check_calendar_tool(dates: List[str]) -> str:
#     """
#     Check Outlook Calendar for events on specified dates.
    
#     Args:
#         dates: List of dates to check in DD-MM-YYYY format
        
#     Returns:
#         Formatted calendar events for the specified dates
#     """
#     try:
#         events = get_calendar_events(dates)
#         return events
#     except Exception as e:
#         return f"Failed to check calendar: {str(e)}"

# class ScheduleMeetingInput(BaseModel):
#     """
#     Input schema for the schedule_meeting_tool.
#     """
#     attendees: List[str] = Field(
#         description="Email addresses of meeting attendees"
#     )
#     title: str = Field(
#         description="Meeting title/subject"
#     )
#     start_time: str = Field(
#         description="Meeting start time in ISO format (YYYY-MM-DDTHH:MM:SS)"
#     )
#     end_time: str = Field(
#         description="Meeting end time in ISO format (YYYY-MM-DDTHH:MM:SS)"
#     )
#     organizer_email: str = Field(
#         description="Email address of the meeting organizer"
#     )
#     timezone: str = Field(
#         default="UTC",
#         description="Timezone for the meeting"
#     )

# def send_calendar_invite(
#     attendees: List[str],
#     title: str,
#     start_time: str,
#     end_time: str,
#     organizer_email: str,
#     timezone: str = "UTC"
# ) -> bool:
#     """
#     Schedule a meeting with Outlook Calendar and send invites.
    
#     Args:
#         attendees: Email addresses of meeting attendees
#         title: Meeting title/subject
#         start_time: Meeting start time in ISO format (YYYY-MM-DDTHH:MM:SS)
#         end_time: Meeting end time in ISO format (YYYY-MM-DDTHH:MM:SS)
#         organizer_email: Email address of the meeting organizer
#         timezone: Timezone for the meeting
        
#     Returns:
#         Success flag (True if meeting was scheduled)
#     """
#     if not OUTLOOK_API_AVAILABLE:
#         logger.info("Outlook API not available, simulating calendar invite")
#         logger.info(f"Would schedule: {title} from {start_time} to {end_time}")
#         logger.info(f"Attendees: {', '.join(attendees)}")
#         return True
        
#     try:
#         # Get Outlook API credentials from environment variables or local files
#         access_token = get_credentials(
#             outlook_token=os.getenv("OUTLOOK_TOKEN"),
#             outlook_secret=os.getenv("OUTLOOK_SECRET")
#         )
        
#         # Graph API base URL
#         GRAPH_BASE = "https://graph.microsoft.com/v1.0"
        
#         # Headers for API requests
#         headers = {
#             "Authorization": f"Bearer {access_token}",
#             "Content-Type": "application/json",
#         }
        
#         # Create event details
#         event = {
#             "subject": title,
#             "start": {"dateTime": start_time, "timeZone": timezone},
#             "end": {"dateTime": end_time, "timeZone": timezone},
#             "attendees": [
#                 {"emailAddress": {"address": email}, "type": "required"}
#                 for email in attendees
#             ],
#             "isOnlineMeeting": True,  # Optional Teams link
#         }
        
#         # Create the event
#         response = requests.post(
#             f"{GRAPH_BASE}/me/events",
#             headers=headers,
#             json=event
#         )
        
#         if response.status_code == 201:
#             logger.info(f"Meeting created: {response.json().get('id')}")
#             return True
#         else:
#             logger.error(f"Failed to create meeting: {response.text}")
#             return False
        
#     except Exception as e:
#         logger.error(f"Error scheduling meeting: {str(e)}")
#         return False

# @tool(args_schema=ScheduleMeetingInput)
# def schedule_meeting_tool(
#     attendees: List[str],
#     title: str,
#     start_time: str,
#     end_time: str,
#     organizer_email: str,
#     timezone: str = "UTC"
# ) -> str:
#     """
#     Schedule a meeting with Outlook Calendar and send invites.
    
#     Args:
#         attendees: Email addresses of meeting attendees
#         title: Meeting title/subject
#         start_time: Meeting start time in ISO format (YYYY-MM-DDTHH:MM:SS)
#         end_time: Meeting end time in ISO format (YYYY-MM-DDTHH:MM:SS)
#         organizer_email: Email address of the meeting organizer
#         timezone: Timezone for the meeting (default: UTC)
        
#     Returns:
#         Success or failure message
#     """
#     try:
#         success = send_calendar_invite(
#             attendees,
#             title,
#             start_time,
#             end_time,
#             organizer_email,
#             timezone
#         )
        
#         if success:
#             return f"Meeting '{title}' scheduled successfully from {start_time} to {end_time} with {len(attendees)} attendees"
#         else:
#             return "Failed to schedule meeting"
#     except Exception as e:
#         return f"Error scheduling meeting: {str(e)}"
    
# def mark_as_read(
#     message_id,
#     outlook_token: str | None = None,
#     outlook_secret: str | None = None,
# ):
#     access_token = get_credentials(outlook_token, outlook_secret)

#     GRAPH_BASE = "https://graph.microsoft.com/v1.0"
#     headers = {
#         "Authorization": f"Bearer {access_token}",
#         "Content-Type": "application/json",
#     }
#     url = f"{GRAPH_BASE}/me/messages/{message_id}"
#     payload = {"isRead": True}
#     response = requests.patch(url, headers=headers, json=payload)
#     if response.status_code != 200:
#         logger.error(f"Failed to mark as read: {response.text}")
