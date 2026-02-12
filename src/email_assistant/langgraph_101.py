"""LangGraph 101: Building Your First Agent with LangGraph.

This is a minimal example showing the core concepts of LangGraph:

1. **Tools**: Functions the LLM can call (write_email in this example)
2. **LLM with Tools**: Bind tools to an LLM so it can decide to use them
3. **Graph Nodes**: Steps in the workflow (call_llm, run_tool)
4. **Edges**: Connections between nodes that define the workflow flow
5. **Conditional Edges**: Routes that decide where to go next based on state
6. **StateGraph**: Container that defines the entire workflow

Workflow:
    START → call_llm (LLM decides) → should_continue (router)
                                          ↓
                                      run_tool (execute) → END
                                      
The LLM keeps getting called until it decides there are no more tools to call.
This creates a flexible agentic loop where the LLM controls the flow.

**Key Learning Points:**
- How to create and bind tools to an LLM
- How to define workflow nodes (functions that transform state)
- How to connect nodes with edges (sequential flow)
- How to use conditional_edges for routing decisions
- How StateGraph compiles into an executable agent

This is the simplest working example - all more complex agents build on this pattern.
"""

from typing import Literal
from langchain.chat_models import init_chat_model
from langchain.tools import tool
from langgraph.graph import MessagesState, StateGraph, END, START
from dotenv import load_dotenv
load_dotenv(".env")

@tool
def write_email(to: str, subject: str, content: str) -> str:
    """Write and send an email."""
    # Placeholder response - in real app would send email
    return f"Email sent to {to} with subject '{subject}' and content: {content}"

llm = init_chat_model("openai:gpt-4.1", temperature=0)
model_with_tools = llm.bind_tools([write_email], tool_choice="any")

def call_llm(state: MessagesState) -> MessagesState:
    """Run LLM"""

    output = model_with_tools.invoke(state["messages"])
    return {"messages": [output]}

def run_tool(state: MessagesState) -> MessagesState:
    """Performs the tool call"""

    result = []
    for tool_call in state["messages"][-1].tool_calls:
        observation = write_email.invoke(tool_call["args"])
        result.append({"role": "tool", "content": observation, "tool_call_id": tool_call["id"]})
    return {"messages": result}

def should_continue(state: MessagesState) -> Literal["run_tool", "__end__"]:
    """Route to tool handler, or end if Done tool called"""
    
    # Get the last message
    messages = state["messages"]
    last_message = messages[-1]
    
    # If the last message is a tool call, check if it's a Done tool call
    if last_message.tool_calls:
        return "run_tool"
    # Otherwise, we stop (reply to the user)
    return END

workflow = StateGraph(MessagesState)
workflow.add_node("call_llm", call_llm)
workflow.add_node("run_tool", run_tool)
workflow.add_edge(START, "call_llm")
workflow.add_conditional_edges("call_llm", should_continue, {"run_tool": "run_tool", END: END})
workflow.add_edge("run_tool", END)

app = workflow.compile()