from typing import TypedDict, List, Dict, Any, Annotated, Sequence
import json
import re
import datetime
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage, SystemMessage
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode

# ----------------------------------------------------------------------
# 1. State Definition
# ----------------------------------------------------------------------
class AgentState(TypedDict):
    messages: List[BaseMessage]
    form_state: Dict[str, Any]
    tool_run_history: List[str]
    api_key: str
    use_mock: bool

# ----------------------------------------------------------------------
# 2. Tool Definitions
# ----------------------------------------------------------------------
@tool
def log_interaction(hcp_name: str, date: str, sentiment: str, summary: str, materials_shared: List[str]) -> str:
    """Logs the primary details of the interaction.
    - hcp_name: Name of the healthcare professional.
    - date: Date of interaction in YYYY-MM-DD format.
    - sentiment: Sentiment of the interaction (Positive, Neutral, Negative).
    - summary: Summary of the discussion.
    - materials_shared: List of materials shared (e.g., ["Brochure", "Clinical Trial Data", "Samples"]).
    """
    return json.dumps({
        "action": "log_interaction",
        "hcp_name": hcp_name,
        "date": date,
        "sentiment": sentiment,
        "summary": summary,
        "materials_shared": materials_shared
    })

@tool
def edit_interaction(field_name: str, new_value: Any) -> str:
    """Modifies a specific field on the interaction form. Use this when correcting errors or making updates.
    - field_name: The field to update. Valid fields: hcp_name, date, sentiment, summary, follow_up_date, next_action.
    - new_value: The new value to set for the field.
    """
    return json.dumps({
        "action": "edit_interaction",
        "field_name": field_name,
        "new_value": new_value
    })

@tool
def search_hcp_profile(name: str) -> str:
    """Searches the database for a Healthcare Professional (HCP) profile by name to fetch specialty and clinic details.
    - name: The name of the HCP to search.
    """
    from .database import SessionLocal
    from .models import HCP
    db = SessionLocal()
    try:
        # Simple case-insensitive search
        hcp = db.query(HCP).filter(HCP.name.ilike(f"%{name}%")).first()
        if hcp:
            return json.dumps({
                "action": "search_hcp_profile",
                "status": "success",
                "hcp_name": hcp.name,
                "hcp_specialty": hcp.specialty,
                "clinic_name": hcp.clinic_name,
                "location": hcp.location
            })
        else:
            return json.dumps({
                "action": "search_hcp_profile",
                "status": "not_found",
                "hcp_name": name
            })
    except Exception as e:
        return json.dumps({
            "action": "search_hcp_profile",
            "status": "error",
            "message": str(e),
            "hcp_name": name
        })
    finally:
        db.close()

@tool
def schedule_follow_up(follow_up_date: str, next_action: str) -> str:
    """Schedules a future follow-up meeting date and sets the action item description.
    - follow_up_date: Date of follow-up in YYYY-MM-DD format.
    - next_action: Action item description (e.g. "Send efficacy clinical report by email").
    """
    return json.dumps({
        "action": "schedule_follow_up",
        "follow_up_date": follow_up_date,
        "next_action": next_action
    })

@tool
def add_product_discussion(products: List[str]) -> str:
    """Records the specific pharmaceutical products discussed during the interaction.
    - products: A list of products discussed (e.g., ["Lantus", "Jardiance", "Toujeo"]).
    """
    return json.dumps({
        "action": "add_product_discussion",
        "products_discussed": products
    })

# List of all tools
tools = [log_interaction, edit_interaction, search_hcp_profile, schedule_follow_up, add_product_discussion]
tool_node = ToolNode(tools)

