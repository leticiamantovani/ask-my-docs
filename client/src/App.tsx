import { useCallback, useEffect, useRef, useState } from "react"
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom"
import { BugReportButton } from "./components/BugReportButton"
import { ChatInput } from "./components/ChatInput"
import { ConversationSidebar } from "./components/ConversationSidebar"
import { DocumentSelector } from "./components/DocumentSelector"
import { MessageList } from "./components/MessageList"
import { PdfDropzone } from "./components/PdfDropzone"
import { useChat } from "./hooks/useChat"
import "./index.css"
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage"
import { LoginPage } from "./pages/LoginPage"
import { ProfilePage } from "./pages/ProfilePage"
import { ResetPasswordPage } from "./pages/ResetPasswordPage"
import { deleteConversation, deleteDocument, getMe, isAuthenticated, listConversations, listDocuments, logout } from "./services/api"
import type { Conversation, Document, Message } from "./types"

const SUGGESTIONS = [
  "Summarize this document",
  "What are the key points?",
  "Explain the main conclusions",
]

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  if (!isAuthenticated()) return <Navigate to="/login" replace />
  return <>{children}</>
}

function ChatPage() {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [documents, setDocuments] = useState<Document[]>([])
  const [activeDocumentId, setActiveDocumentId] = useState<string | null>(null)
  const [sidebarLoading, setSidebarLoading] = useState(false)
  const [systemMessages, setSystemMessages] = useState<Message[]>([])
  const [userName, setUserName] = useState<string | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const [sessionKey, setSessionKey] = useState(() => `new-${Date.now()}`)
  const [sessionConversationId, setSessionConversationId] = useState<string | null>(null)

  const { messages, conversationId, loading, historyLoading, sendMessage } = useChat({
    sessionKey,
    conversationId: sessionConversationId,
    documentId: activeDocumentId,
  })

  const lastConvIdRef = useRef<string | null>(null)

  const refreshConversations = useCallback(async () => {
    setSidebarLoading(true)
    try {
      const list = await listConversations()
      setConversations(list)
    } finally {
      setSidebarLoading(false)
    }
  }, [])

  const refreshDocuments = useCallback(async () => {
    const list = await listDocuments()
    setDocuments(list)
  }, [])

  useEffect(() => {
    refreshConversations()
    refreshDocuments()
    getMe().then((u) => setUserName(u.name)).catch(() => null)
  }, [refreshConversations, refreshDocuments])

  useEffect(() => {
    if (conversationId && conversationId !== lastConvIdRef.current) {
      lastConvIdRef.current = conversationId
      refreshConversations()
    }
  }, [conversationId, refreshConversations])

  const handleSelectConversation = useCallback((id: string, documentId: string | null) => {
    lastConvIdRef.current = id
    setSessionConversationId(id)
    setSessionKey(id)
    setSystemMessages([])
    if (documentId) setActiveDocumentId(documentId)
  }, [])

  const handleNewConversation = useCallback(() => {
    lastConvIdRef.current = null
    setSessionConversationId(null)
    setSessionKey(`new-${Date.now()}`)
    setSystemMessages([])
  }, [])

  const handleDeleteConversation = useCallback(async (id: string) => {
    await deleteConversation(id)
    setConversations((prev) => prev.filter((c) => c.id !== id))
    if (conversationId === id) handleNewConversation()
  }, [conversationId, handleNewConversation])

  const handleUploadSuccess = useCallback((doc: Document) => {
    setDocuments((prev) => [doc, ...prev])
    setActiveDocumentId(doc.id)
  }, [])

  const handleDeleteDocument = useCallback(async (id: string) => {
    await deleteDocument(id)
    setDocuments((prev) => prev.filter((d) => d.id !== id))
    if (activeDocumentId === id) setActiveDocumentId(null)
  }, [activeDocumentId])

  const allMessages = [...systemMessages, ...messages]
  const isEmpty = allMessages.length === 0 && !historyLoading
  const activeDocument = documents.find((d) => d.id === activeDocumentId) ?? null
  const inputDisabled = loading || historyLoading || !activeDocumentId

  return (
    <div className="layout">
      <ConversationSidebar
        conversations={conversations}
        activeId={conversationId}
        isNewSession={!conversationId}
        onSelect={handleSelectConversation}
        onNew={handleNewConversation}
        onDelete={handleDeleteConversation}
        loading={sidebarLoading}
        userName={userName}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="main">
        <header className="main__header">
          <button className="main__menu" onClick={() => setSidebarOpen(true)} aria-label="Open conversations">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M4 6h16M4 12h16M4 18h16" />
            </svg>
          </button>
          <DocumentSelector
            documents={documents}
            activeId={activeDocumentId}
            onSelect={setActiveDocumentId}
            onDelete={handleDeleteDocument}
          />
          <div className="main__actions">
            <PdfDropzone onUploadSuccess={handleUploadSuccess} />
            <button className="app__logout" onClick={logout}>Log out</button>
          </div>
        </header>

        <main className="app__chat">
          {historyLoading && (
            <div className="chat__empty">
              <p>Loading messages…</p>
            </div>
          )}
          {isEmpty && (
            <div className="chat__empty">
              {activeDocument ? (
                <>
                  <h2 className="chat__empty-title">What do you want to know?</h2>
                  <p className="chat__empty-text">
                    Ask anything about <strong>{activeDocument.filename}</strong>. Try one of these to start:
                  </p>
                  <div className="chat__suggestions">
                    {SUGGESTIONS.map((s) => (
                      <button key={s} className="chat__suggestion" onClick={() => sendMessage(s)} disabled={inputDisabled}>
                        {s}
                      </button>
                    ))}
                  </div>
                </>
              ) : documents.length > 0 ? (
                <>
                  <h2 className="chat__empty-title">Pick a document to start</h2>
                  <p className="chat__empty-text">
                    Select one of your documents at the top, or upload a new PDF.
                  </p>
                </>
              ) : (
                <>
                  <h2 className="chat__empty-title">Upload a PDF to get started</h2>
                  <p className="chat__empty-text">
                    AskMyDocs reads your document so you can ask questions about it in plain language.
                  </p>
                  <PdfDropzone variant="hero" onUploadSuccess={handleUploadSuccess} />
                </>
              )}
            </div>
          )}
          <MessageList messages={allMessages} />
          <ChatInput
            onSend={sendMessage}
            disabled={inputDisabled}
            placeholder={activeDocumentId ? "Ask anything about this document…" : "Select or upload a PDF to start asking"}
          />
        </main>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<><LoginPage /><BugReportButton /></>} />
        <Route path="/forgot-password" element={<><ForgotPasswordPage /><BugReportButton /></>} />
        <Route path="/reset-password" element={<><ResetPasswordPage /><BugReportButton /></>} />
        <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
        <Route
          path="/"
          element={
            <ProtectedRoute>
              <ChatPage />
            </ProtectedRoute>
          }
        />
      </Routes>
    </BrowserRouter>
  )
}
