"""
Session Manager
Stores conversation state
"""
from typing import Dict, List
from datetime import datetime

# In-memory session storage
sessions: Dict[str, Dict] = {}


def get_session(session_id: str) -> Dict:
    """Get or create session"""
    if session_id not in sessions:
        sessions[session_id] = {
            "collected_data": {},
            "conversation_history": [],
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
    return sessions[session_id]


def update_session(session_id: str, updates: Dict):
    """Update session data"""
    session = get_session(session_id)
    session.update(updates)
    session["updated_at"] = datetime.now().isoformat()
    sessions[session_id] = session


def add_to_history(session_id: str, role: str, content: str):
    """Add message to conversation history"""
    session = get_session(session_id)
    session["conversation_history"].append({
        "role": role,
        "content": content,
        "timestamp": datetime.now().isoformat()
    })
    # Keep only last 20 messages
    if len(session["conversation_history"]) > 20:
        session["conversation_history"] = session["conversation_history"][-20:]
    update_session(session_id, session)


def clear_session(session_id: str):
    """Clear session data"""
    if session_id in sessions:
        del sessions[session_id]

