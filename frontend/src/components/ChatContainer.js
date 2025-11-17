"use client";

import { useState, useRef, useEffect } from "react";
import ChatHeader from "./ChatHeader";
import ChatMessages from "./ChatMessages";
import ChatInput from "./ChatInput";
import { sendMessage } from "@/lib/api";

export default function ChatContainer() {
  const [messages, setMessages] = useState([
    {
      id: "welcome",
      text: "👋 Hello! I'm your AI appointment assistant. I can help you:\n\n📅 Book appointments\n📋 View all appointments\n🔄 Reschedule appointments\n❌ Cancel appointments\n\nYou can provide all information in one message! For example:\n\"Book a meeting with Priyank tomorrow at 3 PM for strategy discussion\"\n\nOr just tell me what you need and I'll extract the details.\n\nHow can I help you today?",
      type: "bot",
      timestamp: new Date(),
    },
  ]);
  const [isTyping, setIsTyping] = useState(false);
  const [inputValue, setInputValue] = useState("");
  // For now, use a placeholder email. In production, get from user authentication
  const [userEmail] = useState(() => {
    // Try to get from localStorage or use a default
    if (typeof window !== "undefined") {
      return localStorage.getItem("user_email") || "user@example.com";
    }
    return "user@example.com";
  });
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isTyping]);

  const handleQuickAction = (text) => {
    // Only set input value, don't auto-send
    setInputValue(text);
  };

  const handleSendMessage = async (text) => {
    if (!text.trim()) return;

    // Clear input after sending
    setInputValue("");

    // Add user message
    const userMessage = {
      id: `user-${Date.now()}`,
      text: text.trim(),
      type: "user",
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMessage]);
    setIsTyping(true);

    try {
      const response = await sendMessage(text, userEmail);

      // Format response message
      let messageText = response.message || "Sorry, I didn't understand that.";

      // Don't add status emoji if already present in message
      if (
        !messageText.startsWith("✅") &&
        !messageText.startsWith("🔄") &&
        !messageText.startsWith("❌") &&
        !messageText.startsWith("⚠️") &&
        !messageText.startsWith("📅")
      ) {
        // Add status indicator only if not already present
        if (response.status === "booked") {
          messageText = `✅ ${messageText}`;
        } else if (response.status === "rescheduled") {
          messageText = `🔄 ${messageText}`;
        } else if (response.status === "canceled") {
          // Canceled status already has ✅ emoji in the message, no need to add ❌
        } else if (response.status === "conflict") {
          messageText = `⚠️ ${messageText}`;
        } else if (response.status === "listed") {
          // Already has emoji in message, no need to add
        }
      }

      const botMessage = {
        id: `bot-${Date.now()}`,
        text: messageText,
        type: "bot",
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, botMessage]);
    } catch (error) {
      console.error("Error sending message:", error);
      const errorMessage = {
        id: `error-${Date.now()}`,
        text: `❌ Error: ${
          error.message
        }\n\nMake sure the backend server is running on ${
          process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
        }`,
        type: "bot",
        timestamp: new Date(),
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setIsTyping(false);
    }
  };

  return (
    <div className="chat-container">
      <ChatHeader />
      <ChatMessages messages={messages} isTyping={isTyping} />
      <div className="quick-actions">
        <button
          className="quick-action-btn"
          onClick={() =>
            handleQuickAction(
              "Book a meeting with Priyank, priyankviradiya227@gmail.com, tomorrow at 3 PM for strategy discussion"
            )
          }
        >
          📅 Book Appointment
        </button>
        <button
          className="quick-action-btn"
          onClick={() =>
            handleQuickAction(
              "Move my 3 PM appointment tomorrow to 5 PM with Priyank, priyankviradiya227@gmail.com"
            )
          }
        >
          🔄 Reschedule Appointment
        </button>
        <button
          className="quick-action-btn"
          onClick={() =>
            handleQuickAction(
              "Cancel my appointment tomorrow at 3 PM with, priyankviradiya227@gmail.com"
            )
          }
        >
          ❌ Cancel Appointment
        </button>
      </div>
      <ChatInput
        onSendMessage={handleSendMessage}
        inputValue={inputValue}
        onInputValueChange={setInputValue}
      />
    </div>
  );
}
