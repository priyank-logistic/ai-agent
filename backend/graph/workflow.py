"""
LangGraph Workflow for Appointment Booking
"""
import sys
from pathlib import Path
from langgraph.graph import StateGraph, END
from typing import Dict, Any

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from graph.nodes import (
    message_node, decision_node, book_node, reschedule_node, 
    cancel_node, list_node, response_node
)


def create_appointment_graph():
    """
    Create LangGraph workflow
    
    Flow:
    Message → Decision → (Book/Reschedule/Cancel/List) → Response → END
    """
    workflow = StateGraph(dict)
    
    # Add nodes
    workflow.add_node("message", message_node)
    workflow.add_node("decision", decision_node)
    workflow.add_node("book", book_node)
    workflow.add_node("reschedule", reschedule_node)
    workflow.add_node("cancel", cancel_node)
    workflow.add_node("list", list_node)
    workflow.add_node("response", response_node)
    
    # Define edges
    workflow.set_entry_point("message")
    workflow.add_edge("message", "decision")
    
    # Conditional edge from decision - route based on intent
    def route_after_decision(state):
        step = state.get("step")
        print(f"[DEBUG] Route after decision - Step: {step}")
        return step
    
    workflow.add_conditional_edges(
        "decision",
        route_after_decision,
        {
            "book": "book",
            "reschedule": "reschedule",
            "cancel": "cancel",
            "list": "list",
            "response": "response"
        }
    )
    
    # All action nodes go to response
    workflow.add_edge("book", "response")
    workflow.add_edge("reschedule", "response")
    workflow.add_edge("cancel", "response")
    workflow.add_edge("list", "response")
    workflow.add_edge("response", END)
    
    # Compile graph
    app = workflow.compile()
    return app


# Global graph instance
appointment_graph = create_appointment_graph()


def process_appointment_request(message: str, user_email: str = None) -> Dict[str, Any]:
    """
    Process appointment request through LangGraph workflow
    
    Args:
        message: User message
        user_email: User's email address (from request payload)
    
    Returns:
        Final response dictionary
    """
    initial_state = {
        "message": message,
        "user_email": user_email,
        "intent": None,
        "entities": {},
        "step": "message",
        "response": {},
        "final_response": {}
    }
    
    try:
        result = appointment_graph.invoke(initial_state)
        return result.get("final_response", result.get("response", {}))
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {
            "status": "error",
            "message": f"An error occurred: {str(e)}"
        }

