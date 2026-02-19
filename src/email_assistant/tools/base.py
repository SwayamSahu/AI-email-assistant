#  src/email_assistant/tools/base.py
"""Base Tools Module: Tool Registry and Factory Functions.

This module provides the central tool management system for the email assistant. It handles
loading, organizing, and accessing all available tools that the LLM agent can use.

TOOL SYSTEM ARCHITECTURE:
═════════════════════════════════════════════════════════════════════════════

Tool Categories:
1. **Default Tools** (Always Available)
   - write_email: Compose and send email responses
   - Done: Signal completion of email processing
   - Question: Ask user for clarification
   - schedule_meeting: Schedule meetings
   - check_calendar_availability: Check calendar availability

2. **Gmail Tools** (Optional, if Gmail API enabled)
   - fetch_emails_tool: Fetch emails from Gmail
   - send_email_tool: Send emails via Gmail
   - check_calendar_tool: Check Google Calendar
   - schedule_meeting_tool: Schedule Google Calendar events

PURPOSE:
────────
This module:
1. **Centralizes tool management**: Single source of truth for all available tools
2. **Enables dynamic loading**: Default or Gmail tools can be included/excluded
3. **Provides lookup functions**: Get tools by list or retrieve by name
4. **Handles fallbacks**: Gracefully skips Gmail tools if not available

USAGE:
──────
# Get all tools
tools = get_tools()

# Get specific tools
tools = get_tools(tool_names=["write_email", "schedule_meeting"])

# Include Gmail tools
tools = get_tools(include_gmail=True)

# Get tools as a dictionary for quick lookup
tools_dict = get_tools_by_name()

KEY CONCEPTS:
──────────────
- BaseTool: LangChain tool interface that LLM can invoke
- Tool name: Unique identifier used by LLM to call tools
- Tool binding: Process of connecting tools to LLM for invocation
- Dynamic loading: Importing tools only when needed

INTEGRATION POINTS:
──────────────────
This module is imported by:
- email_assistant.py: Basic agent setup
- email_assistant_hitl.py: HITL agent setup
- email_assistant_hitl_memory.py: HITL with memory setup
- email_assistant_hitl_memory_gmail.py: Full Gmail integration setup

All these agents use get_tools() to load the appropriate tool set for binding
to the LLM during workflow initialization.
"""

from typing import Dict, List, Callable, Any, Optional
from langchain_core.tools import BaseTool

