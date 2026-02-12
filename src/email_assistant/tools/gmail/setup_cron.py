#!/usr/bin/env python
# src/email_assistant/tools/gmail/setup_cron.py
"""LangGraph Cron Job Setup: Automated Email Ingestion Scheduler.

This script sets up a scheduled cron job in LangGraph that periodically runs the email
ingestion graph to automatically process new emails without manual intervention.

WORKFLOW DIAGRAM:
═════════════════════════════════════════════════════════════════════════════
                    Automated Email Ingestion Cron Job
                        
    ┌──────────────────────────────────────────────────────────────┐
    │  1. CONFIGURE CRON PARAMETERS                                │
    │  ─────────────────────────────────────────────────────────   │
    │  • Email address to monitor                                  │
    │  • Time window (minutes_since) for email filtering           │
    │  • Cron schedule expression (how often to run)               │
    │  • LangGraph deployment details                              │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  2. CONNECT TO LANGGRAPH SERVER                              │
    │  ─────────────────────────────────────────────────────────   │
    │  • Initialize LangGraph client                               │
    │  • Connect to specified deployment URL                       │
    │  • Prepare for cron registration                             │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  3. REGISTER CRON JOB                                        │
    │  ─────────────────────────────────────────────────────────   │
    │  • Create cron job in LangGraph                              │
    │  • Set schedule (e.g., "*/10 * * * *" = every 10 minutes)   │
    │  • Register input parameters                                 │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
    ┌──────────────────────────────────────────────────────────────┐
    │  4. AUTOMATIC EXECUTION                                      │
    │  ─────────────────────────────────────────────────────────   │
    │  • LangGraph triggers job on schedule                        │
    │  • Fetches emails from specified time window                 │
    │  • Processes through configured agent graph                  │
    │  • Repeats automatically without manual intervention         │
    └─────────────────────────┬──────────────────────────────────┘
                              │
                              ▼
                 ✓ Continuous Automated Processing!

═════════════════════════════════════════════════════════════════════════════

PURPOSE & USE CASES:
────────────────────
1. **Continuous Monitoring**: Automatically check for new emails at regular intervals
2. **Background Processing**: Run email processing without user interaction
3. **Production Deployment**: Set up autonomous email handling in deployed systems
4. **Time-based Automation**: Process emails on a schedule (every 10 min, hourly, etc.)

USAGE EXAMPLES:
───────────────
# Schedule email processing every 10 minutes
python setup_cron.py \
  --email user@gmail.com \
  --url http://localhost:2024

# Process emails hourly
python setup_cron.py \
  --email user@gmail.com \
  --url http://localhost:2024 \
  --schedule "0 * * * *"

# Process emails every 5 minutes, include already-read emails
python setup_cron.py \
  --email user@gmail.com \
  --url http://localhost:2024 \
  --schedule "*/5 * * * *" \
  --include-read

# Process emails from last 24 hours every 6 hours
python setup_cron.py \
  --email user@gmail.com \
  --url http://localhost:2024 \
  --schedule "0 */6 * * *" \
  --minutes-since 1440

CRON SCHEDULE EXPRESSIONS:
──────────────────────────
Standard cron format: minute hour day month weekday

Examples:
- "*/10 * * * *"      → Every 10 minutes
- "*/5 * * * *"       → Every 5 minutes
- "0 * * * *"         → Every hour (at :00)
- "0 */6 * * *"       → Every 6 hours
- "0 0 * * *"         → Daily at midnight
- "0 9 * * 1-5"       → Weekdays at 9 AM

KEY CONCEPTS:
──────────────
1. **Non-blocking**: Once created, cron runs independently in LangGraph
2. **Persistent**: Cron job continues until explicitly deleted
3. **Scalable**: Multiple cron jobs can run for different email addresses
4. **Recoverable**: LangGraph persists cron configuration

REQUIREMENTS:
──────────────
- LangGraph server running and accessible at provided URL
- Email address already set up with Gmail API credentials
- Correct permissions in LangGraph deployment

COMMAND-LINE OPTIONS:
─────────────────────
- --email: Email address to monitor (REQUIRED)
- --url: LangGraph server URL (REQUIRED)
- --minutes-since: Email time window in minutes (default: 60)
- --schedule: Cron expression (default: every 10 minutes)
- --graph-name: LangGraph name to use (default: email_assistant_hitl_memory_gmail)
- --include-read: Whether to process already-read emails (flag, default: False)
"""

import argparse
import asyncio
from typing import Optional
from langgraph_sdk import get_client
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# ════════════════════════════════════════════════════════════════════════════
# CRON JOB SETUP AND REGISTRATION
# ════════════════════════════════════════════════════════════════════════════

