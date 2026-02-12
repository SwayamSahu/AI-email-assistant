# """Email Assistant with Human-in-the-Loop (HITL) Only.

# This module implements an email assistant agent with human-in-the-loop review:

# 1. **Triage Stage**: Analyzes incoming emails to classify them as:
#    - "respond": Emails that need a response
#    - "ignore": Spam, marketing, or irrelevant emails
#    - "notify": Important emails that need human review

# 2. **Response Stage**: Generates appropriate responses using AI:
#    - Drafts emails, calendar invitations, or questions
#    - Allows humans to review and approve before sending
#    - Supports editing and feedback on suggestions

# 3. **Human-in-the-Loop (HITL)**: Allows users to:
#    - Review and approve generated responses before sending
#    - Edit drafts before they're sent
#    - Provide feedback on suggestions
#    - Ignore suggestions

# Key difference from other versions: This version does NOT learn from user feedback.
# Each email is processed independently using fixed default preferences. This is the 
# simplest version, useful for understanding the core HITL workflow before adding memory.

# The workflow uses LangGraph to orchestrate the multi-step process and interrupt functionality.
# """

# from typing import Literal

# from langchain.chat_models import init_chat_model

# from langgraph.graph import StateGraph, START, END
# from langgraph.types import interrupt, Command

# from email_assistant.tools import get_tools, get_tools_by_name
# from email_assistant.tools.default.prompt_templates import HITL_TOOLS_PROMPT
# from email_assistant.prompts import triage_system_prompt, triage_user_prompt, agent_system_prompt_hitl, default_background, default_triage_instructions, default_response_preferences, default_cal_preferences
# from email_assistant.schemas import State, RouterSchema, StateInput
# from email_assistant.utils import parse_email, format_for_display, format_email_markdown
# from dotenv import load_dotenv

# load_dotenv(".env")

# # ============================================================================
# # Tool and Model Initialization
# # ============================================================================

# # Get tools - uses write_email (demo version, not real Gmail)
# tools = get_tools(["write_email", "schedule_meeting", "check_calendar_availability", "Question", "Done"])
# tools_by_name = get_tools_by_name(tools)

# # Initialize the LLM for use with router / structured output
# # Temperature 0.0 ensures deterministic responses for consistent classification
# llm = init_chat_model("openai:gpt-4.1", temperature=0.0)
# llm_router = llm.with_structured_output(RouterSchema) 

# # Initialize the LLM, enforcing tool use (of any available tools) for agent
# # bind_tools ensures the LLM will call one of the available tools
# llm = init_chat_model("openai:gpt-4.1", temperature=0.0)
# llm_with_tools = llm.bind_tools(tools, tool_choice="required")

# # ============================================================================
# # Workflow Nodes (LangGraph Steps)
# # ============================================================================

# def triage_router(state: State) -> Command[Literal["triage_interrupt_handler", "response_agent", "__end__"]]:
#     """
#     First step: Analyze email content to decide if we should respond, notify, or ignore.

#     The triage step prevents the assistant from wasting time on:
#     - Marketing emails and spam
#     - Company-wide announcements
#     - Messages meant for other teams
    
#     Returns:
#         Command directing the workflow to:
#         - "response_agent": If the email needs a response
#         - "triage_interrupt_handler": If the email needs human review
#         - "__end__": If the email should be ignored
#     """

#     # Parse the email input
#     author, to, subject, email_thread = parse_email(state["email_input"])
#     user_prompt = triage_user_prompt.format(
#         author=author, to=to, subject=subject, email_thread=email_thread
#     )

#     # Create email markdown for Agent Inbox in case of notification  
#     email_markdown = format_email_markdown(subject, author, to, email_thread)

#     # Format system prompt with background and triage instructions
#     # Uses fixed default triage instructions (no learning in this version)
#     system_prompt = triage_system_prompt.format(
#         background=default_background,
#         triage_instructions=default_triage_instructions
#     )

#     # Run the router LLM - it will classify the email into one of three categories
#     result = llm_router.invoke(
#         [
#             {"role": "system", "content": system_prompt},
#             {"role": "user", "content": user_prompt},
#         ]
#     )

#     # Decision
#     classification = result.classification

#     # Process the classification decision
#     if classification == "respond":
#         print("📧 Classification: RESPOND - This email requires a response")
#         # Next node
#         goto = "response_agent"
#         # Update the state
#         update = {
#             "classification_decision": result.classification,
#             "messages": [{"role": "user",
#                             "content": f"Respond to the email: {email_markdown}"
#                         }],
#         }
#     elif classification == "ignore":
#         print("🚫 Classification: IGNORE - This email can be safely ignored")

