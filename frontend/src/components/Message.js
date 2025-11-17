export default function Message({ message }) {
  const formatTime = (date) => {
    return new Date(date).toLocaleTimeString('en-US', {
      hour: 'numeric',
      minute: '2-digit',
      hour12: true,
    })
  }

  const formatText = (text) => {
    return text.split('\n').map((line, index) => {
      if (line.trim() === '') {
        return <br key={index} />
      }
      return <p key={index}>{line}</p>
    })
  }

  return (
    <div className={`message ${message.type}-message`}>
      <div className="message-content">
        {formatText(message.text)}
      </div>
      <div className="message-time">{formatTime(message.timestamp)}</div>
    </div>
  )
}

