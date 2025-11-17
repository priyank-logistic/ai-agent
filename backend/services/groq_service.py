"""
Groq LLM Service
"""
import os
import json
import re
from pathlib import Path
from datetime import datetime, timedelta
from dotenv import load_dotenv
from groq import Groq

env_path = Path(__file__).parent.parent / '.env'
load_dotenv(dotenv_path=env_path)

_groq_client = None


def get_groq_client():
    """Get or create Groq client"""
    global _groq_client
    if _groq_client is None:
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key:
            raise ValueError("GROQ_API_KEY environment variable is not set")
        _groq_client = Groq(api_key=api_key)
    return _groq_client


def extract_email_from_message(message: str) -> str:
    """Extract email address from message using regex"""
    # Email regex pattern
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    matches = re.findall(email_pattern, message)
    if matches:
        # Return first valid email (not a placeholder)
        for email in matches:
            email_lower = email.lower()
            if email_lower not in ["user@example.com", "example@example.com", "test@test.com"]:
                return email
    return None


def extract_intent_and_entities(user_message: str, user_email: str = None) -> dict:
    """
    Extract intent and entities from user message in one step
    Returns: {"intent": "book|reschedule|cancel|other", "entities": {...}}
    """
    client = get_groq_client()
    
    today = datetime.now().strftime('%Y-%m-%d')
    tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
    
    user_email_context = f"\nUser's email (if not mentioned in message): {user_email}" if user_email else ""
    
    system_prompt = """You are an assistant that classifies user messages for appointment management.
Detect if the intent is book, reschedule, or cancel. Extract details: name, email, date, time, purpose.
Return ONLY valid JSON with intent and entities."""
    
    user_prompt = f"""Analyze this user message: "{user_message}"
{user_email_context}

Today is {today}, tomorrow is {tomorrow}.

Extract intent and entities. Return JSON in this format:
{{
    "intent": "book|reschedule|cancel|other",
    "entities": {{
        "name": "person's name if mentioned",
        "email": "email address if mentioned (use provided user_email if not mentioned)",
        "date": "date/day if mentioned (convert to YYYY-MM-DD format if specific date, keep relative dates as-is)",
        "time": "time if mentioned (convert to HH:MM 24-hour format if possible)",
        "purpose": "purpose/reason if mentioned",
        "old_date": "old date for reschedule if mentioned",
        "old_time": "old time for reschedule if mentioned"
    }}
}}

Intents:
- "book": User wants to book/schedule/create a new appointment
- "reschedule": User wants to change/modify/reschedule an existing appointment  
- "cancel": User wants to cancel/delete/remove an appointment
- "other": General questions or other requests

Return ONLY valid JSON, no other text:"""
    
    completion = client.chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.1,
        max_completion_tokens=300,
        stream=False
    )
    
    response = completion.choices[0].message.content.strip()
    
    # Clean JSON response
    if response.startswith("```"):
        response = response.split("```")[1]
        if response.startswith("json"):
            response = response[4:]
    response = response.strip()
    
    if "{" in response and "}" in response:
        start = response.find("{")
        end = response.rfind("}") + 1
        response = response[start:end]
    
    try:
        result = json.loads(response)
        
        # Extract email from message if not in entities
        entities = result.get("entities", {})
        if "entities" not in result:
            result["entities"] = entities
        
        # Try to get email from entities, message, or user_email (in that order)
        email = entities.get("email")
        if not email:
            # Try extracting from message
            email = extract_email_from_message(user_message)
        if not email and user_email:
            # Use provided user_email as fallback
            email = user_email
        
        # Set email in entities if found
        if email:
            result["entities"]["email"] = email
        
        # Validate intent
        valid_intents = ["book", "reschedule", "cancel", "other", "list"]
        intent = result.get("intent", "other").lower()
        if intent not in valid_intents:
            # Check for keywords
            if any(word in user_message.lower() for word in ["display", "show", "view", "see", "list", "all appointments"]):
                intent = "list"
            elif any(word in user_message.lower() for word in ["book", "schedule", "create", "new appointment"]):
                intent = "book"
            elif any(word in user_message.lower() for word in ["reschedule", "change", "modify", "move"]):
                intent = "reschedule"
            elif any(word in user_message.lower() for word in ["cancel", "delete", "remove"]):
                intent = "cancel"
            else:
                intent = "other"
        
        result["intent"] = intent
        print(f"[DEBUG] Extracted intent: {intent}, entities: {result.get('entities', {})}")
        return result
    except Exception as e:
        print(f"Error parsing intent and entities: {e}")
        print(f"Response was: {response}")
        # Fallback: try to detect intent
        return {
            "intent": "other",
            "entities": {}
        }