#         # Next node
#         goto = END
#         # Update the state
#         update = {
#             "classification_decision": classification,
#         }

#     elif classification == "notify":
#         print("🔔 Classification: NOTIFY - This email contains important information") 

#         # Next node
#         goto = "triage_interrupt_handler"
#         # Update the state
#         update = {
#             "classification_decision": classification,
#         }

#     else:
#         raise ValueError(f"Invalid classification: {classification}")
#     return Command(goto=goto, update=update)

# def triage_interrupt_handler(state: State) -> Command[Literal["response_agent", "__end__"]]:
#     """
#     Handle emails classified as "notify" by interrupting the workflow for human review.
    
#     This node sends the email to the Agent Inbox for human review and waits for feedback.
#     The human can decide to:
#     - "response": Respond to the email with custom feedback
#     - "ignore": Ignore the email
    
#     Returns:
#         Command directing to either response_agent or END based on human decision
#     """
    
#     # Parse the email input
#     author, to, subject, email_thread = parse_email(state["email_input"])

#     # Create email markdown for Agent Inbox in case of notification  
#     email_markdown = format_email_markdown(subject, author, to, email_thread)

#     # Create messages
#     messages = [{"role": "user",
#                 "content": f"Email to notify user about: {email_markdown}"
#                 }]

#     # Create interrupt request for Agent Inbox
#     # This allows the human to see the email and decide what to do
#     request = {
#         "action_request": {
#             "action": f"Email Assistant: {state['classification_decision']}",
#             "args": {}
#         },
#         "config": {
#             "allow_ignore": True,  # User can ignore the email
#             "allow_respond": True,  # User can respond to the email
#             "allow_edit": False,   # User can't edit at this stage
#             "allow_accept": False, # No pre-generated action to accept
#         },
#         # Email to show in Agent Inbox
#         "description": email_markdown,
#     }

#     # Send to Agent Inbox and wait for response
#     # This is a blocking call - execution pauses until the human responds
#     response = interrupt([request])[0]

#     # If user provides feedback, go to response agent and use feedback to respond to email   
#     if response["type"] == "response":
#         # Add feedback to messages 
#         user_input = response["args"]
#         # Used by the response agent
#         messages.append({"role": "user",
#                         "content": f"User wants to reply to the email. Use this feedback to respond: {user_input}"
#                         })
#         # Go to response agent
#         goto = "response_agent"

#     # If user ignores email, go to END
#     elif response["type"] == "ignore":
#         goto = END

#     # Catch all other responses
#     else:
#         raise ValueError(f"Invalid response: {response}")

#     # Update the state 
#     update = {
#         "messages": messages,
#     }

#     return Command(goto=goto, update=update)

# def llm_call(state: State):
#     """
#     Call the LLM to generate a response to the email.
    
#     This node uses the full LLM with all available tools. The LLM will decide
#     which tool to use (write_email, schedule_meeting, question, etc.) based on
#     the email content and the default preferences.
    
#     Note: This version uses fixed default preferences. The memory versions learn
#     and update these preferences based on user feedback.
    
#     Returns:
#         Updated state with the LLM's response (which includes tool calls)
#     """

#     return {
#         "messages": [
#             llm_with_tools.invoke(
#                 [
#                     {"role": "system", "content": agent_system_prompt_hitl.format(
#                         tools_prompt=HITL_TOOLS_PROMPT,
#                         background=default_background,
#                         response_preferences=default_response_preferences,  # Fixed defaults
#                         cal_preferences=default_cal_preferences  # Fixed defaults
#                     )}
#                 ]
#                 + state["messages"]
#             )
#         ]
#     }

# def interrupt_handler(state: State) -> Command[Literal["llm_call", "__end__"]]:
#     """
#     Handle tool calls by interrupting for human review and approval.
    
#     This is the core of the human-in-the-loop functionality. Before executing
#     critical actions (sending emails, scheduling meetings), we send them to
#     the Agent Inbox for human approval. The human can:
#     - "accept": Execute the action as-is
#     - "edit": Modify the action before execution
#     - "ignore": Don't execute this action
#     - "response": Provide feedback to improve the response
    
#     Returns:
#         Command with tool execution results or feedback messages
#     """
    
