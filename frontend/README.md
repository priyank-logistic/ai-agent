# AI Appointment Chat - Next.js Frontend

WhatsApp-like chat interface for AI appointment booking built with Next.js 14.

## Features

- 💬 WhatsApp-like UI design
- 📱 Fully responsive
- ⚡ Real-time chat experience
- 🎨 Clean, modern interface
- 💬 Typing indicators
- ⏰ Message timestamps
- 🔄 React state management

## Tech Stack

- **Next.js 14** - React framework
- **React 18** - UI library
- **CSS Modules** - Styling

## Project Structure

```
frontend/
├── src/
│   ├── app/
│   │   ├── layout.js          # Root layout
│   │   ├── page.js            # Home page
│   │   └── globals.css        # Global styles
│   ├── components/
│   │   ├── ChatContainer.js   # Main chat container
│   │   ├── ChatHeader.js      # Chat header component
│   │   ├── ChatMessages.js    # Messages list
│   │   ├── ChatInput.js       # Input component
│   │   ├── Message.js         # Message component
│   │   └── TypingIndicator.js # Typing animation
│   └── lib/
│       └── api.js             # API utilities
├── package.json
├── next.config.js
└── .env.local                # Environment variables
```

## Setup

### 1. Install Dependencies

```bash
cd frontend
npm install
```

### 2. Configure API URL

Create `.env.local` file (already created):

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### 3. Run Development Server

```bash
npm run dev
```

The app will be available at `http://localhost:3000`

## Scripts

- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm start` - Start production server
- `npm run lint` - Run ESLint

## Environment Variables

- `NEXT_PUBLIC_API_URL` - Backend API URL (default: http://localhost:8000)

## Components

### ChatContainer
Main container component that manages:
- Message state
- Session management
- API calls
- Typing indicators

### ChatHeader
Displays the chat header with avatar and status.

### ChatMessages
Renders the list of messages and typing indicator.

### Message
Individual message component with formatting and timestamps.

### ChatInput
Input field with send button and Enter key support.

### TypingIndicator
Animated typing indicator with three dots.

## API Integration

The app communicates with the backend at `/api/appointment` endpoint:

```javascript
POST /api/appointment
{
  "message": "I want to book an appointment",
  "session_id": "session_123"
}
```

## Responsive Design

The interface is fully responsive and works on:
- Desktop
- Tablet
- Mobile devices

## Browser Support

- Chrome (latest)
- Firefox (latest)
- Safari (latest)
- Edge (latest)