def detect_intent(user_message: str) -> str:
    """
    Detect user intent from message
    Returns: "book", "list", "reschedule", "cancel", or "other"
    """
    client = get_groq_client()
    
    system_prompt = """You are an intent classifier. Classify the user's intent and return ONLY one word: "book", "list", "reschedule", "cancel", or "other"."""
    
    user_prompt = f"""Classify the intent of this user message: "{user_message}"

Intents:
- "book": User wants to book/schedule/create a new appointment
- "list": User wants to see/view/display/show all appointments or their appointments
- "reschedule": User wants to change/modify/reschedule an existing appointment
- "cancel": User wants to cancel/delete/remove an appointment
- "other": General questions or other requests

Return ONLY one word (book, list, reschedule, cancel, or other), no other text:"""
    
    completion = client.chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.1,
        max_completion_tokens=10,
        stream=False
    )
    
    raw_intent = completion.choices[0].message.content.strip().lower()
    print(f"[DEBUG] Raw intent response: '{raw_intent}'")
    
    # Extract intent - handle cases where LLM might return extra text
    intent = raw_intent
    valid_intents = ["book", "list", "reschedule", "cancel", "other"]
    
    # Check if any valid intent is in the response
    for valid_intent in valid_intents:
        if valid_intent in intent:
            intent = valid_intent
            break
    else:
        # If no valid intent found, check for keywords
        if any(word in intent for word in ["display", "show", "view", "see", "list", "all appointments"]):
            intent = "list"
        elif any(word in intent for word in ["book", "schedule", "create", "new appointment"]):
            intent = "book"
        elif any(word in intent for word in ["reschedule", "change", "modify", "update"]):
            intent = "reschedule"
        elif any(word in intent for word in ["cancel", "delete", "remove"]):
            intent = "cancel"
        else:
            # Default to "book" if unclear
            intent = "book"
    
    print(f"[DEBUG] Detected intent: {intent} (from raw: '{raw_intent}')")
    return intent


