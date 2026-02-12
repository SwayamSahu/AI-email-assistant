#!/usr/bin/env python
# src/email_assistant/tools/gmail/run_ingest.py
"""Email Ingestion Script: Fetch Emails from Gmail and Process via LangGraph.

This script bridges Gmail and the LangGraph agent system. It provides a complete pipeline
for automatically fetching emails and feeding them into the LangGraph agent for processing.

WORKFLOW DIAGRAM:
═════════════════════════════════════════════════════════════════════════════
                        Gmail Email Ingestion Pipeline
                        
    ┌──────────────────────────────────────────────────────────────┐
    │  1. LOAD GMAIL CREDENTIALS                                   │
    │  ─────────────────────────────────────────────────────────   │
    │  • Load from GMAIL_TOKEN environment variable                │
    │  • Or load from .secrets/token.json file                     │
    │  • Create Google OAuth2 Credentials object                   │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  2. BUILD GMAIL SERVICE                                      │
    │  ─────────────────────────────────────────────────────────   │
    │  • Create Gmail API v1 service object                        │
    │  • Ready to query Gmail                                      │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  3. CONSTRUCT SEARCH QUERY                                   │
    │  ─────────────────────────────────────────────────────────   │
    │  • Search for emails to/from specified address               │
    │  • Filter by time (minutes_since)                            │
    │  • Filter to unread emails (unless --include-read)           │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  4. FETCH EMAILS FROM GMAIL                                  │
    │  ─────────────────────────────────────────────────────────   │
    │  • Execute Gmail search query                                │
    │  • Retrieve matching message IDs                             │
    │  • Get full message details for each email                   │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  5. EXTRACT EMAIL DATA                                       │
    │  ─────────────────────────────────────────────────────────   │
    │  • Parse email headers (from, to, subject, date)             │
    │  • Extract email body (handle multipart/base64)              │
    │  • Collect into standardized email data object               │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  6. INGEST TO LANGGRAPH                                      │
    │  ─────────────────────────────────────────────────────────   │
    │  • Convert Gmail thread ID to LangGraph thread ID            │
    │  • Create/retrieve thread in LangGraph                       │
    │  • Clean up previous runs on existing threads                │
    │  • Create new run with email input                           │
    │  • Agent processes email and generates response              │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
                        ✓ Email Processed!

═════════════════════════════════════════════════════════════════════════════

USAGE EXAMPLE:
──────────────
# Fetch recent unread emails (last 2 hours by default)
python run_ingest.py --email user@gmail.com

# Fetch emails from last 24 hours and process them
python run_ingest.py --email user@gmail.com --minutes-since 1440

# Include already-read emails
python run_ingest.py --email user@gmail.com --include-read

# Test with just one email
python run_ingest.py --email user@gmail.com --early

# Reprocess even if already handled
python run_ingest.py --email user@gmail.com --rerun

# Use different LangGraph deployment
python run_ingest.py --email user@gmail.com --url http://localhost:3000

KEY FEATURES:
──────────────
1. **Flexible Credential Loading**
   - Environment variable: GMAIL_TOKEN
   - Local file: .secrets/token.json
   - Supports both JSON formats

2. **Email Filtering**
   - Time-based: --minutes-since (default: 120 minutes)
   - Read status: --include-read flag
   - Sender/recipient: to/from filters

3. **LangGraph Integration**
   - Converts Gmail thread IDs to consistent UUIDs
   - Manages thread lifecycle (create/retrieve)
   - Cleans up previous runs
   - Passes email data as workflow input

4. **Error Handling**
   - Graceful credential loading fallbacks
   - Detailed logging for debugging
   - Handles missing threads/runs

ENVIRONMENT VARIABLES:
──────────────────────
- GMAIL_TOKEN: JSON string containing Gmail API token data
- Or provide token via .secrets/token.json file

DEPENDENCIES:
──────────────
- google-auth-oauthlib: Gmail OAuth2 authentication
- googleapiclient: Gmail API client
- langgraph-sdk: LangGraph client for ingestion
- python-dotenv: Load environment variables
"""