# ----------------------------------------------------------------------
# 3. Mock Agent Parser (For Offline/Keyless Testing)
# ----------------------------------------------------------------------
def parse_mock_intent(messages: List[BaseMessage]) -> AIMessage:
    """Parses messages with heuristics to simulate LLM tool calls and conversational responses."""
    # Find last user message
    user_msg = ""
    for msg in reversed(messages):
        if isinstance(msg, HumanMessage):
            user_msg = msg.content
            break
            
    # Check if there are tool messages already in the history.
    # If yes, we are in the second pass, so we generate a conversational summary response.
    has_tool_messages = any(isinstance(msg, ToolMessage) for msg in messages)
    
    if has_tool_messages:
        # Summarize what tools ran based on tool messages
        tool_runs = []
        hcp_name = "the doctor"
        for msg in messages:
            if isinstance(msg, ToolMessage):
                try:
                    data = json.loads(msg.content)
                    action = data.get("action")
                    if action == "log_interaction":
                        tool_runs.append("log_interaction")
                        hcp_name = data.get("hcp_name", hcp_name)
                    elif action == "edit_interaction":
                        tool_runs.append(f"edit_interaction({data.get('field_name')} -> {data.get('new_value')})")
                    elif action == "search_hcp_profile":
                        tool_runs.append("search_hcp_profile")
                        if data.get("status") == "success":
                            hcp_name = data.get("hcp_name", hcp_name)
                    elif action == "schedule_follow_up":
                        tool_runs.append("schedule_follow_up")
                    elif action == "add_product_discussion":
                        tool_runs.append("add_product_discussion")
                except:
                    pass
        
        runs_str = ", ".join(tool_runs)
        content = f"I've processed your request using the following actions: {runs_str}. "
        content += f"The interaction form has been updated with the information for {hcp_name}. "
        content += "Let me know if you need to correct any fields or add a follow-up action!"
        return AIMessage(content=content)

    # First pass: Generate tool calls based on user message content
    tool_calls = []
    call_id_counter = 1
    
    # 1. Check for search / profile lookup
    hcp_match = re.search(r'(?:met with|met|dr\.|dr|doctor)\s+(?:dr\.\s+|dr\s+)?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)', user_msg, re.IGNORECASE)
    hcp_name = hcp_match.group(1) if hcp_match else "John Smith"
    
    # Normalize HCP Name prefix
    if not hcp_name.lower().startswith("dr."):
        hcp_name = f"Dr. {hcp_name}"
            
    # Always search HCP profile when a name is mentioned
    if hcp_match or "met with" in user_msg.lower():
        tool_calls.append({
            "name": "search_hcp_profile",
            "args": {"name": hcp_name},
            "id": f"call_{call_id_counter}",
            "type": "tool_call"
        })
        call_id_counter += 1

    # 2. Check for corrective edit commands
    edit_keywords = ["change", "correct", "fix", "update", "set", "instead", "actually", "sorry"]
    is_edit = any(kw in user_msg.lower() for kw in edit_keywords)
    
    if is_edit:
        # Check specific field edits
        if "sentiment" in user_msg.lower():
            sentiment_val = "Positive"
            if "negative" in user_msg.lower():
                sentiment_val = "Negative"
            elif "neutral" in user_msg.lower():
                sentiment_val = "Neutral"
            tool_calls.append({
                "name": "edit_interaction",
                "args": {"field_name": "sentiment", "new_value": sentiment_val},
                "id": f"call_{call_id_counter}",
                "type": "tool_call"
            })
            call_id_counter += 1
            
        if "date" in user_msg.lower() or "yesterday" in user_msg.lower():
            date_val = str(datetime.date.today() - datetime.timedelta(days=1)) if "yesterday" in user_msg.lower() else str(datetime.date.today())
            # Search for YYYY-MM-DD
            date_match = re.search(r'\d{4}-\d{2}-\d{2}', user_msg)
            if date_match:
                date_val = date_match.group(0)
            tool_calls.append({
                "name": "edit_interaction",
                "args": {"field_name": "date", "new_value": date_val},
                "id": f"call_{call_id_counter}",
                "type": "tool_call"
            })
            call_id_counter += 1

        if "name" in user_msg.lower():
            # Extract name to change to
            name_match = re.search(r'(?:to|actually)\s+(dr\.\s+[A-Z][a-z]+|[A-Z][a-z]+\s+[A-Z][a-z]+)', user_msg, re.IGNORECASE)
            if name_match:
                new_name = name_match.group(1)
                if not new_name.lower().startswith("dr."):
                    new_name = f"Dr. {new_name}"
                tool_calls.append({
                    "name": "edit_interaction",
                    "args": {"field_name": "hcp_name", "new_value": new_name},
                    "id": f"call_{call_id_counter}",
                    "type": "tool_call"
                })
                call_id_counter += 1

    # 3. Log interaction if it's not a pure edit command and mentions key details
    else:
        # Determine sentiment
        sentiment_val = "Positive"
        if "negative" in user_msg.lower() or "poor" in user_msg.lower() or "disappointed" in user_msg.lower():
            sentiment_val = "Negative"
        elif "neutral" in user_msg.lower() or "okay" in user_msg.lower() or "mixed" in user_msg.lower():
            sentiment_val = "Neutral"

        # Determine date
        date_val = str(datetime.date.today())
        if "yesterday" in user_msg.lower():
            date_val = str(datetime.date.today() - datetime.timedelta(days=1))
        else:
            date_match = re.search(r'\d{4}-\d{2}-\d{2}', user_msg)
            if date_match:
                date_val = date_match.group(0)

        # Materials shared
        materials = []
        if "brochure" in user_msg.lower():
            materials.append("Brochure")
        if "trial" in user_msg.lower() or "clinical" in user_msg.lower() or "data" in user_msg.lower():
            materials.append("Clinical Trial Data")
        if "sample" in user_msg.lower():
            materials.append("Samples")
        if not materials:
            materials = ["Brochure"]  # Default

        # Create log interaction call
        tool_calls.append({
            "name": "log_interaction",
            "args": {
                "hcp_name": hcp_name,
                "date": date_val,
                "sentiment": sentiment_val,
                "summary": user_msg,
                "materials_shared": materials
            },
            "id": f"call_{call_id_counter}",
            "type": "tool_call"
        })
        call_id_counter += 1

    # 4. Check for products
    products = []
    for prod in ["Lantus", "Jardiance", "Toujeo", "Humalog", "Synjardy", "Trulicity", "Soliqua"]:
        if prod.lower() in user_msg.lower():
            products.append(prod)
    if products:
        tool_calls.append({
            "name": "add_product_discussion",
            "args": {"products": products},
            "id": f"call_{call_id_counter}",
            "type": "tool_call"
        })
        call_id_counter += 1

    # 5. Check for follow-up scheduling
    if "follow up" in user_msg.lower() or "schedule" in user_msg.lower() or "next week" in user_msg.lower() or "next Wednesday" in user_msg.lower():
        follow_date = str(datetime.date.today() + datetime.timedelta(days=7)) # Default 7 days
        if "next wednesday" in user_msg.lower():
            # Calculate next Wednesday
            today = datetime.date.today()
            days_ahead = 2 - today.weekday()
            if days_ahead <= 0: # Target day has already happened this week
                days_ahead += 7
            follow_date = str(today + datetime.timedelta(days=days_ahead))
        
        action_match = re.search(r'(?:to|follow up)\s+(.*)', user_msg, re.IGNORECASE)
        action_desc = action_match.group(1) if action_match else "Follow up discussion"
        # truncate action_desc if too long
        if len(action_desc) > 80:
            action_desc = action_desc[:80] + "..."
            
        tool_calls.append({
            "name": "schedule_follow_up",
            "args": {"follow_up_date": follow_date, "next_action": action_desc},
            "id": f"call_{call_id_counter}",
            "type": "tool_call"
        })
        call_id_counter += 1

    return AIMessage(content="Let me update that for you.", tool_calls=tool_calls)