def chat_with_user(user_message: str, conversation_history: list = None, collected_data: dict = None) -> str:
    """
    Chat with user to collect appointment information
    Collects: day, time, name, email, purpose
    """
    client = get_groq_client()
    
    if conversation_history is None:
        conversation_history = []
    
    if collected_data is None:
        collected_data = {}
    
    # Check what information is still needed
    required_fields = {
        "day": collected_data.get("day"),
        "time": collected_data.get("time"),
        "name": collected_data.get("name"),
        "email": collected_data.get("email"),
        "purpose": collected_data.get("purpose")
    }
    
    missing_fields = [field for field, value in required_fields.items() if not value]
    
    # Build conversation context
    history_text = ""
    if conversation_history:
        history_text = "\n\nPrevious conversation:\n"
        for msg in conversation_history[-10:]:  # Last 10 messages
            role = msg.get("role", "user")
            content = msg.get("content", "")
            history_text += f"{role.capitalize()}: {content}\n"
    
    # Build collected data summary
    collected_text = ""
    if collected_data:
        collected_text = "\n\nInformation collected so far:\n"
        for key, value in collected_data.items():
            if value:
                collected_text += f"- {key}: {value}\n"
    
    # System prompt
    system_prompt = """You are a friendly AI appointment booking assistant. Your job is to have a natural conversation with the user and collect the following information for booking an appointment:

1. **day** - The date/day for the appointment (e.g., "tomorrow", "next Monday", "2025-11-15")
2. **time** - The time for the appointment (e.g., "3 PM", "15:00", "afternoon")
3. **name** - The person's name
4. **email** - The person's email address
5. **purpose** - The reason/purpose of the appointment (e.g., "consultation", "meeting", "discussion")

Guidelines:
- Have a friendly, conversational tone
- Ask ONE question at a time based on what's missing
- If the user provides information, acknowledge it naturally
- Extract information from their responses even if they provide multiple pieces at once
- Be patient and helpful
- Once you have all 5 pieces of information, confirm the appointment details with the user

IMPORTANT: Only ask for missing information. If all information is collected, confirm the appointment details."""
    
    # User prompt
    if missing_fields:
        missing_info_text = f"Missing information: {', '.join(missing_fields)}. Ask for the NEXT missing piece (one at a time)."
    else:
        missing_info_text = "All information collected! Confirm the appointment details with the user."
    
    user_prompt = f"""User said: "{user_message}"
{collected_text}
{history_text}

{missing_info_text}

Instructions:
- If this is the first message and user wants to book, greet them and ask for the FIRST missing piece (day/date)
- If information is still missing, acknowledge what they provided and ask for the NEXT missing piece
- Ask ONE question at a time
- Be friendly and conversational
- If all 5 pieces (day, time, name, email, purpose) are collected, confirm the appointment details

Respond naturally as if you're having a friendly conversation. Don't use JSON format, just chat naturally."""
    
    # Call Groq API
    messages = [{"role": "system", "content": system_prompt}]
    
    # Add conversation history
    for msg in conversation_history[-5:]:  # Last 5 for context
        messages.append({
            "role": msg.get("role", "user"),
            "content": msg.get("content", "")
        })
    
    # Add current user message
    messages.append({"role": "user", "content": user_prompt})
    
    completion = client.chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        messages=messages,
        temperature=1,
        max_completion_tokens=1024,
        top_p=1,
        stream=False,
        stop=None
    )
    
    response = completion.choices[0].message.content.strip()
    return response


def chat_for_cancel(user_message: str, conversation_history: list = None, collected_data: dict = None) -> str:
    """
    Chat with user to collect cancellation information
    Collects: email, day (date)
    """
    client = get_groq_client()
    
    if conversation_history is None:
        conversation_history = []
    
    if collected_data is None:
        collected_data = {}
    
    # Check what information is still needed for cancellation
    required_fields = {
        "email": collected_data.get("email"),
        "day": collected_data.get("day")
    }
    
    missing_fields = [field for field, value in required_fields.items() if not value]
    
    # Build conversation context
    history_text = ""
    if conversation_history:
        history_text = "\n\nPrevious conversation:\n"
        for msg in conversation_history[-10:]:  # Last 10 messages
            role = msg.get("role", "user")
            content = msg.get("content", "")
            history_text += f"{role.capitalize()}: {content}\n"
    
    # Build collected data summary
    collected_text = ""
    if collected_data:
        collected_text = "\n\nInformation collected so far:\n"
        for key, value in collected_data.items():
            if value:
                collected_text += f"- {key}: {value}\n"
    
    # System prompt for cancellation
    system_prompt = """You are a friendly AI appointment assistant helping to cancel an appointment. Your job is to collect the following information:

1. **email** - The email address used when booking the appointment
2. **day** - The date/day of the appointment to cancel (e.g., "tomorrow", "2025-11-15", "next Monday")

Guidelines:
- Have a friendly, conversational tone
- Ask ONE question at a time based on what's missing
- If the user provides information, acknowledge it naturally
- Extract information from their responses even if they provide multiple pieces at once
- Be patient and helpful
- Once you have both email and date, confirm the cancellation details with the user

IMPORTANT: Only ask for missing information. If all information is collected, confirm the cancellation details."""
    
    # User prompt
    if missing_fields:
        missing_info_text = f"Missing information: {', '.join(missing_fields)}. Ask for the NEXT missing piece (one at a time)."
    else:
        missing_info_text = "All information collected! Confirm the cancellation details with the user."
    
    user_prompt = f"""User said: "{user_message}"
{collected_text}
{history_text}

{missing_info_text}

Instructions:
- If this is the first message and user wants to cancel, greet them and ask for the FIRST missing piece (email or date)
- If information is still missing, acknowledge what they provided and ask for the NEXT missing piece
- Ask ONE question at a time
- Be friendly and conversational
- If both email and day/date are collected, confirm the cancellation details

Respond naturally as if you're having a friendly conversation. Don't use JSON format, just chat naturally."""
    
    # Call Groq API
    messages = [{"role": "system", "content": system_prompt}]
    
    # Add conversation history
    for msg in conversation_history[-5:]:  # Last 5 for context
        messages.append({
            "role": msg.get("role", "user"),
            "content": msg.get("content", "")
        })
    
    # Add current user message
    messages.append({"role": "user", "content": user_prompt})
    
    completion = client.chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        messages=messages,
        temperature=1,
        max_completion_tokens=1024,
        top_p=1,
        stream=False,
        stop=None
    )
    
    response = completion.choices[0].message.content.strip()
    return response


