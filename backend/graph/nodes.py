"""
LangGraph Nodes for Appointment Booking
Refactored according to new specification
"""
import sys
from pathlib import Path
from typing import Dict, Any

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from services.groq_service import extract_intent_and_entities
from services.calendar_service import calendar_service


def message_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Message Node: Ingests user message and extracts intent + entities
    """
    message = state.get("message", "")
    user_email = state.get("user_email")
    
    print(f"[DEBUG] Message node - Processing: {message}")
    
    # Extract intent and entities in one step
    extraction_result = extract_intent_and_entities(message, user_email)
    
    intent = extraction_result.get("intent", "other")
    entities = extraction_result.get("entities", {})
    
    print(f"[DEBUG] Extracted - Intent: {intent}, Entities: {entities}")
    
    return {
        **state,
        "intent": intent,
        "entities": entities,
        "step": "decision"
    }


def decision_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Decision Node: Routes to appropriate action based on intent
    """
    intent = state.get("intent", "other")
    entities = state.get("entities", {})
    
    print(f"[DEBUG] Decision node - Intent: {intent}")
    
    # Check if we have required entities for the intent
    if intent == "book":
        # Check if we have required fields
        required = ["date", "time", "name", "email", "purpose"]
        missing = [f for f in required if not entities.get(f)]
        
        if missing:
            return {
                **state,
                "step": "response",
                "response": {
                    "status": "error",
                    "message": f"I need more information to book your appointment. Missing: {', '.join(missing)}"
                }
            }
        else:
            return {
                **state,
                "step": "book"
            }
    
    elif intent == "reschedule":
        # Check if we have old and new date/time
        required = ["old_date", "old_time", "date", "time"]
        missing = [f for f in required if not entities.get(f)]
        
        if missing:
            return {
                **state,
                "step": "response",
                "response": {
                    "status": "error",
                    "message": f"I need more information to reschedule. Please provide old date/time and new date/time. Missing: {', '.join(missing)}"
                }
            }
        else:
            return {
                **state,
                "step": "reschedule"
            }
    
    elif intent == "cancel":
        # Check if we have date and email
        required = ["date"]
        missing = [f for f in required if not entities.get(f)]
        
        if missing:
            return {
                **state,
                "step": "response",
                "response": {
                    "status": "error",
                    "message": f"I need more information to cancel. Please provide the date of the appointment. Missing: {', '.join(missing)}"
                }
            }
        else:
            return {
                **state,
                "step": "cancel"
            }
    
    elif intent == "list":
        return {
            **state,
            "step": "list"
        }
    
    else:
        return {
            **state,
            "step": "response",
            "response": {
                "status": "error",
                "message": "I didn't understand your request. Please specify if you want to book, reschedule, cancel, or list appointments."
            }
        }


