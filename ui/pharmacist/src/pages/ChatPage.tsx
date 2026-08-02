import { FormEvent, useEffect, useRef, useState, type ReactNode } from "react";
import NavBar from "../components/NavBar";
import { getToken, sendChatMessage } from "../api";

interface ChatMessage {
  role: "user" | "assistant";
  text: string;
}

const SUGGESTIONS = [
  "How many prescriptions do we have?",
  "What's in the review queue?",
  "Status of RX-2026-001",
  "Audit trail for RX-2026-002",
  "List all prescriptions",
];

function renderMarkdownLite(text: string): ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, index) => {
    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={index}>{part.slice(2, -2)}</strong>;
    }
    return <span key={index}>{part}</span>;
  });
}

export default function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      text: "Hi! I'm the pharmacy pipeline copilot. Ask about prescriptions, review queue, status, or audit trails.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!getToken()) {
      window.location.href = "/";
    }
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function send(text: string) {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setError("");
    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setLoading(true);
    try {
      const reply = await sendChatMessage(trimmed);
      setMessages((prev) => [...prev, { role: "assistant", text: reply }]);
    } catch {
      setError("Could not reach the chat service. Is make up-local running?");
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: "Sorry — I couldn't connect to the pharmacy chat service. Run `make up-local` and ensure port 8011 is up.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    send(input);
  }

  return (
    <div className="page chat-page">
      <NavBar />
      <h1>Pipeline Copilot</h1>
      <p className="muted">Ask questions about prescriptions in natural language (read-only).</p>

      <div className="chat-suggestions">
        {SUGGESTIONS.map((s) => (
          <button key={s} type="button" className="chip" onClick={() => send(s)} disabled={loading}>
            {s}
          </button>
        ))}
      </div>

      <div className="chat-log">
        {messages.map((msg, i) => (
          <div key={i} className={`chat-bubble chat-${msg.role}`}>
            <div className="chat-role">{msg.role === "user" ? "You" : "Copilot"}</div>
            <div className="chat-text">{renderMarkdownLite(msg.text)}</div>
          </div>
        ))}
        {loading && (
          <div className="chat-bubble chat-assistant">
            <div className="chat-role">Copilot</div>
            <div className="chat-text muted">Thinking…</div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {error && <p className="error">{error}</p>}

      <form className="chat-input-row" onSubmit={onSubmit}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about a prescription…"
          disabled={loading}
        />
        <button type="submit" disabled={loading || !input.trim()}>
          Send
        </button>
      </form>
    </div>
  );
}
