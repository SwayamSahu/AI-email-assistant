# src/email_assistant/schemas.py
"""Data Models and Types for the Email Assistant System.

This module defines all the core data structures used throughout the email assistant:

1. **RouterSchema**: Output structure for the triage LLM
   - reasoning: Step-by-step explanation of the classification decision
   - classification: The category (ignore/respond/notify)
   - Used by: Email triage stage to classify incoming emails

2. **StateInput**: The input to the overall workflow
   - email_input: Dictionary containing raw email data
   - Used by: The main email_assistant graph entry point

3. **State**: The state object passed between workflow nodes
   - Extends MessagesState: Built-in messages array from LangGraph
   - email_input: The original email data
   - classification_decision: Result from triage stage
   - Used by: All nodes in the workflow to maintain context

4. **EmailData**: Structure of email data from Gmail/email sources
   - id, thread_id, from_email, subject, page_content, send_time, to_email
   - Used by: Email ingestion and parsing functions

5. **UserPreferences**: Output structure for the memory update LLM
   - chain_of_thought: Reasoning about preference changes
   - user_preferences: Updated preferences based on user feedback
   - Used by: HITL+Memory versions to update learned preferences

**Pattern Notes:**
- Pydantic BaseModel: For LLM structured outputs (RouterSchema, UserPreferences)
- TypedDict: For workflow state and data (State, StateInput, EmailData)
- Literal types: For strict enum-like choices (classification, preferences)
- Field descriptions: Help LLMs understand what to output

These schemas ensure type safety and clear data flow throughout the system.
"""

from pydantic import BaseModel, Field
from typing_extensions import TypedDict, Literal
from langgraph.graph import MessagesState

class RouterSchema(BaseModel):
    """Analyze the unread email and route it according to its content."""

    reasoning: str = Field(
        description="Step-by-step reasoning behind the classification."
    )
    classification: Literal["ignore", "respond", "notify"] = Field(
        description="The classification of an email: 'ignore' for irrelevant emails, "
        "'notify' for important information that doesn't need a response, "
        "'respond' for emails that need a reply",
    )

class StateInput(TypedDict):
    # This is the input to the state
    email_input: dict

class State(MessagesState):
    # This state class has the messages key build in
    email_input: dict
    classification_decision: Literal["ignore", "respond", "notify"]

class EmailData(TypedDict):
    id: str
    thread_id: str
    from_email: str
    subject: str
    page_content: str
    send_time: str
    to_email: str

class UserPreferences(BaseModel):
    """Updated user preferences based on user's feedback."""
    chain_of_thought: str = Field(description="Reasoning about which user preferences need to add/update if required")
    user_preferences: str = Field(description="Updated user preferences")