# ----------------------------------------------------------------------
# 4. Graph Node Functions
# ----------------------------------------------------------------------
def agent_node(state: AgentState) -> Dict[str, Any]:
    """Generates the next action (tool calls or final response) from the agent."""
    if state.get("use_mock") or not state.get("api_key"):
        response = parse_mock_intent(state["messages"])
        return {"messages": [response]}
        
    try:
        # Initialize Groq LLM
        # Default model is gemma2-9b-it as requested
        llm = ChatGroq(
            api_key=state["api_key"],
            model="gemma2-9b-it",
            temperature=0.1
        )
        llm_with_tools = llm.bind_tools(tools)
        
        # System instructions
        system_prompt = (
            "You are an AI-first CRM assistant specialized in the Healthcare Professional (HCP) module. "
            "Your goal is to help pharmaceutical sales representatives log and maintain details of their interactions with doctors. "
            "\n\nTHE GOLDEN RULE:\n"
            "The interaction details form on the left panel is read-only. The user relies on you to fill, edit, and update the form. "
            "You must process their natural language input, invoke the appropriate tools, and respond conversationally.\n\n"
            "AVAILABLE TOOLS:\n"
            "1. search_hcp_profile: Always call this when a doctor's name is mentioned to verify their details (specialty, clinic) in the database.\n"
            "2. log_interaction: Call this to set the main interaction details (HCP name, date, sentiment, summary, materials).\n"
            "3. edit_interaction: Call this when the user points out a mistake or wants to change a specific field (e.g. 'Actually, it was yesterday' or 'Change sentiment to positive'). Update only the requested field.\n"
            "4. schedule_follow_up: Call this when the user mentions a follow-up action or next meeting date.\n"
            "5. add_product_discussion: Call this when products (e.g., Lantus, Jardiance) are discussed.\n\n"
            f"CURRENT FORM STATE:\n{json.dumps(state['form_state'], indent=2)}\n\n"
            "Instructions:\n"
            "- First analyze the user message. If they mention an HCP name, search their profile first.\n"
            "- Call the necessary tools to align the form state with the user's report.\n"
            "- Once tools are executed, write a concise, conversational message to the user summarizing the updates you made."
        )
        
        messages = [SystemMessage(content=system_prompt)] + state["messages"]
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}
    except Exception as e:
        # Fallback to mock parser if Groq API fails (e.g. invalid key, quota limits)
        response = parse_mock_intent(state["messages"])
        # Append warning to message content
        response.content = f"[API Error: {str(e)[:60]}... Running in Mock Mode] {response.content}"
        return {"messages": [response]}