import base64
import json
import uuid
import hashlib
import asyncio
import argparse
import os
from pathlib import Path
from datetime import datetime
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from langgraph_sdk import get_client
from dotenv import load_dotenv

load_dotenv()

# Setup paths
_ROOT = Path(__file__).parent.absolute()
_SECRETS_DIR = _ROOT / ".secrets"
TOKEN_PATH = _SECRETS_DIR / "token.json"

# ════════════════════════════════════════════════════════════════════════════
# EMAIL CONTENT EXTRACTION FUNCTIONS
# ════════════════════════════════════════════════════════════════════════════

def extract_message_part(payload):
    """Extract content from a Gmail message part.
    
    Gmail messages can have complex nested structures with multiple content types.
    This function intelligently extracts the main text content:
    
    Priority:
    1. text/plain (preferred for readability)
    2. text/html (if no plain text available)
    3. Recursively check nested multipart structures
    4. Direct body data (for simple messages)
    
    The function handles:
    - Base64 decoding of email content
    - Multipart messages with multiple content sections
    - Nested part structures (attachments, alternative versions)
    - Skipping non-text content like images, PDFs, etc.
    
    Args:
        payload: Message payload dict from Gmail API
        
    Returns:
        str: Extracted and decoded email content, empty string if no content found
    """
    # If this is multipart, process with preference for text/plain
    if payload.get("parts"):
        # First try to find text/plain part (most readable)
        for part in payload["parts"]:
            mime_type = part.get("mimeType", "")
            if mime_type == "text/plain" and part.get("body", {}).get("data"):
                data = part["body"]["data"]
                return base64.urlsafe_b64decode(data).decode("utf-8")
                
        # If no text/plain found, try text/html (still readable)
        for part in payload["parts"]:
            mime_type = part.get("mimeType", "")
            if mime_type == "text/html" and part.get("body", {}).get("data"):
                data = part["body"]["data"]
                return base64.urlsafe_b64decode(data).decode("utf-8")
                
        # If we still haven't found content, recursively check for nested parts
        for part in payload["parts"]:
            content = extract_message_part(part)
            if content:
                return content
    
    # Not multipart, try to get content directly
    if payload.get("body", {}).get("data"):
        data = payload["body"]["data"]
        return base64.urlsafe_b64decode(data).decode("utf-8")

    return ""

def load_gmail_credentials():
    """Load Gmail credentials from environment variables or local file.
    
    This function implements a flexible credential loading strategy to support
    different deployment environments:
    
    1. **Local Development**: Reads from .secrets/token.json file
    2. **Cloud Deployment**: Reads from GMAIL_TOKEN environment variable
    3. **Fallback Chain**: Tries environment variable first, then local file
    
    The credential file/variable should contain JSON with OAuth2 token data:
    {
        "token": "...",
        "refresh_token": "...",
        "token_uri": "https://oauth2.googleapis.com/token",
        "client_id": "...",
        "client_secret": "...",
        "scopes": ["https://www.googleapis.com/auth/gmail.modify"]
    }
    
    Returns:
        google.oauth2.credentials.Credentials: Valid credentials object for Gmail API
        or None if credentials can't be loaded from any source
    """
    token_data = None
    
    # 1. Try environment variable first (preferred for cloud deployments)
    env_token = os.getenv("GMAIL_TOKEN")
    if env_token:
        try:
            token_data = json.loads(env_token)
            print("Using GMAIL_TOKEN environment variable")
        except Exception as e:
            print(f"Could not parse GMAIL_TOKEN environment variable: {str(e)}")
    
    # 2. Try local file as fallback (preferred for local development)
    if token_data is None:
        if TOKEN_PATH.exists():
            try:
                with open(TOKEN_PATH, "r") as f:
                    token_data = json.load(f)
                print(f"Using token from {TOKEN_PATH}")
            except Exception as e:
                print(f"Could not load token from {TOKEN_PATH}: {str(e)}")
        else:
            print(f"Token file not found at {TOKEN_PATH}")
    
    # If we couldn't get token data from any source, return None
    if token_data is None:
        print("Could not find valid token data in any location")
        return None
    
    try:
        # Create credentials object from the loaded token data
        # This object will be used for all Gmail API calls
        credentials = Credentials(
            token=token_data.get("token"),
            refresh_token=token_data.get("refresh_token"),
            token_uri=token_data.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=token_data.get("client_id"),
            client_secret=token_data.get("client_secret"),
            scopes=token_data.get("scopes", ["https://www.googleapis.com/auth/gmail.modify"])
        )
        return credentials
    except Exception as e:
        print(f"Error creating credentials object: {str(e)}")
        return None

