# src/email_assistant/tools/default/email_tools.py
"""Email Tools for the Agent.

This module provides tools that the LLM agent can use when responding to emails.
These are mock tools for demonstration purposes (no actual email sending).

**Available Tools:**

1. **write_email()**
   - Purpose: Compose and "send" an email response
   - Parameters:
     - to: Recipient email address
     - subject: Email subject line
     - content: Email body/message
   - Returns: Confirmation string with email details
   - In real implementation: Would integrate with SMTP, Gmail API, or email service

2. **triage_email()**
   - Purpose: Classify an email (rarely used - triage is done by separate LLM)
   - Parameters:
     - category: One of "ignore", "notify", or "respond"
   - Returns: Confirmation of the classification
   - Note: The main triage happens before the agent sees the email

3. **Done**
   - Purpose: Signal that the agent has completed all actions for this email
   - Structure: Pydantic model with done: bool field
   - Usage: Agent calls this when finished (usually after sending response)
   - Special: Triggers should_continue() to end the workflow

4. **Question**
   - Purpose: Ask the user for clarification or more information
   - Structure: Pydantic model with content: str field
   - Usage: Agent uses this when it needs input from the user
   - In HITL versions: This creates a pause/interrupt for human feedback

**Tool Design Pattern:**
- Tools are defined with @tool decorator (LangChain convention)
- Function/class tools: Regular functions return strings, classes are Pydantic models
- Parameters have type hints: Helps LLM understand what to pass
- Docstrings are used by LLM: Explains what the tool does

**Workflow Integration:**
- These tools are bound to the LLM via tool_choice="any"
- LLM receives tool information and decides which to use
- tool_node() executes the selected tools
- Results are added to message history as tool responses
- should_continue() checks for Done tool to end workflow

**Current Status:**
- write_email() is a mock that just prints and confirms
- Real implementation would need email delivery
- Question/Done tools are structural for workflow control
"""

from typing import Literal
from pydantic import BaseModel
from langchain_core.tools import tool

@tool
def write_email(to: str, subject: str, content: str) -> str:
    """Write and send an email."""
    # Placeholder response - in real app would send email
    return f"Email sent to {to} with subject '{subject}' and content: {content}"

@tool
def triage_email(category: Literal["ignore", "notify", "respond"]) -> str:
    """Triage an email into one of three categories: ignore, notify, respond."""
    return f"Classification Decision: {category}"

@tool
class Done(BaseModel):
    """E-mail has been sent."""
    done: bool

@tool
class Question(BaseModel):
      """Question to ask user."""
      content: str