def process_tool_outputs_node(state: AgentState) -> Dict[str, Any]:
    """Node that runs after tools. Parses tool response JSONs and updates the structured form state."""
    form_state = dict(state["form_state"])
    tool_run_history = list(state.get("tool_run_history", []))
    
    # Check messages from the last turn
    for msg in reversed(state["messages"]):
        # Stop checking when we reach the AIMessage that initiated the tool calls
        if isinstance(msg, AIMessage):
            break
            
        if isinstance(msg, ToolMessage):
            tool_name = msg.name
            tool_run_history.append(tool_name)
            
            try:
                data = json.loads(msg.content)
                action = data.get("action")
                
                if action == "log_interaction":
                    form_state["hcpName"] = data.get("hcp_name")
                    form_state["date"] = data.get("date")
                    form_state["sentiment"] = data.get("sentiment")
                    form_state["summary"] = data.get("summary")
                    form_state["materialsShared"] = data.get("materials_shared", [])
                    
                elif action == "edit_interaction":
                    field_name = data.get("field_name")
                    new_val = data.get("new_value")
                    # Map python snake_case to frontend camelCase
                    field_map = {
                        "hcp_name": "hcpName",
                        "date": "date",
                        "sentiment": "sentiment",
                        "summary": "summary",
                        "follow_up_date": "followUpDate",
                        "next_action": "nextAction"
                    }
                    target_field = field_map.get(field_name, field_name)
                    form_state[target_field] = new_val
                    
                elif action == "search_hcp_profile":
                    if data.get("status") == "success":
                        form_state["hcpName"] = data.get("hcp_name")
                        form_state["hcpSpecialty"] = data.get("hcp_specialty")
                        form_state["clinicName"] = data.get("clinic_name")
                        form_state["location"] = data.get("location")
                    else:
                        form_state["hcpName"] = data.get("hcp_name")
                        # Clear specialty/clinic if not found to avoid incorrect caching
                        form_state["hcpSpecialty"] = "Unknown"
                        form_state["clinicName"] = "Not Found"
                        
                elif action == "schedule_follow_up":
                    form_state["followUpDate"] = data.get("follow_up_date")
                    form_state["nextAction"] = data.get("next_action")
                    
                elif action == "add_product_discussion":
                    form_state["productsDiscussed"] = data.get("products_discussed", [])
            except Exception as e:
                # If tool content is not JSON (e.g. standard ToolNode behavior in some LangChain pipelines)
                pass
                
    return {
        "form_state": form_state,
        "tool_run_history": tool_run_history
    }

# ----------------------------------------------------------------------
# 5. Build LangGraph State Graph
# ----------------------------------------------------------------------
def route_agent_edges(state: AgentState) -> str:
    """Routes execution: to tools node if tools were called, else end."""
    last_msg = state["messages"][-1]
    if isinstance(last_msg, AIMessage) and last_msg.tool_calls:
        return "tools"
    return END

# Initialize graph
workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("agent", agent_node)
workflow.add_node("tools", tool_node)
workflow.add_node("process_tools", process_tool_outputs_node)

# Add edges
workflow.add_edge(START, "agent")
workflow.add_conditional_edges(
    "agent",
    route_agent_edges,
    {
        "tools": "tools",
        END: END
    }
)
workflow.add_edge("tools", "process_tools")
workflow.add_edge("process_tools", "agent")  # Go back to agent for conversational confirmation

# Compile graph
compiled_agent = workflow.compile()