def extract_email_data(message):
    """Extract key information from a Gmail message into standardized format.
    
    This function processes a raw Gmail message and extracts all relevant data
    needed for the LangGraph email assistant to process the email. It standardizes
    the data into a consistent format regardless of email structure.
    
    Extraction steps:
    1. Parse all headers to find: Subject, From, To, Date
    2. Extract email body using extract_message_part() helper
    3. Collect metadata: Gmail message ID, thread ID
    4. Return standardized EmailData dictionary
    
    Args:
        message: Full Gmail message object from Gmail API
                Keys: 'id', 'threadId', 'payload' (with headers and body)
        
    Returns:
        dict: Standardized email data with keys:
            - from_email: Sender email address and name
            - to_email: Recipient email address
            - subject: Email subject line
            - page_content: Email body (extracted and decoded)
            - id: Gmail message ID (for tracking)
            - thread_id: Gmail thread ID (groups related emails)
            - send_time: Email send timestamp (RFC 2822 format)
    """
    headers = message['payload']['headers']
    
    # Extract key headers from the message
    # Headers are stored as list of dicts: [{"name": "Subject", "value": "..."}, ...]
    subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
    from_email = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown Sender')
    to_email = next((h['value'] for h in headers if h['name'] == 'To'), 'Unknown Recipient')
    date = next((h['value'] for h in headers if h['name'] == 'Date'), 'Unknown Date')
    
    # Extract message content using the content extraction helper
    content = extract_message_part(message['payload'])
    
    # Create standardized email data object for LangGraph consumption
    email_data = {
        "from_email": from_email,
        "to_email": to_email,
        "subject": subject,
        "page_content": content,
        "id": message['id'],
        "thread_id": message['threadId'],
        "send_time": date
    }
    
    return email_data

# ════════════════════════════════════════════════════════════════════════════
# LANGGRAPH INGESTION FUNCTIONS
# ════════════════════════════════════════════════════════════════════════════

