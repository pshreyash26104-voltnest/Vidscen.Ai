import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  AudioLines,
  CheckCircle2,
  Clock3,
  FileText,
  HelpCircle,
  ListChecks,
  Loader2,
  MessageSquareText,
  Send,
  Sparkles,
} from "lucide-react";
import {
  analyzeSession,
  askSessionQuestion,
  extractSessionActionItems,
  extractSessionDecisions,
  extractSessionOpenQuestions,
  generateSessionSummary,
  getSessionQaHistory,
  summarizeSession,
  transcribeSession,
} from "../api/client";

function formatDate(iso) {
  if (!iso) return "Just now";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export default function SessionWorkspace({ session, onSessionUpdated, onNotice }) {
  const [busyAction, setBusyAction] = useState("");
  const [error, setError] = useState("");
  const [language, setLanguage] = useState("");

  const [structuredSummary, setStructuredSummary] = useState(null);
  const [decisions, setDecisions] = useState(null);
  const [actionItems, setActionItems] = useState(null);
  const [openQuestions, setOpenQuestions] = useState(null);

  const [qaHistory, setQaHistory] = useState([]);
  const [qaLatest, setQaLatest] = useState(null);
  const [qaLoadingHistory, setQaLoadingHistory] = useState(false);
  const [qaAsking, setQaAsking] = useState(false);
  const [qaError, setQaError] = useState("");
  const [question, setQuestion] = useState("");

  useEffect(() => {
    setError("");
    setLanguage("");
    setStructuredSummary(null);
    setDecisions(null);
    setActionItems(null);
    setOpenQuestions(null);
    setQaLatest(null);
    setQaError("");
    setQuestion("");

    let cancelled = false;
    async function loadHistory() {
      setQaLoadingHistory(true);
      try {
        const res = await getSessionQaHistory(session.session_id);
        if (!cancelled) {
          setQaHistory(Array.isArray(res?.history) ? res.history : []);
        }
      } catch {
        if (!cancelled) {
          setQaHistory([]);
        }
      } finally {
        if (!cancelled) setQaLoadingHistory(false);
      }
    }
    loadHistory();
    return () => {
      cancelled = true;
    };
  }, [session.session_id]);

  const hasTranscript = Boolean(session.transcript && session.transcript.trim());
  const legacySummary = session.summary;

  async function runAction(actionKey, fn) {
    setError("");
    setBusyAction(actionKey);
    try {
      await fn();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Operation failed.");
    } finally {
      setBusyAction("");
    }
  }

  function handleTranscribe() {
    return runAction("transcribe", async () => {
      const data = await transcribeSession(session.session_id);
      setLanguage(data.language || "");
      onSessionUpdated({
        ...session,
        transcript: data.text,
        status: "transcribed",
      });
      onNotice(`Transcription complete (${data.language || "detected"}).`);
    });
  }

  function handleSummarize() {
    return runAction("summarize", async () => {
      const data = await summarizeSession(session.session_id);
      const { session_id: _sid, ...summaryPayload } = data;
      onSessionUpdated({
        ...session,
        summary: summaryPayload,
        status: "summarized",
      });
      onNotice("Summary generated with Mistral.");
    });
  }

  function handleAnalyze() {
    return runAction("analyze", async () => {
      const data = await analyzeSession(session.session_id);
      setStructuredSummary(data.summary);
      setDecisions(data.decisions || []);
      setActionItems(data.action_items || []);
      setOpenQuestions(data.open_questions || []);
      onSessionUpdated({
        ...session,
        status: "summarized",
      });
      onNotice("Full meeting analysis complete.");
    });
  }

  function handleGranularSummary() {
    return runAction("summary", async () => {
      const data = await generateSessionSummary(session.session_id);
      const { session_id: _sid, ...summaryObj } = data;
      setStructuredSummary(summaryObj);
      onNotice("Executive summary updated.");
    });
  }

  function handleDecisions() {
    return runAction("decisions", async () => {
      const data = await extractSessionDecisions(session.session_id);
      setDecisions(data.decisions || []);
      onNotice("Key decisions extracted.");
    });
  }

  function handleActionItems() {
    return runAction("action-items", async () => {
      const data = await extractSessionActionItems(session.session_id);
      setActionItems(data.action_items || []);
      onNotice("Action items extracted.");
    });
  }

  function handleOpenQuestions() {
    return runAction("open-questions", async () => {
      const data = await extractSessionOpenQuestions(session.session_id);
      setOpenQuestions(data.open_questions || []);
      onNotice("Open questions extracted.");
    });
  }

  async function handleAskQuestion(e) {
    e.preventDefault();
    const cleaned = question.trim();
    if (!cleaned) {
      setQaError("Enter a question about the transcript.");
      return;
    }
    setQaError("");
    setQaAsking(true);
    try {
      const res = await askSessionQuestion(session.session_id, {
        question: cleaned,
      });
      setQaHistory(Array.isArray(res.history) ? res.history : []);
      setQaLatest(res);
      setQuestion("");
    } catch (err) {
      setQaError(err instanceof Error ? err.message : "Unable to answer question.");
    } finally {
      setQaAsking(false);
    }
  }

  return (
    <section className="ws-panel" aria-label="Selected session workspace">
      <div className="ws-header">
        <div>
          <div className="eyebrow">
            <span className="eyebrow-dot" /> SESSION WORKSPACE
          </div>
          <h2>{session.filename}</h2>
          <div className="ws-meta">
            <span>Created {formatDate(session.created_at)}</span>
            <span>·</span>
            <span className="ws-status-badge">{session.status}</span>
            {language && (
              <>
                <span>·</span>
                <span>Language: {language}</span>
              </>
            )}
          </div>
        </div>

        <div className="ws-actions">
          <button
            type="button"
            className="primary-btn"
            disabled={Boolean(busyAction)}
            onClick={handleTranscribe}
          >
            {busyAction === "transcribe" ? (
              <Loader2 size={15} className="ws-spin" />
            ) : (
              <AudioLines size={15} />
            )}
            {busyAction === "transcribe"
              ? "Transcribing..."
              : hasTranscript
              ? "Re-transcribe"
              : "Transcribe"}
          </button>

          <button
            type="button"
            className="secondary-btn ws-btn"
            disabled={!hasTranscript || Boolean(busyAction)}
            onClick={handleSummarize}
            title={!hasTranscript ? "Transcribe the session first" : undefined}
          >
            {busyAction === "summarize" ? (
              <Loader2 size={15} className="ws-spin" />
            ) : (
              <FileText size={15} />
            )}
            {busyAction === "summarize" ? "Summarizing..." : "Summarize"}
          </button>

          <button
            type="button"
            className="secondary-btn ws-btn"
            disabled={!hasTranscript || Boolean(busyAction)}
            onClick={handleAnalyze}
            title={!hasTranscript ? "Transcribe the session first" : undefined}
          >
            {busyAction === "analyze" ? (
              <Loader2 size={15} className="ws-spin" />
            ) : (
              <Sparkles size={15} />
            )}
            {busyAction === "analyze" ? "Analyzing..." : "Full Analysis"}
          </button>
        </div>
      </div>

      {error && (
        <div className="ws-alert error" role="alert">
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      <div className="ws-grid">
        {/* Transcript card */}
        <div className="ws-card">
          <div className="ws-card-head">
            <h3>
              <AudioLines size={16} /> Transcript
            </h3>
            {hasTranscript && (
              <span className="ws-count">{session.transcript.split(/\s+/).length} words</span>
            )}
          </div>
          {hasTranscript ? (
            <pre className="ws-transcript">{session.transcript}</pre>
          ) : (
            <div className="ws-empty">
              Click <strong>Transcribe</strong> to generate a timestamped transcript with Whisper.
            </div>
          )}
        </div>

        {/* Summary & Intelligence card */}
        <div className="ws-card">
          <div className="ws-card-head">
            <h3>
              <Sparkles size={16} /> Meeting Intelligence
            </h3>
            <div className="ws-mini-actions">
              <button
                type="button"
                disabled={!hasTranscript || Boolean(busyAction)}
                onClick={handleGranularSummary}
              >
                {busyAction === "summary" ? "..." : "Summary"}
              </button>
              <button
                type="button"
                disabled={!hasTranscript || Boolean(busyAction)}
                onClick={handleDecisions}
              >
                {busyAction === "decisions" ? "..." : "Decisions"}
              </button>
              <button
                type="button"
                disabled={!hasTranscript || Boolean(busyAction)}
                onClick={handleActionItems}
              >
                {busyAction === "action-items" ? "..." : "Actions"}
              </button>
              <button
                type="button"
                disabled={!hasTranscript || Boolean(busyAction)}
                onClick={handleOpenQuestions}
              >
                {busyAction === "open-questions" ? "..." : "Questions"}
              </button>
            </div>
          </div>

          {!structuredSummary &&
          decisions === null &&
          actionItems === null &&
          openQuestions === null &&
          !legacySummary ? (
            <div className="ws-empty">
              {hasTranscript
                ? "Run Summarize or Full Analysis to extract summaries, decisions, action items, and open questions."
                : "Transcribe this session first to unlock Mistral meeting intelligence."}
            </div>
          ) : (
            <div className="ws-insights-body">
              {structuredSummary ? (
                <div className="ws-block">
                  <h4>Overview</h4>
                  <p>{structuredSummary.overview}</p>
                  {structuredSummary.topics?.length > 0 && (
                    <div className="ws-tags">
                      {structuredSummary.topics.map((topic, idx) => (
                        <span className="ws-tag" key={`${topic}-${idx}`}>
                          {topic}
                        </span>
                      ))}
                    </div>
                  )}
                  {structuredSummary.key_points?.length > 0 && (
                    <>
                      <h4>Key Points</h4>
                      <ul>
                        {structuredSummary.key_points.map((pt, idx) => (
                          <li key={idx}>{pt}</li>
                        ))}
                      </ul>
                    </>
                  )}
                  {structuredSummary.timestamps?.length > 0 && (
                    <div className="ws-tags">
                      {structuredSummary.timestamps.map((ts, idx) => (
                        <span className="ws-ts" key={`${ts}-${idx}`}>
                          {ts}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                legacySummary && (
                  <div className="ws-block">
                    {legacySummary.title && <h4>{legacySummary.title}</h4>}
                    <p>{legacySummary.overview}</p>
                    {legacySummary.key_points?.length > 0 && (
                      <>
                        <h4>Key Points</h4>
                        <ul>
                          {legacySummary.key_points.map((pt, idx) => (
                            <li key={idx}>{pt}</li>
                          ))}
                        </ul>
                      </>
                    )}
                    {legacySummary.decisions?.length > 0 && decisions === null && (
                      <>
                        <h4>Decisions</h4>
                        <ul>
                          {legacySummary.decisions.map((d, idx) => (
                            <li key={idx}>{d}</li>
                          ))}
                        </ul>
                      </>
                    )}
                    {legacySummary.action_items?.length > 0 && actionItems === null && (
                      <>
                        <h4>Action Items</h4>
                        <ul>
                          {legacySummary.action_items.map((a, idx) => (
                            <li key={idx}>{a}</li>
                          ))}
                        </ul>
                      </>
                    )}
                    {legacySummary.open_questions?.length > 0 && openQuestions === null && (
                      <>
                        <h4>Open Questions</h4>
                        <ul>
                          {legacySummary.open_questions.map((q, idx) => (
                            <li key={idx}>{q}</li>
                          ))}
                        </ul>
                      </>
                    )}
                  </div>
                )
              )}

              {decisions !== null && (
                <div className="ws-block">
                  <h4>
                    <CheckCircle2 size={14} /> Decisions ({decisions.length})
                  </h4>
                  {decisions.length === 0 ? (
                    <p className="ws-muted">No explicit decisions identified.</p>
                  ) : (
                    <ul className="ws-struct-list">
                      {decisions.map((d, idx) => (
                        <li key={idx}>
                          <div className="ws-struct-main">
                            {d.timestamp && <span className="ws-ts">{d.timestamp}</span>}
                            <strong>{d.decision}</strong>
                          </div>
                          {(d.context || d.owner) && (
                            <small>
                              {[d.owner ? `Owner: ${d.owner}` : "", d.context]
                                .filter(Boolean)
                                .join(" · ")}
                            </small>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              {actionItems !== null && (
                <div className="ws-block">
                  <h4>
                    <ListChecks size={14} /> Action Items ({actionItems.length})
                  </h4>
                  {actionItems.length === 0 ? (
                    <p className="ws-muted">No action items identified.</p>
                  ) : (
                    <ul className="ws-struct-list">
                      {actionItems.map((a, idx) => (
                        <li key={idx}>
                          <div className="ws-struct-main">
                            {a.timestamp && <span className="ws-ts">{a.timestamp}</span>}
                            <strong>{a.task}</strong>
                          </div>
                          {(a.assignee || a.due_date || a.priority) && (
                            <small>
                              {[
                                a.assignee ? `Assignee: ${a.assignee}` : "",
                                a.due_date ? `Due: ${a.due_date}` : "",
                                a.priority ? `Priority: ${a.priority}` : "",
                              ]
                                .filter(Boolean)
                                .join(" · ")}
                            </small>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}

              {openQuestions !== null && (
                <div className="ws-block">
                  <h4>
                    <HelpCircle size={14} /> Open Questions ({openQuestions.length})
                  </h4>
                  {openQuestions.length === 0 ? (
                    <p className="ws-muted">No open questions identified.</p>
                  ) : (
                    <ul className="ws-struct-list">
                      {openQuestions.map((q, idx) => (
                        <li key={idx}>
                          <div className="ws-struct-main">
                            {q.timestamp && <span className="ws-ts">{q.timestamp}</span>}
                            <strong>{q.question}</strong>
                          </div>
                          {(q.owner || q.context) && (
                            <small>
                              {[q.owner ? `Owner: ${q.owner}` : "", q.context]
                                .filter(Boolean)
                                .join(" · ")}
                            </small>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Timestamp-grounded Q&A */}
      <div className="ws-card ws-qa-card">
        <div className="ws-card-head">
          <h3>
            <MessageSquareText size={16} /> Timestamp-Grounded Meeting Q&amp;A
          </h3>
          {qaLoadingHistory && <span className="ws-count">Loading history...</span>}
        </div>

        {qaError && (
          <div className="ws-alert error" role="alert">
            <AlertCircle size={16} />
            <span>{qaError}</span>
          </div>
        )}

        <div className="ws-qa-thread">
          {qaHistory.length === 0 ? (
            <div className="ws-empty">
              {hasTranscript
                ? "Ask a question about this recording to retrieve timestamp-grounded answers."
                : "Transcribe this session before asking questions."}
            </div>
          ) : (
            qaHistory.map((msg, idx) => (
              <div className={`ws-qa-msg ${msg.role}`} key={idx}>
                <span className="ws-qa-role">
                  {msg.role === "user" ? "You" : "VidscenAi"}
                </span>
                <p>{msg.content}</p>
              </div>
            ))
          )}
        </div>

        {qaLatest && (qaLatest.timestamps?.length > 0 || qaLatest.sources?.length > 0) && (
          <div className="ws-qa-grounding">
            {qaLatest.timestamps?.length > 0 && (
              <div className="ws-tags">
                <span className="ws-grounding-label">
                  <Clock3 size={12} /> Cited timestamps:
                </span>
                {qaLatest.timestamps.map((ts, idx) => (
                  <span className="ws-ts" key={`${ts}-${idx}`}>
                    {ts}
                  </span>
                ))}
              </div>
            )}
            {qaLatest.sources?.length > 0 && (
              <details className="ws-sources">
                <summary>Retrieved transcript excerpts ({qaLatest.sources.length})</summary>
                <ul>
                  {qaLatest.sources.map((src, idx) => (
                    <li key={idx}>
                      {src.timestamps?.length > 0 && (
                        <span className="ws-ts">{src.timestamps.join(" ")}</span>
                      )}
                      <span>{src.excerpt}</span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        )}

        <form className="ws-qa-form" onSubmit={handleAskQuestion}>
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={
              hasTranscript
                ? "Ask anything discussed in this session..."
                : "Transcribe session first to ask questions..."
            }
            disabled={!hasTranscript || qaAsking}
          />
          <button
            type="submit"
            className="primary-btn"
            disabled={!hasTranscript || qaAsking}
          >
            {qaAsking ? <Loader2 size={15} className="ws-spin" /> : <Send size={15} />}
            {qaAsking ? "Asking..." : "Ask"}
          </button>
        </form>
      </div>
    </section>
  );
}