#     # Store messages
#     result = []

#     # Go to the LLM call node next
#     goto = "llm_call"

#     # Iterate over the tool calls in the last message
#     # (the LLM may have generated multiple tool calls)
#     for tool_call in state["messages"][-1].tool_calls:
        
#         # Allowed tools for HITL
#         # These tools require human approval before execution
#         hitl_tools = ["write_email", "schedule_meeting", "Question"]
        
#         # If tool is not in our HITL list, execute it directly without interruption
#         # (e.g., check_calendar_availability is safe to run without review)
#         if tool_call["name"] not in hitl_tools:

#             # Execute search_memory and other tools without interruption
#             tool = tools_by_name[tool_call["name"]]
#             observation = tool.invoke(tool_call["args"])
#             result.append({"role": "tool", "content": observation, "tool_call_id": tool_call["id"]})
#             continue
            
#         # Get original email from email_input in state
#         # This provides context in the Agent Inbox
#         email_input = state["email_input"]
#         author, to, subject, email_thread = parse_email(email_input)
#         original_email_markdown = format_email_markdown(subject, author, to, email_thread)
        
#         # Format tool call for display and prepend the original email
#         tool_display = format_for_display(tool_call)
#         description = original_email_markdown + tool_display

#         # Configure what actions are allowed in Agent Inbox based on the tool
#         if tool_call["name"] == "write_email":
#             config = {
#                 "allow_ignore": True,  # User can ignore the draft
#                 "allow_respond": True,  # User can provide feedback
#                 "allow_edit": True,  # User can edit before sending
#                 "allow_accept": True,  # User can approve and send
#             }
#         elif tool_call["name"] == "schedule_meeting":
#             config = {
#                 "allow_ignore": True,
#                 "allow_respond": True,
#                 "allow_edit": True,
#                 "allow_accept": True,
#             }
#         elif tool_call["name"] == "Question":
#             config = {
#                 "allow_ignore": True,
#                 "allow_respond": True,  # User provides answer to the question
#                 "allow_edit": False,  # Can't edit a question
#                 "allow_accept": False,  # No action to accept
#             }
#         else:
#             raise ValueError(f"Invalid tool call: {tool_call['name']}")

#         # Create the interrupt request for Agent Inbox
#         request = {
#             "action_request": {
#                 "action": tool_call["name"],
#                 "args": tool_call["args"]
#             },
#             "config": config,
#             "description": description,
#         }

#         # Send to Agent Inbox and wait for response
#         # Execution pauses here until the human responds
#         response = interrupt([request])[0]

#         # Handle the responses 
#         if response["type"] == "accept":

#             # Execute the tool with original args
#             tool = tools_by_name[tool_call["name"]]
#             observation = tool.invoke(tool_call["args"])
#             result.append({"role": "tool", "content": observation, "tool_call_id": tool_call["id"]})
                        
#         elif response["type"] == "edit":

#             # Tool selection 
#             tool = tools_by_name[tool_call["name"]]
            
#             # Get edited args from Agent Inbox
#             edited_args = response["args"]["args"]

#             # Update the AI message's tool call with edited content (reference to the message in the state)
#             ai_message = state["messages"][-1] # Get the most recent message from the state
#             current_id = tool_call["id"] # Store the ID of the tool call being edited
            
#             # Create a new list of tool calls by filtering out the one being edited and adding the updated version
#             # This avoids modifying the original list directly (immutable approach)
#             updated_tool_calls = [tc for tc in ai_message.tool_calls if tc["id"] != current_id] + [
#                 {"type": "tool_call", "name": tool_call["name"], "args": edited_args, "id": current_id}
#             ]

#             # Create a new copy of the message with updated tool calls rather than modifying the original
#             # This ensures state immutability and prevents side effects in other parts of the code
#             result.append(ai_message.model_copy(update={"tool_calls": updated_tool_calls}))

#             # Update the write_email tool call with the edited content from Agent Inbox
#             if tool_call["name"] == "write_email":
                
#                 # Execute the tool with edited args
#                 observation = tool.invoke(edited_args)
                
#                 # Add only the tool response message
#                 result.append({"role": "tool", "content": observation, "tool_call_id": current_id})
            
#             # Update the schedule_meeting tool call with the edited content from Agent Inbox
#             elif tool_call["name"] == "schedule_meeting":
                
                
#                 # Execute the tool with edited args
#                 observation = tool.invoke(edited_args)
                