def get_tools(tool_names: Optional[List[str]] = None, include_gmail: bool = False, include_outlook: bool = False) -> List[BaseTool]:
    """Get specified tools or all tools if tool_names is None.
    
    This is the primary function for retrieving tools to bind to the LLM. It supports
    three usage modes:
    
    1. **Get all default tools**
       tools = get_tools()
       Returns: write_email, Done, Question, schedule_meeting, check_calendar_availability
       
    2. **Get specific tools**
       tools = get_tools(tool_names=["write_email", "schedule_meeting"])
       Returns: Only the requested tools
       
    3. **Include Gmail tools**
       tools = get_tools(include_gmail=True)
       Returns: Default tools + Gmail tools (if Gmail API available)
       
    4. **Include Outlook tools**
       tools = get_tools(include_outlook=True)
       Returns: Default tools + Outlook tools (if Outlook API available)
    
    Tool Flow in Workflow:
    1. Tools are retrieved by this function
    2. Tools are bound to the LLM via llm.bind_tools(tools)
    3. LLM decides which tool to call based on email content
    4. tool_node() executes the called tool
    5. Results are added to message history
    
    Args:
        tool_names: Optional list of specific tool names to include.
                   If None, returns all available tools.
                   Example: ["write_email", "Done"]
        include_gmail: Whether to include Gmail integration tools.
                      Default: False (use mock tools)
                      Set to True for real Gmail integration
        include_outlook: Whether to include Outlook integration tools.
                        Default: False (use mock tools)
                        Set to True for real Outlook integration
        
    Returns:
        List[BaseTool]: List of tool objects ready to be bound to LLM
        
    Raises:
        KeyError: If requested tool_name doesn't exist in registry
        ImportError: Silently caught if Gmail/Outlook tools unavailable
        
    Examples:
        >>> # Get all tools for mock email assistant
        >>> tools = get_tools()
        >>> len(tools)
        5  # write_email, Done, Question, schedule_meeting, check_calendar_availability
        
        >>> # Get specific tools for HITL version
        >>> tools = get_tools(tool_names=["write_email", "Done"])
        >>> len(tools)
        2
        
        >>> # Get all tools including Gmail for real Gmail integration
        >>> tools = get_tools(include_gmail=True)
        >>> # write_email, Done, Question, schedule_meeting, check_calendar_availability,
        >>> # fetch_emails_tool, send_email_tool, check_calendar_tool, schedule_meeting_tool
        
        >>> # Get all tools including Outlook for real Outlook integration
        >>> tools = get_tools(include_outlook=True)
    """
    # Import default tools (always available)
    # These are mock implementations for testing and development
    from email_assistant.tools.default.email_tools import write_email, Done, Question
    from email_assistant.tools.default.calendar_tools import schedule_meeting, check_calendar_availability
    
    # Base tools dictionary with default/mock implementations
    # All workflows start with these tools
    all_tools = {
        "write_email": write_email,                              # Compose email response
        "Done": Done,                                            # Signal completion
        "Question": Question,                                    # Ask user for input
        "schedule_meeting": schedule_meeting,                    # Schedule meeting
        "check_calendar_availability": check_calendar_availability,  # Check availability
    }
    
    # Optionally add Gmail tools for real Gmail integration
    if include_gmail:
        try:
            # Import Gmail tools (requires Gmail API setup)
            # These are real implementations that interact with Gmail API
            from email_assistant.tools.gmail.gmail_tools import (
                fetch_emails_tool,           # Fetch emails from Gmail
                send_email_tool,             # Send emails via Gmail
                check_calendar_tool,         # Check Google Calendar
                schedule_meeting_tool        # Schedule on Google Calendar
            )
            
            # Add Gmail tools to registry
            all_tools.update({
                "fetch_emails_tool": fetch_emails_tool,
                "send_email_tool": send_email_tool,
                "check_calendar_tool": check_calendar_tool,
                "schedule_meeting_tool": schedule_meeting_tool,
            })
        except ImportError:
            # If Gmail tools aren't available (e.g., missing dependencies),
            # continue without them rather than failing
            # This allows the system to work with just mock tools
            pass
    
    # Optionally add Outlook tools for real Outlook integration
    if include_outlook:
        try:
            # Import Outlook tools (requires Outlook API setup)
            # These are real implementations that interact with Outlook/Microsoft Graph API
            from email_assistant.tools.outlook.outlook_tools import (
                fetch_emails_tool,           # Fetch emails from Outlook
                send_email_tool,             # Send emails via Outlook
                check_calendar_tool,         # Check Outlook Calendar
                schedule_meeting_tool        # Schedule on Outlook Calendar
            )
            
            # Add Outlook tools to registry
            all_tools.update({
                "fetch_emails_tool": fetch_emails_tool,
                "send_email_tool": send_email_tool,
                "check_calendar_tool": check_calendar_tool,
                "schedule_meeting_tool": schedule_meeting_tool,
            })
        except ImportError:
            # If Outlook tools aren't available (e.g., missing dependencies),
            # continue without them rather than failing
            # This allows the system to work with just mock tools
            pass
    
    # Return filtered or all tools
    if tool_names is None:
        # Return all available tools
        return list(all_tools.values())
    
    # Return only requested tools (filter by name)
    # This allows customizing which tools are available to specific agents
    return [all_tools[name] for name in tool_names if name in all_tools]

def get_tools_by_name(tools: Optional[List[BaseTool]] = None) -> Dict[str, BaseTool]:
    """Get a dictionary of tools mapped by their names for quick lookup.
    
    This function creates a name→tool mapping dictionary, which is used internally
    by the tool_node() to execute the correct tool when the LLM calls it.
    
    The tool lookup flow:
    1. LLM decides to call a tool and returns tool_calls
    2. Each tool_call has "name" and "args" fields
    3. tool_node() looks up the tool by name using this dictionary
    4. tool_node() invokes the tool with the provided arguments
    5. Result is added to message history
    
    Usage:
        >>> tools = get_tools()
        >>> tools_dict = get_tools_by_name(tools)
        >>> tools_dict["write_email"]  # Quick lookup by name
        <Tool: write_email>
        
        >>> # Used internally in tool_node() like:
        >>> for tool_call in message.tool_calls:
        >>>     tool = tools_dict[tool_call["name"]]
        >>>     result = tool.invoke(tool_call["args"])
    
    Args:
        tools: Optional list of tool objects. If None, calls get_tools() to get all tools.
               This allows flexibility: pass tools or let function load them.
    
    Returns:
        Dict[str, BaseTool]: Dictionary mapping tool names to tool objects
                           Example: {"write_email": <Tool>, "Done": <Tool>, ...}
                           
    Examples:
        >>> # Get default tools and their lookup dictionary
        >>> tools_dict = get_tools_by_name()
        >>> "write_email" in tools_dict
        True
        
        >>> # Get lookup for specific tools
        >>> tools = get_tools(tool_names=["write_email", "Done"])
        >>> tools_dict = get_tools_by_name(tools)
        >>> len(tools_dict)
        2
    """
    # If no tools provided, load all default tools
    if tools is None:
        tools = get_tools()
    
    # Create and return name-to-tool mapping
    # This enables O(1) lookup by tool name instead of O(n) list search
    return {tool.name: tool for tool in tools}
