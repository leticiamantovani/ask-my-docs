import { useCallback, useEffect, useRef, useState } from "react"
import { getConversationMessages, streamChat } from "../services/api"
import type { Message } from "../types"

function randomId() {
  return Math.random().toString(36).slice(2)
}

interface UseChatOptions {
  sessionKey: string
  conversationId: string | null
  documentId: string | null
}

export function useChat({ sessionKey, conversationId, documentId }: UseChatOptions) {
  const [messages, setMessages] = useState<Message[]>([])
  const [activeConversationId, setActiveConversationId] = useState<string | null>(conversationId)
  const [loading, setLoading] = useState(false)
  const [historyLoading, setHistoryLoading] = useState(conversationId !== null)
  const [prevSessionKey, setPrevSessionKey] = useState(sessionKey)
  const abortRef = useRef<AbortController | null>(null)

  // Reset whenever the user switches session. Done during render rather than
  // in the effect below so the stale session never paints.
  // sessionKey is the only trigger — not conversationId directly,
  // so promoting a new-conversation ID doesn't cause a reset.
  if (sessionKey !== prevSessionKey) {
    setPrevSessionKey(sessionKey)
    setMessages([])
    setActiveConversationId(conversationId)
    setLoading(false)
    setHistoryLoading(conversationId !== null)
  }

  // Cancel the previous session's stream and load the new one's history.
  useEffect(() => {
    abortRef.current?.abort()

    if (!conversationId) return

    let cancelled = false

    getConversationMessages(conversationId)
      .then((apiMessages) => {
        if (cancelled) return
        setMessages(
          apiMessages.map((m) => ({ id: m.id, role: m.role, content: m.content }))
        )
      })
      .catch(() => {/* silently ignore — worst case the user just sees empty */})
      .finally(() => { if (!cancelled) setHistoryLoading(false) })

    return () => { cancelled = true }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionKey])

  const sendMessage = useCallback(
    async (question: string) => {
      abortRef.current?.abort()
      const controller = new AbortController()
      abortRef.current = controller

      const userMsg: Message = { id: randomId(), role: "user", content: question }
      const assistantId = randomId()
      const assistantMsg: Message = { id: assistantId, role: "assistant", content: "", streaming: true }

      setMessages((prev) => [...prev, userMsg, assistantMsg])
      setLoading(true)

      try {
        await streamChat(
          question,
          activeConversationId,
          documentId,
          (chunk) => {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + chunk } : m))
            )
          },
          (newConversationId) => {
            // Promote the backend-assigned ID without triggering a session reset
            setActiveConversationId(newConversationId)
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m))
            )
          },
          controller.signal
        )
      } catch (err) {
        if (controller.signal.aborted) return
        // fetch rejects with a TypeError when the connection itself drops.
        const error =
          err instanceof Error && !(err instanceof TypeError)
            ? err.message
            : "Connection lost. Please try again."
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantId ? { ...m, streaming: false, error } : m))
        )
      } finally {
        setLoading(false)
      }
    },
    [activeConversationId, documentId]
  )

  return { messages, conversationId: activeConversationId, loading, historyLoading, sendMessage }
}
