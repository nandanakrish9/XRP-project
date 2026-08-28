import { useState, useRef, useEffect } from "react";

const API_URL = "http://127.0.0.1:8000/ask";

export default function App() {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "Ask me anything about XRP — price, recent news, or how it's been trending.",
      sources: [],
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const scrollRef = useRef(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, loading]);

  async function handleSend() {
    const question = input.trim();
    if (!question || loading) return;

    setMessages((prev) => [...prev, { role: "user", text: question }]);
    setInput("");
    setLoading(true);

    try {
      const res = await fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      });
      const data = await res.json();
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: data.answer, sources: data.sources || [] },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text:
            "Couldn't reach the backend. Make sure your FastAPI server is running at " +
            "127.0.0.1:8000 (uvicorn app:app --reload).",
          sources: [],
          error: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "#0E1116",
        color: "#E7E2D6",
        fontFamily: "'IBM Plex Sans', ui-sans-serif, system-ui, sans-serif",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        padding: "32px 16px",
      }}
    >
      <div style={{ width: "100%", maxWidth: 640 }}>
        <Header />

        <div
          ref={scrollRef}
          style={{
            marginTop: 24,
            height: "56vh",
            overflowY: "auto",
            border: "1px solid #262B33",
            borderRadius: 4,
            background: "#12161D",
            padding: "20px 20px",
            display: "flex",
            flexDirection: "column",
            gap: 18,
          }}
        >
          {messages.map((m, i) => (
            <Message key={i} {...m} />
          ))}
          {loading && <TypingIndicator />}
        </div>

        <div
          style={{
            marginTop: 14,
            display: "flex",
            gap: 10,
          }}
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="e.g. how has XRP moved this week?"
            style={{
              flex: 1,
              background: "#171B22",
              border: "1px solid #2C323C",
              borderRadius: 3,
              color: "#E7E2D6",
              padding: "12px 14px",
              fontSize: 14,
              fontFamily: "inherit",
              outline: "none",
            }}
            onFocus={(e) => (e.target.style.borderColor = "#C9A24B")}
            onBlur={(e) => (e.target.style.borderColor = "#2C323C")}
          />
          <button
            onClick={handleSend}
            disabled={loading}
            style={{
              background: loading ? "#3A3220" : "#C9A24B",
              color: "#12161D",
              border: "none",
              borderRadius: 3,
              padding: "0 20px",
              fontWeight: 600,
              fontSize: 14,
              cursor: loading ? "default" : "pointer",
              fontFamily: "inherit",
            }}
          >
            Ask
          </button>
        </div>

        <p style={{ marginTop: 14, fontSize: 12, color: "#565D68", lineHeight: 1.5 }}>
          Answers are generated from a local model grounded in live XRP price data and a
          small set of recent news articles. Not financial advice.
        </p>
      </div>
    </div>
  );
}

function Header() {
  return (
    <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between" }}>
      <div>
        <div
          style={{
            fontFamily: "'IBM Plex Mono', ui-monospace, monospace",
            fontSize: 12,
            letterSpacing: "0.12em",
            color: "#C9A24B",
            textTransform: "uppercase",
          }}
        >
          XRP · Research Assistant
        </div>
        <h1 style={{ margin: "6px 0 0", fontSize: 26, fontWeight: 600, letterSpacing: "-0.01em" }}>
          Ask about XRP
        </h1>
      </div>
      <div
        style={{
          width: 8,
          height: 8,
          borderRadius: "50%",
          background: "#5FAE7E",
          boxShadow: "0 0 0 3px rgba(95,174,126,0.15)",
        }}
        title="Live"
      />
    </div>
  );
}

function Message({ role, text, sources = [], error }) {
  const isUser = role === "user";
  return (
    <div style={{ display: "flex", justifyContent: isUser ? "flex-end" : "flex-start" }}>
      <div style={{ maxWidth: "82%" }}>
        <div
          style={{
            fontFamily: "'IBM Plex Mono', ui-monospace, monospace",
            fontSize: 10,
            letterSpacing: "0.08em",
            color: "#565D68",
            marginBottom: 4,
            textTransform: "uppercase",
            textAlign: isUser ? "right" : "left",
          }}
        >
          {isUser ? "You" : "Assistant"}
        </div>
        <div
          style={{
            background: isUser ? "#1D2530" : error ? "#2A1B1B" : "#181D25",
            border: `1px solid ${error ? "#4A2A2A" : "#242A33"}`,
            borderRadius: 4,
            padding: "10px 14px",
            fontSize: 14.5,
            lineHeight: 1.55,
            whiteSpace: "pre-wrap",
          }}
        >
          {text}
        </div>
        {sources.length > 0 && (
          <div
            style={{
              marginTop: 6,
              fontSize: 11,
              color: "#6B7280",
              fontFamily: "'IBM Plex Mono', ui-monospace, monospace",
            }}
          >
            source: {sources.join(", ")}
          </div>
        )}
      </div>
    </div>
  );
}

function TypingIndicator() {
  return (
    <div style={{ display: "flex", justifyContent: "flex-start" }}>
      <div
        style={{
          background: "#181D25",
          border: "1px solid #242A33",
          borderRadius: 4,
          padding: "10px 14px",
          fontSize: 13,
          color: "#8B93A0",
          fontFamily: "'IBM Plex Mono', ui-monospace, monospace",
        }}
      >
        thinking…
      </div>
    </div>
  );
}
