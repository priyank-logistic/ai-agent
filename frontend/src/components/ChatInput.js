"use client";

import { useState, useRef, useEffect } from "react";

export default function ChatInput({
  onSendMessage,
  inputValue,
  onInputValueChange,
}) {
  const [input, setInput] = useState("");
  const inputRef = useRef(null);

  // Sync with external inputValue if provided
  useEffect(() => {
    if (inputValue !== undefined) {
      setInput(inputValue);
      if (inputValue && inputRef.current) {
        inputRef.current.focus();
      }
    }
  }, [inputValue]);

  useEffect(() => {
    inputRef.current?.focus();
  }, []);

  const handleChange = (e) => {
    const newValue = e.target.value;
    setInput(newValue);
    if (onInputValueChange) {
      onInputValueChange(newValue);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (input.trim()) {
      onSendMessage(input);
      setInput("");
      if (onInputValueChange) {
        onInputValueChange("");
      }
    }
  };

  const handleKeyPress = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <div className="chat-input-container">
      <form onSubmit={handleSubmit} className="chat-input-wrapper">
        <input
          ref={inputRef}
          type="text"
          className="chat-input"
          placeholder="Type your message..."
          value={input}
          onChange={handleChange}
          onKeyPress={handleKeyPress}
          autoComplete="off"
        />
        <button type="submit" className="send-button" disabled={!input.trim()}>
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none">
            <path d="M2 21L23 12L2 3V10L17 12L2 14V21Z" fill="currentColor" />
          </svg>
        </button>
      </form>
    </div>
  );
}