async def ingest_email_to_langgraph(email_data, graph_name, url="http://127.0.0.1:2024"):
    """Ingest an email to LangGraph for agent processing.
    
    This function takes extracted email data and feeds it into a running LangGraph
    deployment. It handles:
    1. Thread management (create new or retrieve existing)
    2. Run cleanup (delete previous runs to avoid state accumulation)
    3. Email submission to the graph workflow
    
    The function converts Gmail thread IDs (which can be very large numbers) into
    consistent UUIDs for the LangGraph system, ensuring thread continuity.
    
    Args:
        email_data: Dictionary containing extracted email information
                   Required keys: from_email, to_email, subject, page_content, id, thread_id
        graph_name: Name of the LangGraph deployment to use
                   Example: "email_assistant_hitl_memory_gmail"
        url: URL of the LangGraph deployment
            Default: http://127.0.0.1:2024 (local development)
    
    Returns:
        tuple: (thread_id, run) containing:
            - thread_id: UUID string for the LangGraph thread
            - run: Run object with execution details
    """
    # Connect to LangGraph server
    client = get_client(url=url)
    
    # Create a consistent UUID for the thread
    # This ensures the same Gmail thread always maps to the same LangGraph thread
    # Uses MD5 hash to convert Gmail's large thread IDs to UUID format
    raw_thread_id = email_data["thread_id"]
    thread_id = str(
        uuid.UUID(hex=hashlib.md5(raw_thread_id.encode("UTF-8")).hexdigest())
    )
    print(f"Gmail thread ID: {raw_thread_id} → LangGraph thread ID: {thread_id}")
    
    thread_exists = False
    try:
        # Try to get existing thread info
        # If the thread already exists in LangGraph, we retrieve it
        thread_info = await client.threads.get(thread_id)
        thread_exists = True
        print(f"Found existing thread: {thread_id}")
    except Exception as e:
        # If thread doesn't exist, create it
        # This happens on the first email for a new Gmail thread
        print(f"Creating new thread: {thread_id}")
        thread_info = await client.threads.create(thread_id=thread_id)
    
    # If thread exists, clean up previous runs to avoid state accumulation
    if thread_exists:
        try:
            # List all runs for this thread
            # Each run represents one execution of the workflow
            runs = await client.runs.list(thread_id)
            
            # Delete all previous runs to avoid state accumulation
            # This ensures fresh processing without old state interference
            for run_info in runs:
                run_id = run_info.id
                print(f"Deleting previous run {run_id} from thread {thread_id}")
                try:
                    await client.runs.delete(thread_id, run_id)
                except Exception as e:
                    print(f"Failed to delete run {run_id}: {str(e)}")
        except Exception as e:
            print(f"Error listing/deleting runs: {str(e)}")
    
    # Update thread metadata with current email ID for tracking
    await client.threads.update(thread_id, metadata={"email_id": email_data["id"]})
    
    # Create a fresh run for this email
    # The run executes the LangGraph workflow with the email as input
    print(f"Creating run for thread {thread_id} with graph {graph_name}")
    
    run = await client.runs.create(
        thread_id,
        graph_name,
        # Transform email data into the format expected by the workflow
        input={"email_input": {
            "from": email_data["from_email"],
            "to": email_data["to_email"],
            "subject": email_data["subject"],
            "body": email_data["page_content"],
            "id": email_data["id"]
        }},
        # Use rollback strategy if anything fails
        multitask_strategy="rollback",
    )
    
    print(f"Run created successfully with thread ID: {thread_id}")
    
    return thread_id, run

# ════════════════════════════════════════════════════════════════════════════
# MAIN EMAIL FETCHING AND PROCESSING WORKFLOW
# ════════════════════════════════════════════════════════════════════════════

