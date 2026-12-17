import { useState } from "react"
import { useNavigate } from "react-router-dom"
import type { Conversation } from "../types"
import { BrandLogo } from "./BrandLogo"
import { BugReportButton } from "./BugReportButton"
import { ConfirmModal } from "./ConfirmModal"

interface Props {
  conversations: Conversation[]
  activeId: string | null
  isNewSession: boolean
  onSelect: (id: string, documentId: string | null) => void
  onNew: () => void
  onDelete: (id: string) => void
  loading: boolean
  userName?: string | null
  open: boolean
  onClose: () => void
}

export function ConversationSidebar({ conversations, activeId, isNewSession, onSelect, onNew, onDelete, loading, userName, open, onClose }: Props) {
  const navigate = useNavigate()
  const initials = userName ? userName.charAt(0).toUpperCase() : "?"
  const [pendingDeleteId, setPendingDeleteId] = useState<string | null>(null)

  const pendingConv = conversations.find((c) => c.id === pendingDeleteId)

  function handleConfirmDelete() {
    if (pendingDeleteId) onDelete(pendingDeleteId)
    setPendingDeleteId(null)
  }

  return (
    <>
      {open && <div className="sidebar-backdrop" onClick={onClose} />}

      <aside className={`sidebar${open ? " sidebar--open" : ""}`}>
        <div className="sidebar__header">
          <BrandLogo />
          <button className="sidebar__close" onClick={onClose} aria-label="Close conversations">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
              <path d="M18 6L6 18M6 6l12 12" />
            </svg>
          </button>
        </div>

        <button className="sidebar__new" onClick={() => { onNew(); onClose() }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
            <path d="M12 5v14M5 12h14" />
          </svg>
          New chat
        </button>

        <p className="sidebar__heading">Conversations</p>

        <div className="sidebar__list">
          {isNewSession && (
            <button className="sidebar__item sidebar__item--active sidebar__item--new">
              <span className="sidebar__item-title">New conversation</span>
            </button>
          )}

          {loading && conversations.length === 0 && (
            <p className="sidebar__empty">Loading…</p>
          )}
          {!loading && conversations.length === 0 && !isNewSession && (
            <p className="sidebar__empty">No conversations yet</p>
          )}

          {conversations.map((conv) => (
            <button
              key={conv.id}
              className={`sidebar__item${conv.id === activeId ? " sidebar__item--active" : ""}`}
              onClick={() => { onSelect(conv.id, conv.document_id); onClose() }}
            >
              <span className="sidebar__item-title">
                {conv.title ?? "New conversation"}
              </span>
              <span
                className="sidebar__item-delete"
                role="button"
                onClick={(e) => { e.stopPropagation(); setPendingDeleteId(conv.id) }}
                title="Delete conversation"
              >
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6" />
                </svg>
              </span>
            </button>
          ))}
        </div>

        <div className="sidebar__footer">
          <button className="sidebar__profile" onClick={() => navigate("/profile")}>
            <span className="sidebar__avatar">{initials}</span>
            <span className="sidebar__profile-text">
              <span className="sidebar__profile-name">{userName ?? "Account"}</span>
              <span className="sidebar__profile-hint">Account settings</span>
            </span>
          </button>
          <BugReportButton trigger={(open) => (
            <button className="sidebar__bug" onClick={open} aria-label="Report a bug">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M8 2l1.5 1.5"/>
                <path d="M14.5 3.5L16 2"/>
                <path d="M9 7H5l-2 3h2"/>
                <path d="M15 7h4l2 3h-2"/>
                <path d="M9 7a3 3 0 0 0-3 3v5a6 6 0 0 0 12 0v-5a3 3 0 0 0-3-3H9z"/>
                <path d="M6 13H3"/>
                <path d="M21 13h-3"/>
                <path d="M12 20v2"/>
              </svg>
              <span className="sidebar__bug-tooltip">Report a bug</span>
            </button>
          )} />
        </div>
      </aside>

      {pendingDeleteId && (
        <ConfirmModal
          title="Delete conversation?"
          description={`"${pendingConv?.title ?? "This conversation"}" will be permanently deleted.`}
          confirmLabel="Delete"
          onConfirm={handleConfirmDelete}
          onCancel={() => setPendingDeleteId(null)}
        />
      )}
    </>
  )
}
