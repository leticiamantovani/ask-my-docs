import type { ReactNode } from "react"
import { BrandLogo } from "./BrandLogo"

interface Props {
  title: string
  subtitle?: string
  children: ReactNode
}

const FEATURES = [
  { title: "Upload a PDF", text: "Contracts, papers, reports, manuals: any PDF you need to understand." },
  { title: "Ask in plain language", text: "Type a question the way you would ask a colleague." },
  { title: "Get answers from your file", text: "Responses are generated from the content of the document you select." },
]

export function AuthShell({ title, subtitle, children }: Props) {
  return (
    <div className="auth">
      <main className="auth__main">
        <div className="auth__card">
          <BrandLogo />
          <div className="auth__heading">
            <h1 className="auth__title">{title}</h1>
            {subtitle && <p className="auth__subtitle">{subtitle}</p>}
          </div>
          {children}
        </div>
      </main>

      <aside className="auth__aside" aria-label="About AskMyDocs">
        <div className="auth__aside-inner">
          <p className="auth__aside-eyebrow">Chat with your documents</p>
          <h2 className="auth__aside-title">Find the answer without reading every page.</h2>
          <ol className="auth__features">
            {FEATURES.map((f, i) => (
              <li key={f.title} className="auth__feature">
                <span className="auth__feature-num">{i + 1}</span>
                <span>
                  <strong>{f.title}</strong>
                  {f.text}
                </span>
              </li>
            ))}
          </ol>
        </div>
      </aside>
    </div>
  )
}