async def fetch_and_process_emails(args):
    """Fetch emails from Gmail and process them through LangGraph.
    
    This is the main orchestration function that:
    1. Loads Gmail credentials
    2. Builds Gmail service connection
    3. Constructs search query based on arguments
    4. Fetches matching emails
    5. Extracts data from each email
    6. Submits each to LangGraph for processing
    
    The function respects all command-line filters:
    - Time filter (--minutes-since): Only emails from last N minutes
    - Read status (--include-read): Whether to process already-read emails
    - Early stop (--early): Stop after first email (useful for testing)
    - Rerun (--rerun): Reprocess even if already handled
    
    Args:
        args: Parsed command-line arguments with:
            - email: Target email address for filtering
            - minutes_since: Time window in minutes
            - include_read: Include already-read emails flag
            - graph_name: LangGraph deployment name
            - url: LangGraph server URL
            - early: Stop after processing one email
            - rerun: Reprocess already-processed emails
            
    Returns:
        int: Exit code (0 for success, 1 for failure)
    """
    # Load Gmail credentials from environment or local file
    credentials = load_gmail_credentials()
    if not credentials:
        print("Failed to load Gmail credentials")
        return 1
    
    # Build Gmail API service object for making API calls    
    service = build("gmail", "v1", credentials=credentials)
    
    # Track how many emails we successfully process
    processed_count = 0
    
    try:
        # ════════════════════════════════════════════════════════════
        # STEP 1: Build Gmail Search Query
        # ════════════════════════════════════════════════════════════
        
        email_address = args.email
        
        # Construct Gmail search query
        # Gmail uses special query syntax for email searching
        query = f"to:{email_address} OR from:{email_address}"
        
        # Add time constraint if specified
        if args.minutes_since > 0:
            # Calculate Unix timestamp for the cutoff time
            from datetime import timedelta
            after = int((datetime.now() - timedelta(minutes=args.minutes_since)).timestamp())
            query += f" after:{after}"
            
        # Only include unread emails unless --include-read is specified
        # This helps focus on new messages that need responses
        if not args.include_read:
            query += " is:unread"
            
        print(f"Gmail search query: {query}")
        
        # ════════════════════════════════════════════════════════════
        # STEP 2: Execute Search and Get Matching Emails
        # ════════════════════════════════════════════════════════════
        
        # Execute the search query against Gmail
        results = service.users().messages().list(userId="me", q=query).execute()
        messages = results.get("messages", [])
        
        if not messages:
            print("No emails found matching the criteria")
            return 0
            
        print(f"Found {len(messages)} emails")
        
        # ════════════════════════════════════════════════════════════
        # STEP 3: Process Each Email
        # ════════════════════════════════════════════════════════════
        
        # Process each email found by the search
        for i, message_info in enumerate(messages):
            # Stop early if requested (useful for testing)
            if args.early and i > 0:
                print(f"Early stop after processing {i} emails")
                break
                
            # Check if we should reprocess this email
            if not args.rerun:
                # TODO: Add check for already processed emails
                # This would track which emails have been processed
                pass
                
            # Get the full message (headers + body)
            # message_info only contains ID, we need full details
            message = service.users().messages().get(userId="me", id=message_info["id"]).execute()
            
            # Extract email data into standardized format
            email_data = extract_email_data(message)
            
            print(f"\nProcessing email {i+1}/{len(messages)}:")
            print(f"From: {email_data['from_email']}")
            print(f"Subject: {email_data['subject']}")
            
            # Send email to LangGraph for agent processing
            thread_id, run = await ingest_email_to_langgraph(
                email_data, 
                args.graph_name,
                url=args.url
            )
            
            processed_count += 1
            
        print(f"\nProcessed {processed_count} emails successfully")
        return 0
        
    except Exception as e:
        print(f"Error processing emails: {str(e)}")
        return 1

def parse_args():
    """Parse command line arguments for the ingestion script.
    
    This function defines all available command-line options for controlling
    the email ingestion behavior. Users can customize:
    - Which emails to fetch (time range, read status)
    - Which LangGraph deployment to use
    - Testing/debugging options (early stop, rerun)
    
    Returns:
        argparse.Namespace: Parsed arguments object with attributes for each flag
    """
    parser = argparse.ArgumentParser(description="Simple Gmail ingestion for LangGraph with reliable tracing")
    
    parser.add_argument(
        "--email", 
        type=str, 
        required=True,
        help="Email address to fetch messages for"
    )
    parser.add_argument(
        "--minutes-since", 
        type=int, 
        default=120,
        help="Only retrieve emails newer than this many minutes"
    )
    parser.add_argument(
        "--graph-name", 
        type=str, 
        default="email_assistant_hitl_memory_gmail",
        help="Name of the LangGraph to use"
    )
    parser.add_argument(
        "--url", 
        type=str, 
        default="http://127.0.0.1:2024",
        help="URL of the LangGraph deployment"
    )
    parser.add_argument(
        "--early", 
        action="store_true",
        help="Early stop after processing one email"
    )
    parser.add_argument(
        "--include-read",
        action="store_true",
        help="Include emails that have already been read"
    )
    parser.add_argument(
        "--rerun", 
        action="store_true",
        help="Process the same emails again even if already processed"
    )
    parser.add_argument(
        "--skip-filters",
        action="store_true",
        help="Skip filtering of emails"
    )
    return parser.parse_args()

# ════════════════════════════════════════════════════════════════════════════
# SCRIPT ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Get and parse command line arguments
    # This allows users to customize behavior via CLI flags
    args = parse_args()
    
    # Run the main async email fetching and processing workflow
    # asyncio.run() handles the async event loop setup and cleanup
    exit(asyncio.run(fetch_and_process_emails(args)))