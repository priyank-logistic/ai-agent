# AI Appointment Booking Backend

Conversational appointment booking system using Groq LLM, LangGraph, and Google Calendar.

## Features

- 💬 **Conversational AI**: Uses Groq LLM to chat with users naturally
- 📅 **Google Calendar Integration**: Books appointments directly to calendar
- 🔄 **LangGraph Workflow**: Manages conversation flow
- 📝 **Information Collection**: Collects day, time, name, email, purpose

## Setup

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Environment Variables

Create `.env` file:

```
GROQ_API_KEY=your-groq-api-key-here
PORT=8000
```

### 3. Google Calendar Setup (Optional)

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project
3. Enable Google Calendar API
4. Create OAuth 2.0 credentials
5. Download as `credential.json` and place in `backend/` directory
6. On first run, browser will open for authentication

## Run

```bash
python main.py
```

Or:

```bash
uvicorn main:app --reload --port 8000
```

## API Endpoint

### POST `/api/appointment`

**Request:**
```json
{
  "message": "I want to book an appointment",
  "session_id": "session_123"
}
```

**Response:**
```json
{
  "status": "collecting",
  "message": "What date would you like for your appointment?"
}
```

## How It Works

1. User sends message
2. LangGraph workflow processes through nodes:
   - **Input Node**: Initializes session
   - **Chat Node**: Uses Groq LLM to chat and collect info (day, time, name, email, purpose)
   - **Book Node**: Books appointment in Google Calendar when all info is collected
   - **Output Node**: Returns response
3. System keeps chatting until all 5 pieces of information are collected
4. Once complete, books appointment in Google Calendar

## Flow

```
User: "I want to book an appointment"
AI: "What date would you like?"
User: "Tomorrow"
AI: "What time would you prefer?"
User: "3 PM"
AI: "May I have your name?"
User: "John"
AI: "What's your email?"
User: "john@example.com"
AI: "What's the purpose?"
User: "Consultation"
AI: "✅ Appointment confirmed!"
```

