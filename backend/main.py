"""
FastAPI Main Application
"""
import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from graph.workflow import process_appointment_request

# Load environment variables
env_path = Path(__file__).parent / '.env'
load_dotenv(dotenv_path=env_path)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan events"""
    print("✅ LangGraph workflow ready")
    yield
    print("👋 Shutting down...")


app = FastAPI(
    title="AI Appointment Booking System",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AppointmentRequest(BaseModel):
    message: str
    user_email: str = None


class AppointmentResponse(BaseModel):
    status: str
    message: str
    date: str = None
    time: str = None
    event_id: str = None
    suggestions: list = None
    appointments: list = None
    count: int = None


@app.get("/")
async def root():
    return {
        "message": "AI Appointment Booking System",
        "version": "1.0.0",
        "endpoint": "POST /api/appointment/message"
    }


@app.post("/api/appointment/message", response_model=AppointmentResponse)
async def appointment_message_endpoint(request: AppointmentRequest):
    """
    Main appointment endpoint
    Processes appointment requests: book, reschedule, or cancel
    """
    try:
        result = process_appointment_request(request.message, request.user_email)
        return AppointmentResponse(**result)
    except Exception as e:
        return AppointmentResponse(
            status="error",
            message=f"An error occurred: {str(e)}"
        )


# Keep old endpoint for backward compatibility
@app.post("/api/appointment", response_model=AppointmentResponse)
async def appointment_endpoint(request: AppointmentRequest):
    """
    Legacy endpoint (backward compatibility)
    """
    try:
        result = process_appointment_request(request.message, request.user_email)
        return AppointmentResponse(**result)
    except Exception as e:
        return AppointmentResponse(
            status="error",
            message=f"An error occurred: {str(e)}"
        )


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    print(f"🚀 Starting AI Appointment Backend on http://localhost:{port}")
    print(f"📝 Endpoint: POST /api/appointment")
    uvicorn.run(app, host="0.0.0.0", port=port)

