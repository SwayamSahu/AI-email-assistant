# src/email_assistant/cron.py
"""Cron job scheduler for automated email ingestion and processing.

This module defines a scheduled job that automatically fetches and processes emails at regular intervals.
It uses LangGraph to create a workflow that can be executed as a cron task, integrating with the Gmail API
to continuously monitor and process incoming emails through the email assistant agent.
"""

import os
import sys
import asyncio
from typing import Dict, Any, TypedDict
from dataclasses import dataclass, field
from langgraph.graph import StateGraph, START, END
from email_assistant.tools.gmail.run_ingest import fetch_and_process_emails


@dataclass(kw_only=True)
class JobKickoff:
    """
    State container for email ingestion cron job parameters.
    
    This dataclass holds all the configuration settings needed to run the email ingestion job.
    Each field represents a different parameter that controls how emails are fetched and processed.
    
    Attributes:
        email: The Gmail address to fetch emails from
        minutes_since: How many minutes back to look for emails (default: 60 minutes)
        graph_name: The name of the LangGraph agent to use for processing (default: email_assistant_hitl_memory_gmail)
        url: The base URL where the agent API is running (default: http://127.0.0.1:2024)
        include_read: Whether to include already-read emails in processing (default: False)
        rerun: Whether to rerun processing on previously processed emails (default: False)
        early: Flag for early termination or processing mode (default: False)
        skip_filters: Whether to skip email filtering rules (default: False)
    """
    email: str
    minutes_since: int = 60
    graph_name: str = "email_assistant_hitl_memory_gmail"
    url: str = "http://127.0.0.1:2024"
    include_read: bool = False
    rerun: bool = False
    early: bool = False
    skip_filters: bool = False


async def main(state: JobKickoff):
    """
    Main coroutine that orchestrates the email ingestion workflow.
    
    This async function is the entry point for the cron job. It:
    1. Prints job configuration details
    2. Converts the JobKickoff state object to an Args object
    3. Calls the fetch_and_process_emails function to ingest and process emails
    4. Returns the result status
    
    Args:
        state: A JobKickoff instance containing all the job configuration parameters
    
    Returns:
        A dictionary with:
        - "status": Either "success" or "error" based on the exit code
        - "exit_code": The exit code from the ingestion process (0 = success)
        - "error": Error message if something went wrong
    """
    # Log the job startup with key configuration details
    print(f"Kicking off job to fetch emails from the past {state.minutes_since} minutes")
    print(f"Email: {state.email}")
    print(f"URL: {state.url}")
    print(f"Graph name: {state.graph_name}")
    
    try:
        # Helper class to dynamically create an arguments object
        # This converts the JobKickoff dataclass into a simple object with attributes
        # (the fetch_and_process_emails function expects an args object with these attributes)
        class Args:
            def __init__(self, **kwargs):
                # Set each keyword argument as an attribute on the object
                for key, value in kwargs.items():
                    setattr(self, key, value)
                print(f"Created Args with attributes: {dir(self)}")
        
        # Create the Args object with all the job parameters from the state
        args = Args(
            email=state.email,
            minutes_since=state.minutes_since,
            graph_name=state.graph_name,
            url=state.url,
            include_read=state.include_read,
            rerun=state.rerun,
            early=state.early,
            skip_filters=state.skip_filters
        )
        
        # Verify that critical parameters were set correctly (useful for debugging)
        print(f"Args email: {args.email}")
        print(f"Args url: {args.url}")
        
        # Call the Gmail ingestion function asynchronously
        print("Starting fetch_and_process_emails...")
        result = await fetch_and_process_emails(args)
        print(f"fetch_and_process_emails returned: {result}")
        
        # Return success or error status based on the exit code (0 = success, non-zero = error)
        return {"status": "success" if result == 0 else "error", "exit_code": result}
    except Exception as e:
        # Catch any unexpected errors and return them in the status
        import traceback
        print(f"Error in cron job: {str(e)}")
        print(traceback.format_exc())
        return {"status": "error", "error": str(e)}

# ============================================================================
# LangGraph Workflow Setup
# ============================================================================
# Below we build a LangGraph state machine that will execute the email 
# ingestion job. This is a simple linear workflow with one node.

# Create a new graph with JobKickoff as the state type
# (StateGraph manages state transitions between nodes)
graph = StateGraph(JobKickoff)

# Add the main async function as a node in the graph
# This node will be executed when the workflow runs
graph.add_node("ingest_emails", main)

# Set the entry point - tells the graph where to start execution
graph.set_entry_point("ingest_emails")

# Compile the graph into a runnable workflow
# This creates the final executable workflow object
graph = graph.compile()