async def main(
    email: str,
    url: Optional[str] = None,
    minutes_since: int = 60,
    schedule: str = "*/10 * * * *",
    graph_name: str = "email_assistant_hitl_memory_gmail",
    include_read: bool = False,
):
    """Set up a cron job for automated email ingestion in LangGraph.
    
    This function creates a scheduled cron job that will automatically:
    1. Run on the specified schedule (e.g., every 10 minutes)
    2. Fetch emails within the time window (minutes_since)
    3. Process them through the configured LangGraph agent
    4. Continue executing indefinitely until manually stopped
    
    The cron job configuration persists in LangGraph and survives restarts.
    
    Args:
        email: Email address to monitor for incoming messages
        url: URL of the LangGraph server
            Example: "http://127.0.0.1:2024" for local development
        minutes_since: Time window in minutes for email filtering
                      (default: 60 = process emails from last hour)
        schedule: Cron schedule expression
                 Format: "minute hour day month weekday"
                 Examples:
                   - "*/10 * * * *" = every 10 minutes
                   - "0 * * * *" = every hour
                   - "0 0 * * *" = daily at midnight
        graph_name: Name of the LangGraph to use for processing
                   (default: email_assistant_hitl_memory_gmail)
        include_read: Whether to include already-read emails
                     (default: False = only unread emails)
    
    Returns:
        Cron object: Contains the registered cron job details
        
    Raises:
        Exception: If connection to LangGraph fails or cron creation fails
    """
    # ════════════════════════════════════════════════════════════════
    # STEP 1: Connect to LangGraph Server
    # ════════════════════════════════════════════════════════════════
    
    # Create client connection to LangGraph
    # This client will be used to register the cron job
    if url is None:
        # Default to local development server
        client = get_client(url="http://127.0.0.1:2024")
    else:
        # Use the provided URL (for cloud deployments or non-default ports)
        client = get_client(url=url)
    
    # ════════════════════════════════════════════════════════════════
    # STEP 2: Configure Cron Job Input Parameters
    # ════════════════════════════════════════════════════════════════
    
    # Create the input configuration that will be passed to each cron run
    # These parameters tell the email ingestion graph what to do
    cron_input = {
        "email": email,                              # Which email to monitor
        "minutes_since": minutes_since,              # Email time window
        "graph_name": graph_name,                    # Which graph to use
        "url": url if url else "http://127.0.0.1:2024",  # LangGraph URL
        "include_read": include_read,                # Include read emails?
        "rerun": False,                              # Don't reprocess old emails
        "early": False,                              # Process all emails (not just first)
        "skip_filters": False                        # Use normal filtering
    }
    
    # ════════════════════════════════════════════════════════════════
    # STEP 3: Register Cron Job with LangGraph
    # ════════════════════════════════════════════════════════════════
    
    # Register the cron job in LangGraph
    # This tells LangGraph to automatically trigger the "cron" graph
    # on the specified schedule with the provided input parameters
    cron = await client.crons.create(
        "cron",              # The graph name for the cron (fixed name in LangGraph)
        schedule=schedule,   # When to run (cron expression: minute hour day month weekday)
        input=cron_input     # Input parameters for each cron execution
    )
    
    # ════════════════════════════════════════════════════════════════
    # STEP 4: Display Cron Job Configuration
    # ════════════════════════════════════════════════════════════════
    
    # Print confirmation and configuration details
    print(f"✓ Cron job created successfully with schedule: {schedule}")
    print(f"  Email ingestion will run for: {email}")
    print(f"  Processing emails from the past {minutes_since} minutes")
    print(f"  Using graph: {graph_name}")
    print(f"  LangGraph URL: {url if url else 'http://127.0.0.1:2024'}")
    if include_read:
        print(f"  Including already-read emails: Yes")
    
    return cron

# ════════════════════════════════════════════════════════════════════════════
# COMMAND-LINE ARGUMENT PARSING & ENTRY POINT
# ════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    # Parse command-line arguments to customize cron job setup
    parser = argparse.ArgumentParser(
        description="Set up a cron job for automated email ingestion in LangGraph"
    )
    
    parser.add_argument(
        "--email",
        type=str,
        required=True,
        help="Email address to fetch messages for",
    )
    parser.add_argument(
        "--url",
        type=str,
        required=True,
        help="URL to the LangGraph server (e.g., http://localhost:2024)",
    )
    parser.add_argument(
        "--minutes-since",
        type=int,
        default=60,
        help="Only process emails that are less than this many minutes old (default: 60)",
    )
    parser.add_argument(
        "--schedule",
        type=str,
        default="*/10 * * * *",
        help="Cron schedule expression (default: every 10 minutes). Format: 'minute hour day month weekday'",
    )
    parser.add_argument(
        "--graph-name",
        type=str,
        default="email_assistant_hitl_memory_gmail",
        help="Name of the LangGraph to use for processing emails",
    )
    parser.add_argument(
        "--include-read",
        action="store_true",
        help="Include emails that have already been read",
    )
    
    # Parse the provided arguments
    args = parser.parse_args()
    
    # Run the async main function with the parsed arguments
    # asyncio.run() handles the async event loop setup and cleanup
    asyncio.run(
        main(
            email=args.email,
            url=args.url,
            minutes_since=args.minutes_since,
            schedule=args.schedule,
            graph_name=args.graph_name,
            include_read=args.include_read,
        )
    )