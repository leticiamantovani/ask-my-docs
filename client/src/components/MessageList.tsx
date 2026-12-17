import { useEffect, useRef } from "react"
import ReactMarkdown from "react-markdown"
import type { Message } from "../types"
import { BrandMark } from "./BrandLogo"

interface Props {
  messages: Message[]
}

export function MessageList({ messages }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages])

  return (
    <div className="message-list">
      <div className="message-list__inner">
        {messages.map((msg) => (
          <div key={msg.id} className={`message message--${msg.role}`}>
            {msg.role === "assistant" && (
              <span className="message__avatar"><BrandMark /></span>
            )}
            <div className="message__bubble">
              <ReactMarkdown>{msg.content}</ReactMarkdown>
              {msg.error && <p className="message__error">{msg.error}</p>}
              {msg.streaming && msg.content === "" && (
                <span className="message__thinking" role="status">
                  <span className="message__thinking-dots" aria-hidden="true"><span /><span /><span /></span>
                  Searching the document…
                </span>
              )}
              {msg.streaming && msg.content !== "" && <span className="message__cursor" />}
            </div>
          </div>
        ))}
      </div>
      <div ref={bottomRef} />
    </div>
  )
}