def book_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Booking Node: Check availability, then book or suggest alternatives
    """
    entities = state.get("entities", {})
    user_email = state.get("user_email")  # Get user email from request
    
    day = entities.get("date", "")
    time = entities.get("time", "")
    name = entities.get("name", "")
    email = entities.get("email", "") or user_email  # Use email from entities or fallback to user_email
    purpose = entities.get("purpose", "General appointment")
    
    # Validate email
    if not email or not str(email).strip():
        return {
            **state,
            "step": "response",
            "response": {
                "status": "error",
                "message": "❌ Email is required to book an appointment. Please provide your email address."
            }
        }
    
    email = str(email).strip().lower()
    
    # Reject placeholder emails
    if email in ["user@example.com", "example@example.com", "test@test.com"]:
        return {
            **state,
            "step": "response",
            "response": {
                "status": "error",
                "message": "❌ Please provide a valid email address, not a placeholder email."
            }
        }
    
    print(f"[DEBUG] Book node - Day: {day}, Time: {time}, Name: {name}, Email: {email}")
    
    # First check availability
    availability = calendar_service.check_availability(day, time)
    
    if not availability.get("success"):
        return {
            **state,
            "step": "response",
            "response": {
                "status": "error",
                "message": f"❌ Error checking availability: {availability.get('error', 'Unknown error')}"
            }
        }
    
    if not availability.get("available"):
        # Slot is occupied, suggest alternatives
        suggestions = availability.get("suggestions", [])
        date_str = availability.get("date", day)
        
        message = f"⚠️ The {time} slot on {date_str} is already booked."
        if suggestions:
            message += f"\n\nSuggested alternative times:\n"
            for idx, sug_time in enumerate(suggestions, 1):
                message += f"{idx}. {sug_time}\n"
            message += "\nPlease choose one of these times or suggest another time."
        
        return {
            **state,
            "step": "response",
            "response": {
                "status": "conflict",
                "message": message,
                "date": date_str,
                "time": time,
                "suggestions": suggestions
            }
        }
    
    # Slot is free, book the appointment
    result = calendar_service.book_appointment(day, time, name, email, purpose)
    
    if result.get("success"):
        return {
            **state,
            "step": "response",
            "response": {
                "status": "booked",
                "message": f"✅ Your appointment has been booked for {result.get('date')} at {result.get('time')}.",
                "date": result.get("date"),
                "time": result.get("time"),
                "event_id": result.get("event_id")
            }
        }
    else:
        return {
            **state,
            "step": "response",
            "response": {
                "status": "error",
                "message": f"❌ Sorry, I couldn't book your appointment. {result.get('error', 'Unknown error')}"
            }
        }


def reschedule_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Reschedule Node: Find old appointment, check new slot, reschedule
    """
    entities = state.get("entities", {})
    user_email = state.get("user_email")  # Get user email from request
    
    old_date = entities.get("old_date", "")
    old_time = entities.get("old_time", "")
    new_date = entities.get("date", "")
    new_time = entities.get("time", "")
    email = entities.get("email", "") or user_email  # Use email from entities or fallback to user_email
    name = entities.get("name", "")
    
    # Validate email
    if not email or not str(email).strip():
        return {
            **state,
            "step": "response",
            "response": {
                "status": "error",
                "message": "❌ Email is required to reschedule an appointment. Please provide your email address."
            }
        }
    
    email = str(email).strip().lower()
    
    print(f"[DEBUG] Reschedule node - Old: {old_date} {old_time}, New: {new_date} {new_time}, Email: {email}")
    
    # Reschedule appointment
    result = calendar_service.reschedule_appointment(
        old_date, old_time, new_date, new_time, email, name
    )
    
    if result.get("success"):
        return {
            **state,
            "step": "response",
            "response": {
                "status": "rescheduled",
                "message": f"🔄 Your appointment has been moved from {result.get('old_date')} at {result.get('old_time')} to {result.get('new_date')} at {result.get('new_time')}.",
                "date": result.get("new_date"),
                "time": result.get("new_time"),
                "event_id": result.get("event_id")
            }
        }
    else:
        # Check if it's a conflict
        if result.get("suggestions"):
            suggestions = result.get("suggestions", [])
            message = f"⚠️ The new time slot is not available.\n\nSuggested alternative times:\n"
            for idx, sug_time in enumerate(suggestions, 1):
                message += f"{idx}. {sug_time}\n"
            message += "\nPlease choose one of these times or suggest another time."
            
            return {
                **state,
                "step": "response",
                "response": {
                    "status": "conflict",
                    "message": message,
                    "date": new_date,
                    "time": new_time,
                    "suggestions": suggestions
                }
            }
        else:
            return {
                **state,
                "step": "response",
                "response": {
                    "status": "error",
                    "message": f"❌ Sorry, I couldn't reschedule your appointment. {result.get('error', 'Unknown error')}"
                }
            }


def cancel_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Cancel Node: Find and cancel appointment
    """
    entities = state.get("entities", {})
    user_email = state.get("user_email")  # Get user email from request
    
    date = entities.get("date", "")
    email = entities.get("email", "") or user_email  # Use email from entities or fallback to user_email
    
    # Validate email
    if not email or not str(email).strip():
        return {
            **state,
            "step": "response",
            "response": {
                "status": "error",
                "message": "❌ Email is required to cancel an appointment. Please provide your email address."
            }
        }
    
    email = str(email).strip().lower()
    
    print(f"[DEBUG] Cancel node - Date: {date}, Email: {email}")
    
    # Cancel appointment
    result = calendar_service.cancel_appointment(email, date)
    
    if result.get("success"):
        return {
            **state,
            "step": "response",
            "response": {
                "status": "canceled",
                "message": f"❌ Your appointment for {result.get('date')} at {result.get('time')} has been canceled.",
                "date": result.get("date"),
                "time": result.get("time"),
                "event_id": result.get("event_id")
            }
        }
    else:
        return {
            **state,
            "step": "response",
            "response": {
                "status": "error",
                "message": f"❌ {result.get('error', 'No appointment found for that time.')}"
            }
        }


def list_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    List Node: List all appointments
    """
    result = calendar_service.list_appointments()
    
    if result.get("success"):
        appointments = result.get("appointments", [])
        
        if not appointments:
            message = "📅 You don't have any appointments scheduled."
        else:
            message = f"📅 Here are all your appointments ({len(appointments)} total):\n\n"
            for idx, apt in enumerate(appointments, 1):
                date_str = apt.get("date", "N/A")
                time_str = apt.get("time", "N/A")
                name = apt.get("name", "Unknown")
                email = apt.get("email", "N/A")
                purpose = apt.get("purpose", "General")
                
                message += f"{idx}. 👤 {name}\n"
                message += f"   📧 {email}\n"
                message += f"   📅 {date_str} at ⏰ {time_str}\n"
                message += f"   📝 {purpose}\n\n"
        
        return {
            **state,
            "step": "response",
            "response": {
                "status": "listed",
                "message": message,
                "appointments": appointments,
                "count": len(appointments)
            }
        }
    else:
        return {
            **state,
            "step": "response",
            "response": {
                "status": "error",
                "message": f"❌ Sorry, I couldn't retrieve your appointments. {result.get('error', 'Unknown error')}"
            }
        }


def response_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Response Node: Format final response
    """
    response = state.get("response", {})
    
    return {
        **state,
        "step": "completed",
        "final_response": response
    }