def extract_appointment_info(user_message: str, collected_data: dict = None) -> dict:
    """
    Extract appointment information from user message
    Returns updated collected_data with new information
    """
    if collected_data is None:
        collected_data = {}
    
    client = get_groq_client()
    
    today = datetime.now().strftime('%Y-%m-%d')
    tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
    
    system_prompt = """You are an information extractor. Extract appointment details from the user's message and return ONLY valid JSON."""
    
    user_prompt = f"""Extract appointment information from this message: "{user_message}"

Current collected data: {collected_data}

Today is {today}, tomorrow is {tomorrow}.

Extract and return JSON with these fields (only include fields that are clearly mentioned in the message):
{{
    "day": "date/day if mentioned (keep as user said: 'tomorrow', 'next Monday', or convert to YYYY-MM-DD if specific date)",
    "time": "time if mentioned (keep as user said: '3 PM', '15:00', 'afternoon', etc. - don't convert)",
    "name": "person's name if mentioned",
    "email": "email address if mentioned",
    "purpose": "purpose/reason if mentioned"
}}

IMPORTANT:
- For day: Keep relative dates like "tomorrow", "next Monday" as-is. Only convert specific dates to YYYY-MM-DD.
- For time: Keep as user said - "3 PM", "15:00", "afternoon" etc. Don't convert formats.
- Only extract fields that are clearly mentioned in the message.
- If a field is not mentioned, don't include it in the JSON.

Return ONLY valid JSON, no other text:"""
    
    completion = client.chat.completions.create(
        model="meta-llama/llama-4-scout-17b-16e-instruct",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.1,
        max_completion_tokens=200,
        stream=False
    )
    
    response = completion.choices[0].message.content.strip()
    
    # Clean JSON response
    if response.startswith("```"):
        response = response.split("```")[1]
        if response.startswith("json"):
            response = response[4:]
    response = response.strip()
    
    if "{" in response and "}" in response:
        start = response.find("{")
        end = response.rfind("}") + 1
        response = response[start:end]
    
    try:
        extracted = json.loads(response)
        # Update collected_data with new information
        for key, value in extracted.items():
            if value and value not in ["", "null", "None", None]:
                # Clean the value
                if isinstance(value, str):
                    value = value.strip()
                if value:  # Only add if not empty after strip
                    collected_data[key] = value
        return collected_data
    except Exception as e:
        print(f"Error parsing extracted info: {e}")
        print(f"Response was: {response}")
        return collected_data

