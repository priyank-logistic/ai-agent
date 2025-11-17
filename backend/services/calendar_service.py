"""
Google Calendar Service
"""
import os
import json
from pathlib import Path
from datetime import datetime, timedelta
from dateutil import parser as date_parser
from dateutil import tz
from typing import Optional, List, Dict

try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    GOOGLE_CALENDAR_AVAILABLE = True
except ImportError:
    GOOGLE_CALENDAR_AVAILABLE = False
    Request = None
    print("Warning: Google Calendar libraries not installed.")


class CalendarService:
    """Google Calendar service wrapper"""
    
    def __init__(self):
        self.service = None
        self._initialize_service()
        self._bookings_file = Path(__file__).parent.parent / 'bookings.json'
        self._ensure_bookings_file()
    
    def _ensure_bookings_file(self):
        """Ensure bookings.json file exists"""
        if not self._bookings_file.exists():
            with open(self._bookings_file, 'w') as f:
                json.dump({}, f, indent=2)
    
    def _load_bookings(self) -> Dict:
        """Load bookings from JSON file"""
        try:
            if self._bookings_file.exists():
                with open(self._bookings_file, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            print(f"Error loading bookings: {e}")
            return {}
    
    def _save_bookings(self, bookings: Dict):
        """Save bookings to JSON file"""
        try:
            with open(self._bookings_file, 'w') as f:
                json.dump(bookings, f, indent=2)
        except Exception as e:
            print(f"Error saving bookings: {e}")
    
    def _check_booking_conflict(self, date_str: str, time_str: str, email: str = None) -> bool:
        """Check if a time slot is already booked in JSON file (by time or by email)"""
        bookings = self._load_bookings()
        date_key = date_str  # YYYY-MM-DD format
        time_key = time_str  # HH:MM format
        
        if date_key in bookings:
            if time_key in bookings[date_key]:
                # If email provided, check if same email is trying to book same slot
                if email:
                    existing_email = bookings[date_key][time_key].get("email", "").lower()
                    if existing_email == email.lower():
                        return True  # Same email trying to book same slot
                # Time slot is already booked by anyone
                return True
        return False
    
    def _add_booking(self, date_str: str, time_str: str, event_id: str, name: str, email: str):
        """Add a booking to JSON file"""
        bookings = self._load_bookings()
        date_key = date_str
        time_key = time_str
        
        if date_key not in bookings:
            bookings[date_key] = {}
        
        bookings[date_key][time_key] = {
            "event_id": event_id,
            "name": name,
            "email": email,
            "booked_at": datetime.now().isoformat()
        }
        
        self._save_bookings(bookings)
    
    def _remove_booking(self, date_str: str, time_str: str):
        """Remove a booking from JSON file"""
        bookings = self._load_bookings()
        date_key = date_str
        time_key = time_str
        
        if date_key in bookings and time_key in bookings[date_key]:
            del bookings[date_key][time_key]
            # Remove date key if no more bookings for that date
            if not bookings[date_key]:
                del bookings[date_key]
            self._save_bookings(bookings)
    
    def _initialize_service(self):
        """Initialize Google Calendar service"""
        if not GOOGLE_CALENDAR_AVAILABLE:
            return
        
        # Try both credential.json and credentials.json
        base_path = Path(__file__).parent.parent
        credentials_path = base_path / 'credential.json'
        if not credentials_path.exists():
            credentials_path = base_path / 'credentials.json'
        
        token_path = base_path / 'token.json'
        
        if not credentials_path.exists():
            print("Warning: credential.json or credentials.json not found. Google Calendar features disabled.")
            return
        
        try:
            creds = None
            if token_path.exists():
                with open(token_path, 'r') as token:
                    creds = Credentials.from_authorized_user_info(json.load(token))
            
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token and Request:
                    creds.refresh(Request())
                else:
                    flow = InstalledAppFlow.from_client_secrets_file(
                        str(credentials_path),
                        ['https://www.googleapis.com/auth/calendar']
                    )
                    creds = flow.run_local_server(port=0)
                
                with open(token_path, 'w') as token:
                    token.write(creds.to_json())
            
            self.service = build('calendar', 'v3', credentials=creds)
        except Exception as e:
            print(f"Error setting up Google Calendar: {e}")
            self.service = None
    
    def book_appointment(self, day: str, time: str, name: str, email: str, purpose: str) -> Dict:
        """
        Book appointment in Google Calendar
        
        Args:
            day: Date in YYYY-MM-DD format or relative date
            time: Time in HH:MM format
            name: Client name
            email: Client email
            purpose: Appointment purpose
        
        Returns:
            Dict with success status and event details
        """
        if not self.service:
            return {"success": False, "error": "Calendar service not available"}
        
        # Validate inputs
        if not day or not str(day).strip():
            return {"success": False, "error": "Date is required"}
        if not time or not str(time).strip():
            return {"success": False, "error": "Time is required"}
        
        try:
            # Parse date
            day_str = str(day).strip()
            day_lower = day_str.lower()
            
            if day_lower in ["tomorrow", "next day"]:
                parsed_date = (datetime.now() + timedelta(days=1)).date()
            elif day_lower.startswith("next "):
                # Simple handling for "next Monday" etc
                parsed_date = datetime.now().date() + timedelta(days=7)
            else:
                # Try parsing as date
                try:
                    parsed_date = date_parser.parse(day_str).date()
                except:
                    # If parsing fails, try common formats
                    try:
                        parsed_date = datetime.strptime(day_str, "%Y-%m-%d").date()
                    except:
                        # Default to tomorrow if can't parse
                        parsed_date = (datetime.now() + timedelta(days=1)).date()
        except Exception as e:
            print(f"Error parsing date '{day}': {e}")
            return {"success": False, "error": f"Invalid date format: {day}"}
        
        try:
            # Parse time
            time_str = str(time).strip()
            time_clean = time_str
            
            if "pm" in time_clean.lower() or "am" in time_clean.lower():
                # Try 12-hour format
                try:
                    time_obj = datetime.strptime(time_clean, "%I:%M %p").time()
                except:
                    try:
                        time_obj = datetime.strptime(time_clean, "%I %p").time()
                    except:
                        time_obj = datetime.strptime("15:00", "%H:%M").time()
            else:
                # Try 24-hour format
                try:
                    time_obj = datetime.strptime(time_clean, "%H:%M").time()
                except:
                    try:
                        # Try without colon
                        if len(time_clean) == 4:
                            time_obj = datetime.strptime(time_clean, "%H%M").time()
                        else:
                            time_obj = datetime.strptime("15:00", "%H:%M").time()
                    except:
                        time_obj = datetime.strptime("15:00", "%H:%M").time()
        except Exception as e:
            print(f"Error parsing time '{time}': {e}")
            return {"success": False, "error": f"Invalid time format: {time}"}
        
        # Validate and normalize email
        if not email or not str(email).strip():
            return {"success": False, "error": "Email is required to book an appointment"}
        
        email = str(email).strip().lower()
        
        # Reject placeholder/default emails
        if email in ["user@example.com", "example@example.com", "test@test.com", ""]:
            return {"success": False, "error": "Please provide a valid email address"}
        
        # Validate date and time - block past dates and past times for today
        # Use timezone-aware datetime for accurate comparison
        kolkata_tz = tz.gettz('Asia/Kolkata')
        now_kolkata = datetime.now(kolkata_tz)
        today = now_kolkata.date()
        current_time = now_kolkata.time()
        
        # Check if date is in the past
        if parsed_date < today:
            return {
                "success": False,
                "error": f"Cannot book appointments in the past. Please choose today ({today.isoformat()}) or a future date.",
                "date": parsed_date.isoformat(),
                "time": time_obj.strftime("%H:%M")
            }
        
        # If booking for today, check if time is in the future
        if parsed_date == today:
            # Compare times - if time is less than or equal to current time, it's in the past
            if time_obj <= current_time:
                return {
                    "success": False,
                    "error": f"Cannot book appointments in the past. Please choose a future time. Current time is {current_time.strftime('%H:%M')}.",
                    "date": parsed_date.isoformat(),
                    "time": time_obj.strftime("%H:%M")
                }
        
        # Format date and time strings for JSON check
        date_str = parsed_date.isoformat()  # YYYY-MM-DD
        time_str = time_obj.strftime("%H:%M")  # HH:MM
        
        # Check JSON file FIRST - this is the primary conflict check (checks time slot and email)
        if self._check_booking_conflict(date_str, time_str, email):
            return {
                "success": False,
                "error": "This time slot is already booked. Please choose a different time.",
                "conflict": True,
                "date": date_str,
                "time": time_str
            }
        
        # Combine date and time with timezone awareness
        kolkata_tz = tz.gettz('Asia/Kolkata')
        start_dt = datetime.combine(parsed_date, time_obj)
        start_dt = start_dt.replace(tzinfo=kolkata_tz)
        end_dt = start_dt + timedelta(hours=1)
        
        # Optional: Also check FreeBusy API as secondary check (non-blocking)
        # Since JSON check is primary, we continue even if FreeBusy fails
        if self.service:
            try:
                # Convert to UTC for FreeBusy API (it requires UTC times)
                start_dt_utc = start_dt.astimezone(tz.UTC)
                end_dt_utc = end_dt.astimezone(tz.UTC)
                
                # Format as RFC3339 for Google Calendar API (YYYY-MM-DDTHH:MM:SSZ)
                time_min_str = start_dt_utc.strftime('%Y-%m-%dT%H:%M:%SZ')
                time_max_str = end_dt_utc.strftime('%Y-%m-%dT%H:%M:%SZ')
                
                # Correct FreeBusy API call - pass body as parameter
                freebusy_body = {
                    "timeMin": time_min_str,
                    "timeMax": time_max_str,
                    "items": [{"id": "primary"}]
                }
                freebusy = self.service.freebusy().query(body=freebusy_body).execute()
                
                print(f"[DEBUG] FreeBusy query - timeMin: {time_min_str}, timeMax: {time_max_str}")
                print(f"[DEBUG] FreeBusy response: {freebusy}")
                
                busy_slots = freebusy.get("calendars", {}).get("primary", {}).get("busy", [])
                
                print(f"[DEBUG] Busy slots found: {busy_slots}")
                
                if busy_slots:
                    return {
                        "success": False,
                        "error": "Slot already booked",
                        "conflict": True,
                        "date": date_str,
                        "time": time_str
                    }
            except Exception as conflict_check_error:
                # Non-blocking: Just log the error and continue with booking
                # JSON check is the primary method, so we proceed
                print(f"[WARNING] FreeBusy check failed (non-blocking): {conflict_check_error}")
                # Continue with booking since JSON check already passed
        
        # Create event (remove timezone from isoformat since we specify timeZone separately)
        event = {
            'summary': f'Appointment: {name} - {purpose}',
            'description': f'Client: {name}\nEmail: {email}\nPurpose: {purpose}',
            'start': {
                'dateTime': start_dt.replace(tzinfo=None).isoformat(),
                'timeZone': 'Asia/Kolkata',
            },
            'end': {
                'dateTime': end_dt.replace(tzinfo=None).isoformat(),
                'timeZone': 'Asia/Kolkata',
            },
            'transparency': 'opaque',
        }
        
        if email:
            event['attendees'] = [{'email': email}]
        
        try:
            created_event = self.service.events().insert(calendarId='primary', body=event).execute()
            
            # Add booking to JSON file
            event_id = created_event.get('id')
            self._add_booking(date_str, time_str, event_id, name, email)
            
            return {
                "success": True,
                "event_id": event_id,
                "event": created_event,
                "date": date_str,
                "time": time_str
            }
        except Exception as e:
            print(f"Error booking appointment: {e}")
            return {"success": False, "error": str(e)}
    
    def check_availability(self, day: str, time: str) -> Dict:
        """
        Check if a time slot is available
        
        Args:
            day: Date in YYYY-MM-DD format or relative date
            time: Time in HH:MM format
        
        Returns:
            Dict with available status and suggested times if conflict
        """
        if not self.service:
            return {"success": False, "error": "Calendar service not available", "available": False}
        
        try:
            # Parse date
            day_str = str(day).strip()
            day_lower = day_str.lower()
            
            if day_lower in ["tomorrow", "next day"]:
                parsed_date = (datetime.now() + timedelta(days=1)).date()
            elif day_lower.startswith("next "):
                parsed_date = datetime.now().date() + timedelta(days=7)
            else:
                try:
                    parsed_date = date_parser.parse(day_str).date()
                except:
                    try:
                        parsed_date = datetime.strptime(day_str, "%Y-%m-%d").date()
                    except:
                        return {"success": False, "error": f"Invalid date format: {day}", "available": False}
            
            # Parse time
            time_str = str(time).strip()
            time_clean = time_str
            
            if "pm" in time_clean.lower() or "am" in time_clean.lower():
                try:
                    time_obj = datetime.strptime(time_clean, "%I:%M %p").time()
                except:
                    try:
                        time_obj = datetime.strptime(time_clean, "%I %p").time()
                    except:
                        return {"success": False, "error": f"Invalid time format: {time}", "available": False}
            else:
                try:
                    time_obj = datetime.strptime(time_clean, "%H:%M").time()
                except:
                    try:
                        if len(time_clean) == 4:
                            time_obj = datetime.strptime(time_clean, "%H%M").time()
                        else:
                            return {"success": False, "error": f"Invalid time format: {time}", "available": False}
                    except:
                        return {"success": False, "error": f"Invalid time format: {time}", "available": False}
            
            # Check time window (requested time to +1 hour)
            start_dt = datetime.combine(parsed_date, time_obj)
            end_dt = start_dt + timedelta(hours=1)
            
            # Check for conflicts
            time_min = start_dt.isoformat() + 'Z'
            time_max = end_dt.isoformat() + 'Z'
            
            events_result = self.service.events().list(
                calendarId='primary',
                timeMin=time_min,
                timeMax=time_max,
                maxResults=10,
                singleEvents=True,
                orderBy='startTime'
            ).execute()
            
            events = events_result.get('items', [])
            
            # Filter appointment events
            conflicts = [e for e in events if 'Appointment:' in e.get('summary', '') or 'appointment' in e.get('summary', '').lower()]
            
            if conflicts:
                # Slot is occupied, suggest alternatives
                suggested_times = []
                base_time = time_obj
                
                # Suggest +30 minutes
                suggested_time_1 = (datetime.combine(parsed_date, base_time) + timedelta(minutes=30)).time()
                suggested_times.append(suggested_time_1.strftime("%H:%M"))
                
                # Suggest +60 minutes
                suggested_time_2 = (datetime.combine(parsed_date, base_time) + timedelta(hours=1)).time()
                suggested_times.append(suggested_time_2.strftime("%H:%M"))
                
                return {
                    "success": True,
                    "available": False,
                    "suggestions": suggested_times,
                    "date": parsed_date.isoformat(),
                    "time": time_obj.strftime("%H:%M")
                }
            else:
                return {
                    "success": True,
                    "available": True,
                    "date": parsed_date.isoformat(),
                    "time": time_obj.strftime("%H:%M")
                }
        
        except Exception as e:
            print(f"Error checking availability: {e}")
            return {"success": False, "error": str(e), "available": False}
    
    def reschedule_appointment(self, old_date: str, old_time: str, new_date: str, new_time: str, email: str = None, name: str = None) -> Dict:
        """
        Reschedule an appointment
        
        Args:
            old_date: Old appointment date
            old_time: Old appointment time
            new_date: New appointment date
            new_time: New appointment time
            email: Optional email to find appointment
            name: Optional name to find appointment
        
        Returns:
            Dict with success status
        """
        if not self.service:
            return {"success": False, "error": "Calendar service not available"}
        
        try:
            # Find the old appointment
            if email:
                find_result = self.find_appointment_by_email_date(email, old_date)
            else:
                # Try to find by date/time only
                find_result = {"success": False, "error": "Email required to find appointment"}
            
            if not find_result.get("success"):
                return find_result
            
            event_id = find_result.get("event_id")
            if not event_id:
                return {"success": False, "error": "Appointment found but no event ID"}
            
            # Parse old date and time for JSON removal
            old_date_str = find_result.get("date")  # Should be in YYYY-MM-DD format
            old_time_str = find_result.get("time")  # Should be in HH:MM format
            
            # Parse new date and time for JSON check
            new_day_str = str(new_date).strip()
            new_day_lower = new_day_str.lower()
            
            if new_day_lower in ["tomorrow", "next day"]:
                new_parsed_date = (datetime.now() + timedelta(days=1)).date()
            elif new_day_lower.startswith("next "):
                new_parsed_date = datetime.now().date() + timedelta(days=7)
            else:
                try:
                    new_parsed_date = date_parser.parse(new_day_str).date()
                except:
                    try:
                        new_parsed_date = datetime.strptime(new_day_str, "%Y-%m-%d").date()
                    except:
                        return {"success": False, "error": f"Invalid new date format: {new_date}"}
            
            new_time_str = str(new_time).strip()
            if "pm" in new_time_str.lower() or "am" in new_time_str.lower():
                try:
                    new_time_obj = datetime.strptime(new_time_str, "%I:%M %p").time()
                except:
                    try:
                        new_time_obj = datetime.strptime(new_time_str, "%I %p").time()
                    except:
                        return {"success": False, "error": f"Invalid new time format: {new_time}"}
            else:
                try:
                    new_time_obj = datetime.strptime(new_time_str, "%H:%M").time()
                except:
                    try:
                        if len(new_time_str) == 4:
                            new_time_obj = datetime.strptime(new_time_str, "%H%M").time()
                        else:
                            return {"success": False, "error": f"Invalid new time format: {new_time}"}
                    except:
                        return {"success": False, "error": f"Invalid new time format: {new_time}"}
            
            new_date_str = new_parsed_date.isoformat()  # YYYY-MM-DD
            new_time_str_formatted = new_time_obj.strftime("%H:%M")  # HH:MM
            
            # Validate new date and time - block past dates and past times for today
            # Use timezone-aware datetime for accurate comparison
            kolkata_tz = tz.gettz('Asia/Kolkata')
            now_kolkata = datetime.now(kolkata_tz)
            today = now_kolkata.date()
            current_time = now_kolkata.time()
            
            # Check if new date is in the past
            if new_parsed_date < today:
                return {
                    "success": False,
                    "error": f"Cannot reschedule to a past date. Please choose today ({today.isoformat()}) or a future date.",
                    "date": new_date_str,
                    "time": new_time_str_formatted
                }
            
            # If rescheduling to today, check if time is in the future
            if new_parsed_date == today:
                # Compare times - if time is less than or equal to current time, it's in the past
                if new_time_obj <= current_time:
                    return {
                        "success": False,
                        "error": f"Cannot reschedule to a past time. Please choose a future time. Current time is {current_time.strftime('%H:%M')}.",
                        "date": new_date_str,
                        "time": new_time_str_formatted
                    }
            
            # Validate and normalize email
            client_email = email or find_result.get("email", "")
            if not client_email or not str(client_email).strip():
                return {"success": False, "error": "Email is required to reschedule appointment"}
            
            client_email = str(client_email).strip().lower()
            
            # Check JSON file for new slot availability - check if slot is booked by anyone
            # For rescheduling, we check if the new slot is already booked (by anyone)
            bookings = self._load_bookings()
            
            # If new slot is same as old slot, no rescheduling needed (but we'll still process it)
            is_same_slot = (old_date_str == new_date_str and old_time_str == new_time_str_formatted)
            
            if new_date_str in bookings and new_time_str_formatted in bookings[new_date_str]:
                # Slot is already booked
                existing_booking = bookings[new_date_str][new_time_str_formatted]
                existing_email = existing_booking.get("email", "")
                existing_event_id = existing_booking.get("event_id", "")
                
                # If it's the same slot (old == new), allow it (no actual rescheduling)
                if is_same_slot:
                    # Same slot, but check if it's the same appointment
                    if existing_event_id == event_id:
                        # It's the same appointment, allow it
                        pass  # Continue with reschedule (though nothing changes)
                    else:
                        # Same slot but different appointment - shouldn't happen, but handle it
                        return {
                            "success": False,
                            "error": f"Slot is already booked. The time slot {new_time_str_formatted} on {new_date_str} is not available.",
                            "conflict": True,
                            "date": new_date_str,
                            "time": new_time_str_formatted
                        }
                else:
                    # Different slot - check if it's booked by someone else
                    if existing_email.lower() != client_email.lower():
                        # Booked by someone else - conflict
                        return {
                            "success": False,
                            "error": f"Slot is already booked. The time slot {new_time_str_formatted} on {new_date_str} is not available.",
                            "conflict": True,
                            "date": new_date_str,
                            "time": new_time_str_formatted
                        }
                    else:
                        # Same person, different slot - they already have an appointment there
                        return {
                            "success": False,
                            "error": f"Slot is already booked. You already have an appointment at {new_time_str_formatted} on {new_date_str}.",
                            "conflict": True,
                            "date": new_date_str,
                            "time": new_time_str_formatted
                        }
            
            # Also check via API as secondary check
            availability = self.check_availability(new_date, new_time)
            if not availability.get("available"):
                return {
                    "success": False,
                    "error": f"Slot is already booked. The time slot {new_time_str_formatted} on {new_date_str} is not available.",
                    "conflict": True,
                    "suggestions": availability.get("suggestions", []),
                    "date": new_date_str,
                    "time": new_time_str_formatted
                }
            
            # Delete old event
            self.service.events().delete(calendarId='primary', eventId=event_id).execute()
            
            # Remove old booking from JSON
            if old_date_str and old_time_str:
                self._remove_booking(old_date_str, old_time_str)
            
            # Get appointment details from old event
            old_event = find_result.get("event", {})
            description = old_event.get('description', '')
            purpose = ""
            client_name = name or find_result.get("name", "")
            client_email = email or find_result.get("email", "")
            
            for line in description.split('\n'):
                if 'Purpose:' in line:
                    purpose = line.split(':', 1)[1].strip() if ':' in line else ""
                elif 'Client:' in line or 'Name:' in line:
                    if not client_name:
                        client_name = line.split(':', 1)[1].strip() if ':' in line else ""
            
            # Create new event
            new_start_dt = datetime.combine(new_parsed_date, new_time_obj)
            new_end_dt = new_start_dt + timedelta(hours=1)
            
            new_event = {
                'summary': f'Appointment: {client_name} - {purpose}',
                'description': f'Client: {client_name}\nEmail: {client_email}\nPurpose: {purpose}',
                'start': {
                    'dateTime': new_start_dt.isoformat(),
                    'timeZone': 'Asia/Kolkata',
                },
                'end': {
                    'dateTime': new_end_dt.isoformat(),
                    'timeZone': 'Asia/Kolkata',
                },
                'transparency': 'opaque',
            }
            
            if client_email:
                new_event['attendees'] = [{'email': client_email}]
            
            created_event = self.service.events().insert(calendarId='primary', body=new_event).execute()
            
            # Add new booking to JSON file
            new_event_id = created_event.get('id')
            self._add_booking(new_date_str, new_time_str_formatted, new_event_id, client_name, client_email)
            
            return {
                "success": True,
                "event_id": new_event_id,
                "old_date": old_date_str,
                "old_time": old_time_str,
                "new_date": new_date_str,
                "new_time": new_time_str_formatted,
                "message": "Appointment rescheduled successfully"
            }
        
        except Exception as e:
            print(f"Error rescheduling appointment: {e}")
            return {"success": False, "error": str(e)}
    
    def list_appointments(self, max_results: int = 50) -> Dict:
        """
        List all appointments from Google Calendar
        
        Args:
            max_results: Maximum number of appointments to return
        
        Returns:
            Dict with success status and list of appointments
        """
        if not self.service:
            return {"success": False, "error": "Calendar service not available"}
        
        try:
            # Get events from the past 30 days to next 365 days
            time_min = (datetime.now() - timedelta(days=30)).isoformat() + 'Z'
            time_max = (datetime.now() + timedelta(days=365)).isoformat() + 'Z'
            
            events_result = self.service.events().list(
                calendarId='primary',
                timeMin=time_min,
                timeMax=time_max,
                maxResults=max_results,
                singleEvents=True,
                orderBy='startTime'
            ).execute()
            
            events = events_result.get('items', [])
            
            # Filter only appointment events (those with "Appointment:" in summary)
            appointments = []
            for event in events:
                summary = event.get('summary', '')
                if 'Appointment:' in summary or 'appointment' in summary.lower():
                    start = event.get('start', {})
                    end = event.get('end', {})
                    event_date_str = start.get('dateTime') or start.get('date')
                    event_end_str = end.get('dateTime') or end.get('date')
                    
                    # Extract date and time
                    event_date = None
                    event_time = None
                    if event_date_str:
                        try:
                            if 'T' in event_date_str:
                                event_dt = datetime.fromisoformat(event_date_str.replace('Z', '+00:00'))
                                event_date = event_dt.date()
                                event_time = event_dt.time()
                            else:
                                event_date = datetime.strptime(event_date_str, "%Y-%m-%d").date()
                        except Exception as e:
                            print(f"Error parsing date/time: {e}")
                    
                    # Extract name, email, purpose from description
                    description = event.get('description', '')
                    name = ""
                    email = ""
                    purpose = ""
                    
                    # Try to extract from description
                    for line in description.split('\n'):
                        if 'Client:' in line or 'Name:' in line:
                            name = line.split(':', 1)[1].strip() if ':' in line else ""
                        elif 'Email:' in line:
                            email = line.split(':', 1)[1].strip() if ':' in line else ""
                        elif 'Purpose:' in line:
                            purpose = line.split(':', 1)[1].strip() if ':' in line else ""
                    
                    # If not in description, try to extract from summary
                    if not name and 'Appointment:' in summary:
                        parts = summary.split('Appointment:')
                        if len(parts) > 1:
                            name_purpose = parts[1].strip()
                            if ' - ' in name_purpose:
                                name = name_purpose.split(' - ')[0].strip()
                                purpose = name_purpose.split(' - ', 1)[1].strip()
                            else:
                                name = name_purpose
                    
                    # Check attendees for email
                    if not email:
                        attendees = event.get('attendees', [])
                        if attendees:
                            email = attendees[0].get('email', '')
                    
                    appointments.append({
                        "event_id": event.get('id'),
                        "name": name,
                        "email": email,
                        "purpose": purpose,
                        "date": event_date.isoformat() if event_date else None,
                        "time": event_time.strftime("%H:%M") if event_time else None,
                        "summary": summary,
                        "description": description
                    })
            
            return {
                "success": True,
                "appointments": appointments,
                "count": len(appointments)
            }
        
        except Exception as e:
            print(f"Error listing appointments: {e}")
            return {"success": False, "error": str(e)}
    
    def find_appointment_by_email_date(self, email: str, date: str) -> Dict:
        """
        Find appointment by email and date
        
        Args:
            email: Client email
            date: Date in YYYY-MM-DD format or relative date
        
        Returns:
            Dict with success status and appointment details
        """
        if not self.service:
            return {"success": False, "error": "Calendar service not available"}
        
        if not email or not str(email).strip():
            return {"success": False, "error": "Email is required"}
        
        if not date or not str(date).strip():
            return {"success": False, "error": "Date is required"}
        
        try:
            # Parse date
            day_str = str(date).strip()
            day_lower = day_str.lower()
            
            if day_lower in ["tomorrow", "next day"]:
                parsed_date = (datetime.now() + timedelta(days=1)).date()
            elif day_lower.startswith("next "):
                parsed_date = datetime.now().date() + timedelta(days=7)
            else:
                try:
                    parsed_date = date_parser.parse(day_str).date()
                except:
                    try:
                        parsed_date = datetime.strptime(day_str, "%Y-%m-%d").date()
                    except:
                        return {"success": False, "error": f"Invalid date format: {date}"}
            
            # Search for events on that specific date
            time_min = datetime.combine(parsed_date, datetime.min.time()).isoformat() + 'Z'
            time_max = datetime.combine(parsed_date, datetime.max.time()).isoformat() + 'Z'
            
            events_result = self.service.events().list(
                calendarId='primary',
                timeMin=time_min,
                timeMax=time_max,
                maxResults=50,
                singleEvents=True,
                orderBy='startTime'
            ).execute()
            
            events = events_result.get('items', [])
            
            print(f"[DEBUG] Searching for appointments with email: {email} on date: {parsed_date}")
            print(f"[DEBUG] Total events found on that date: {len(events)}")
            
            # Filter by email - check attendees and description
            matching_events = []
            email_lower = email.lower().strip()
            
            for event in events:
                # Check if it's an appointment event
                summary = event.get('summary', '')
                if 'Appointment:' not in summary and 'appointment' not in summary.lower():
                    continue
                
                event_matched = False
                
                # First, check attendees (most reliable)
                attendees = event.get('attendees', [])
                for attendee in attendees:
                    attendee_email = attendee.get('email', '').strip().lower()
                    if attendee_email == email_lower:
                        event_matched = True
                        break
                
                # If not found in attendees, check description
                if not event_matched:
                    description = event.get('description', '').lower()
                    if email_lower in description:
                        event_matched = True
                
                if event_matched:
                    matching_events.append(event)
            
            print(f"[DEBUG] Matching events found: {len(matching_events)}")
            
            if matching_events:
                # Return the first matching event
                event = matching_events[0]
                
                start = event.get('start', {})
                event_date_str = start.get('dateTime') or start.get('date')
                
                # Extract date and time
                event_date = None
                event_time = None
                if event_date_str:
                    try:
                        if 'T' in event_date_str:
                            event_dt = datetime.fromisoformat(event_date_str.replace('Z', '+00:00'))
                            event_date = event_dt.date()
                            event_time = event_dt.time()
                        else:
                            event_date = datetime.strptime(event_date_str, "%Y-%m-%d").date()
                    except Exception as e:
                        print(f"Error extracting date/time from event: {e}")
                
                # Extract name and purpose from description
                description = event.get('description', '')
                name = ""
                purpose = ""
                
                for line in description.split('\n'):
                    if 'Client:' in line or 'Name:' in line:
                        name = line.split(':', 1)[1].strip() if ':' in line else ""
                    elif 'Purpose:' in line:
                        purpose = line.split(':', 1)[1].strip() if ':' in line else ""
                
                return {
                    "success": True,
                    "event_id": event.get('id'),
                    "event": event,
                    "date": event_date.isoformat() if event_date else None,
                    "time": event_time.strftime("%H:%M") if event_time else None,
                    "name": name,
                    "email": email,
                    "purpose": purpose,
                    "summary": event.get('summary', '')
                }
            else:
                return {
                    "success": False,
                    "error": f"No appointment found with email {email} on {parsed_date.isoformat()}. Please check your email and date."
                }
        
        except Exception as e:
            print(f"Error finding appointment: {e}")
            return {"success": False, "error": str(e)}
    
    def cancel_appointment(self, email: str, date: str) -> Dict:
        """
        Cancel appointment by email and date
        
        Args:
            email: Client email
            date: Date in YYYY-MM-DD format or relative date
        
        Returns:
            Dict with success status
        """
        if not self.service:
            return {"success": False, "error": "Calendar service not available"}
        
        try:
            # First find the appointment
            find_result = self.find_appointment_by_email_date(email, date)
            
            if not find_result.get("success"):
                return find_result
            
            event_id = find_result.get("event_id")
            if not event_id:
                return {"success": False, "error": "Appointment found but no event ID"}
            
            # Delete the event
            self.service.events().delete(calendarId='primary', eventId=event_id).execute()
            
            # Remove booking from JSON file
            date_str = find_result.get("date")  # YYYY-MM-DD format
            time_str = find_result.get("time")  # HH:MM format
            if date_str and time_str:
                self._remove_booking(date_str, time_str)
            
            print(f"[DEBUG] Successfully cancelled appointment: {event_id}")
            
            return {
                "success": True,
                "event_id": event_id,
                "date": date_str,
                "time": time_str,
                "name": find_result.get("name"),
                "email": email,
                "purpose": find_result.get("purpose"),
                "message": "Appointment cancelled successfully"
            }
        
        except Exception as e:
            print(f"Error cancelling appointment: {e}")
            return {"success": False, "error": str(e)}


# Global calendar service instance
calendar_service = CalendarService()