#                 # Add only the tool response message
#                 result.append({"role": "tool", "content": observation, "tool_call_id": current_id})
            
#             # Catch all other tool calls
#             else:
#                 raise ValueError(f"Invalid tool call: {tool_call['name']}")

#         elif response["type"] == "ignore":
#             if tool_call["name"] == "write_email":
#                 # Don't execute the tool, and tell the agent how to proceed
#                 result.append({"role": "tool", "content": "User ignored this email draft. Ignore this email and end the workflow.", "tool_call_id": tool_call["id"]})
#                 # Go to END
#                 goto = END
#             elif tool_call["name"] == "schedule_meeting":
#                 # Don't execute the tool, and tell the agent how to proceed
#                 result.append({"role": "tool", "content": "User ignored this calendar meeting draft. Ignore this email and end the workflow.", "tool_call_id": tool_call["id"]})
#                 # Go to END
#                 goto = END
#             elif tool_call["name"] == "Question":
#                 # Don't execute the tool, and tell the agent how to proceed
#                 result.append({"role": "tool", "content": "User ignored this question. Ignore this email and end the workflow.", "tool_call_id": tool_call["id"]})
#                 # Go to END
#                 goto = END
#             else:
#                 raise ValueError(f"Invalid tool call: {tool_call['name']}")
            
#         elif response["type"] == "response":
#             # User provided feedback
#             user_feedback = response["args"]
#             if tool_call["name"] == "write_email":
#                 # Don't execute the tool, and add a message with the user feedback to incorporate into the email
#                 result.append({"role": "tool", "content": f"User gave feedback, which can we incorporate into the email. Feedback: {user_feedback}", "tool_call_id": tool_call["id"]})
#             elif tool_call["name"] == "schedule_meeting":
#                 # Don't execute the tool, and add a message with the user feedback to incorporate into the email
#                 result.append({"role": "tool", "content": f"User gave feedback, which can we incorporate into the meeting request. Feedback: {user_feedback}", "tool_call_id": tool_call["id"]})
#             elif tool_call["name"] == "Question":
#                 # Don't execute the tool, and add a message with the user feedback to incorporate into the email
#                 result.append({"role": "tool", "content": f"User answered the question, which can we can use for any follow up actions. Feedback: {user_feedback}", "tool_call_id": tool_call["id"]})
#             else:
#                 raise ValueError(f"Invalid tool call: {tool_call['name']}")

#         # Catch all other responses
#         else:
#             raise ValueError(f"Invalid response: {response}")
            
#     # Update the state 
#     update = {
#         "messages": result,
#     }

#     return Command(goto=goto, update=update)

# # Conditional edge function
# def should_continue(state: State) -> Literal["interrupt_handler", "__end__"]:
#     """
#     Route to tool handler, or end if Done tool was called.
    
#     This conditional logic determines whether to:
#     - "interrupt_handler": Process the next tool call (may loop multiple times)
#     - "__end__": End the workflow (Done tool was called)
#     """
#     messages = state["messages"]
#     last_message = messages[-1]
#     if last_message.tool_calls:
#         for tool_call in last_message.tool_calls: 
#             if tool_call["name"] == "Done":
#                 return END
#             else:
#                 return "interrupt_handler"

# # ============================================================================
# # Build the Response Agent Workflow
# # ============================================================================

# # Build workflow
# agent_builder = StateGraph(State)

# # Add nodes
# agent_builder.add_node("llm_call", llm_call)
# agent_builder.add_node("interrupt_handler", interrupt_handler)

# # Add edges
# agent_builder.add_edge(START, "llm_call")
# agent_builder.add_conditional_edges(
#     "llm_call",
#     should_continue,
#     {
#         "interrupt_handler": "interrupt_handler",
#         END: END,
#     },
# )

# # Compile the agent
# response_agent = agent_builder.compile()

# # ============================================================================
# # Build the Overall Workflow
# # ============================================================================

# # Build overall workflow
# # This is the main entry point for processing emails
# overall_workflow = (
#     StateGraph(State, input=StateInput)
#     .add_node(triage_router)  # First step: classify email
#     .add_node(triage_interrupt_handler)  # Handle emails that need review
#     .add_node("response_agent", response_agent)  # Generate and approve response
#     .add_edge(START, "triage_router")  # Start by triaging
    
# )

# # Compile the final email assistant workflow
# # This is the entry point for using the assistant
# email_assistant = overall_workflow.compile()