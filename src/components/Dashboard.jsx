import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowDownToLine,
  ArrowRight,
  AudioLines,
  Bell,
  BookOpen,
  Check,
  CheckCircle2,
  ChevronDown,
  FileAudio,
  FileText,
  Film,
  FolderOpen,
  HelpCircle,
  LayoutDashboard,
  ListChecks,
  Loader2,
  Menu,
  MessageCircle,
  Moon,
  MoreHorizontal,
  Plus,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  UploadCloud,
  X,
  Youtube,
  Zap,
} from "lucide-react";
import {
  checkHealth,
  getApiBaseUrl,
  getSession,
  ingestYoutubeSession,
  listSessions,
  uploadSession,
} from "../api/client";
import SessionWorkspace from "./SessionWorkspace";

const YOUTUBE_HOSTS = new Set([
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "youtu.be",
]);

function isSupportedYoutubeUrl(rawUrl) {
  try {
    const parsed = new URL(rawUrl.trim());
    return (
      parsed.protocol === "https:" &&
      YOUTUBE_HOSTS.has(parsed.hostname.toLowerCase()) &&
      !parsed.username &&
      !parsed.password
    );
  } catch {
    return false;
  }
}

function formatCreatedAt(iso) {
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

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined) return "—";
  const mins = Math.max(1, Math.round(seconds / 60));
  return `${mins} min`;
}

export default function Dashboard({ dark: controlledDark, onToggleTheme, onBackToHome }) {
  const [internalDark, setInternalDark] = useState(true);
  const dark = controlledDark !== undefined ? controlledDark : internalDark;
  const toggleTheme = onToggleTheme || (() => setInternalDark((prev) => !prev));

  const [active, setActive] = useState("Overview");
  const [query, setQuery] = useState("");
  const [showNew, setShowNew] = useState(false);
  const [showMenu, setShowMenu] = useState(false);
  const [source, setSource] = useState("file");
  const [url, setUrl] = useState("");
  const [youtubeAuthorized, setYoutubeAuthorized] = useState(false);
  const [file, setFile] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [sessionsError, setSessionsError] = useState("");
  const [backendStatus, setBackendStatus] = useState("checking");
  const [uploading, setUploading] = useState(false);
  const [uploadStage, setUploadStage] = useState("");
  const [uploadError, setUploadError] = useState("");
  const [notice, setNotice] = useState("");
  const submittingRef = useRef(false);

  const loadWorkspaceData = useCallback(async () => {
    setLoadingSessions(true);
    setSessionsError("");
    try {
      await checkHealth();
      setBackendStatus("online");
    } catch {
      setBackendStatus("offline");
    }

    try {
      const items = await listSessions();
      const list = Array.isArray(items) ? items : [];
      setSessions(list);
      setSelectedId((prev) => {
        if (prev && list.some((item) => item.session_id === prev)) return prev;
        return list.length > 0 ? list[0].session_id : null;
      });
    } catch (err) {
      setSessionsError(
        err instanceof Error
          ? err.message
          : `Could not load sessions from ${getApiBaseUrl()}.`
      );
    } finally {
      setLoadingSessions(false);
    }
  }, []);

  useEffect(() => {
    loadWorkspaceData();
  }, [loadWorkspaceData]);

  const filtered = useMemo(
    () =>
      sessions.filter((m) =>
        (m.filename || "").toLowerCase().includes(query.toLowerCase())
      ),
    [sessions, query]
  );

  const selectedSession = useMemo(
    () => sessions.find((s) => s.session_id === selectedId) || null,
    [sessions, selectedId]
  );

  const transcribedCount = useMemo(
    () => sessions.filter((s) => Boolean(s.transcript)).length,
    [sessions]
  );

  const summarizedCount = useMemo(
    () => sessions.filter((s) => s.status === "summarized" || Boolean(s.summary)).length,
    [sessions]
  );

  async function handleSelectSession(sessionId) {
    setSelectedId(sessionId);
    try {
      const fresh = await getSession(sessionId);
      setSessions((prev) =>
        prev.map((item) => (item.session_id === sessionId ? fresh : item))
      );
    } catch {
      // Keep cached session entry if single-session refresh fails.
    }
  }

  function handleSessionUpdated(updated) {
    setSessions((prev) =>
      prev.map((item) =>
        item.session_id === updated.session_id ? updated : item
      )
    );
  }

  async function handleCreateSession(e) {
    e.preventDefault();
    if (submittingRef.current || uploading) return;
    setUploadError("");

    if (source === "youtube") {
      const cleanedUrl = url.trim();
      if (!cleanedUrl) {
        setUploadError("Paste a YouTube video link to continue.");
        return;
      }
      if (!isSupportedYoutubeUrl(cleanedUrl)) {
        setUploadError("Enter a valid HTTPS link from youtube.com or youtu.be.");
        return;
      }
      if (!youtubeAuthorized) {
        setUploadError(
          "Please confirm you own or are authorized to process this video."
        );
        return;
      }

      submittingRef.current = true;
      setUploading(true);
      setUploadStage("Validating link, checking limits, and downloading YouTube audio...");
      try {
        const created = await ingestYoutubeSession(cleanedUrl, {
          authorized: true,
        });
        setBackendStatus("online");
        setSessions((prev) => [created, ...prev]);
        setSelectedId(created.session_id);
        setShowNew(false);
        setFile(null);
        setUrl("");
        setYoutubeAuthorized(false);
        setUploadError("");
        setNotice(
          `Imported "${created.filename}". Click Transcribe to generate a timestamped transcript.`
        );
      } catch (err) {
        setUploadError(
          err instanceof Error ? err.message : "Could not import YouTube video."
        );
      } finally {
        submittingRef.current = false;
        setUploading(false);
        setUploadStage("");
      }
      return;
    }

    if (!file) {
      setUploadError("Choose an audio or video file to upload.");
      return;
    }

    submittingRef.current = true;
    setUploading(true);
    setUploadStage("Uploading recording to backend...");
    try {
      const created = await uploadSession(file);
      setBackendStatus("online");
      setSessions((prev) => [created, ...prev]);
      setSelectedId(created.session_id);
      setShowNew(false);
      setFile(null);
      setUrl("");
      setUploadError("");
      setNotice(`Uploaded "${created.filename}". Click Transcribe to generate a transcript.`);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      submittingRef.current = false;
      setUploading(false);
      setUploadStage("");
    }
  }

  const statusLabel =
    backendStatus === "online"
      ? "Backend connected"
      : backendStatus === "offline"
      ? "Backend offline"
      : "Checking backend...";

  return (
    <div className={dark ? "app dark" : "app light"}>
      <aside className={`sidebar ${showMenu ? "mobile-open" : ""}`}>
        <div
          className="brand"
          role={onBackToHome ? "button" : undefined}
          tabIndex={onBackToHome ? 0 : undefined}
          onClick={onBackToHome}
          onKeyDown={
            onBackToHome
              ? (e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onBackToHome();
                  }
                }
              : undefined
          }
          style={onBackToHome ? { cursor: "pointer" } : undefined}
          title={onBackToHome ? "Back to VidscenAi home" : undefined}
        >
          <div className="brand-mark">
            <AudioLines size={21} />
          </div>
          <span>
            vidscen<span className="brand-ai">ai</span>
          </span>
        </div>
        <div className="workspace-switch">
          <div className="workspace-avatar">V</div>
          <div>
            <strong>My workspace</strong>
            <small>Local prototype</small>
          </div>
          <ChevronDown size={15} />
        </div>
        <div className="nav-label">WORKSPACE</div>
        <nav>
          {[
            [LayoutDashboard, "Overview"],
            [FolderOpen, "My sessions"],
            [MessageCircle, "AI conversations"],
            [BookOpen, "Knowledge library"],
          ].map(([Icon, name]) => (
            <button
              key={name}
              className={`nav-item ${active === name ? "selected" : ""}`}
              onClick={() => {
                setActive(name);
                setShowMenu(false);
              }}
            >
              <Icon size={18} />
              <span>{name}</span>
              {name === "My sessions" && (
                <small className="nav-count">{sessions.length}</small>
              )}
            </button>
          ))}
        </nav>
        <div className="nav-label tools-label">TOOLS</div>
        <nav>
          <button
            className="nav-item"
            onClick={() =>
              setNotice("File exports (PDF/TXT) are not implemented on the backend yet.")
            }
          >
            <ArrowDownToLine size={18} />
            <span>Exports</span>
          </button>
          <button
            className="nav-item"
            onClick={() =>
              setNotice("Workspace settings are coming in a later build stage.")
            }
          >
            <Settings size={18} />
            <span>Settings</span>
          </button>
        </nav>
        <div className="sidebar-bottom">
          <div className="upgrade-card">
            <div className="upgrade-icon">
              <Sparkles size={16} />
            </div>
            <strong>Your ideas, made clear.</strong>
            <p>Turn long conversations into focused next steps.</p>
            <button
              onClick={() => {
                setUploadError("");
                setShowNew(true);
              }}
            >
              Upload a recording <ArrowRight size={14} />
            </button>
          </div>
          <div className="profile">
            <div className="profile-avatar">V</div>
            <div>
              <strong>Workspace</strong>
              <small>Session memory store</small>
            </div>
            <MoreHorizontal size={18} />
          </div>
        </div>
      </aside>
      <main className="main">
        <header className="topbar">
          <button
            className="icon-btn mobile-menu"
            onClick={() => setShowMenu(!showMenu)}
            aria-label="Menu"
          >
            <Menu size={19} />
          </button>
          <div className="breadcrumb">
            Workspace <span>/</span> <strong>{active}</strong>
          </div>
          <div className="top-actions">
            <div
              className={`status-pill ${backendStatus === "offline" ? "offline" : ""}`}
              title={`API base: ${getApiBaseUrl()}`}
            >
              <span /> {statusLabel}
            </div>
            <button
              className="icon-btn"
              aria-label="Refresh sessions"
              title="Refresh sessions from backend"
              onClick={loadWorkspaceData}
            >
              <RefreshCw size={17} className={loadingSessions ? "ws-spin" : ""} />
            </button>
            <button
              className="icon-btn"
              aria-label="Help"
              onClick={() =>
                setNotice(
                  "Upload a recording, click Transcribe, then run Summarize, Full Analysis, or Meeting Q&A."
                )
              }
            >
              <HelpCircle size={18} />
            </button>
            <button
              className="icon-btn"
              aria-label="Notifications"
              onClick={() => setNotice("You're all caught up.")}
            >
              <Bell size={18} />
            </button>
            <button
              className="icon-btn"
              aria-label="Toggle theme"
              onClick={toggleTheme}
            >
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
          </div>
        </header>
        <div className="content">
          {sessionsError && (
            <div className="ws-banner" role="alert">
              <div>
                <AlertCircle size={16} />
                <span>{sessionsError}</span>
              </div>
              <button
                type="button"
                className="secondary-btn"
                onClick={loadWorkspaceData}
              >
                Retry
              </button>
            </div>
          )}

          <section className="welcome-row">
            <div>
              <div className="eyebrow">
                <span className="eyebrow-dot" /> YOUR AI WORKSPACE
              </div>
              <h1>
                Make every conversation <span>count.</span>
              </h1>
              <p className="welcome-copy">
                Upload audio or video recordings to transcribe with Whisper, analyze with
                Mistral, and query with timestamp-grounded Q&amp;A.
              </p>
            </div>
            <button
              className="primary-btn"
              onClick={() => {
                setUploadError("");
                setShowNew(true);
              }}
            >
              <Plus size={18} /> New session
            </button>
          </section>

          <section className="hero-card">
            <div className="hero-glow" />
            <div className="hero-content">
              <div className="hero-kicker">
                <Sparkles size={14} /> MEET YOUR THINKING PARTNER
              </div>
              <h2>
                Less note-taking.
                <br />
                <em>More understanding.</em>
              </h2>
              <p>
                Upload a recording to transcribe speech, extract decisions and action items,
                and ask timestamp-grounded questions.
              </p>
              <button
                className="hero-btn"
                onClick={() => {
                  setUploadError("");
                  setShowNew(true);
                }}
              >
                Start with a recording <ArrowRight size={16} />
              </button>
            </div>
            <div className="hero-visual">
              <div className="orbit orbit-one" />
              <div className="orbit orbit-two" />
              <div className="visual-core">
                <AudioLines size={42} />
              </div>
              <div className="float-card float-top">
                <Sparkles size={14} /> Whisper + Mistral <span>API</span>
              </div>
              <div className="float-card float-bottom">
                <ListChecks size={15} /> Sessions{" "}
                <b>{sessions.length.toString().padStart(2, "0")}</b>
              </div>
            </div>
            <div className="hero-index">
              01 <span>/ 03</span>
            </div>
          </section>

          <section className="stats-grid">
            <div className="stat-card">
              <div className="stat-top">
                <span>SESSIONS</span>
                <div className="stat-icon purple">
                  <FileText size={17} />
                </div>
              </div>
              <div className="stat-value">
                {sessions.length.toString().padStart(2, "0")}
                <small> saved</small>
              </div>
              <div className="stat-foot">Loaded from backend store</div>
            </div>
            <div className="stat-card">
              <div className="stat-top">
                <span>TRANSCRIBED</span>
                <div className="stat-icon blue">
                  <AudioLines size={17} />
                </div>
              </div>
              <div className="stat-value">
                {transcribedCount.toString().padStart(2, "0")}
                <small> ready</small>
              </div>
              <div className="stat-foot">Timestamped Whisper transcripts</div>
            </div>
            <div className="stat-card">
              <div className="stat-top">
                <span>ANALYZED</span>
                <div className="stat-icon orange">
                  <CheckCircle2 size={17} />
                </div>
              </div>
              <div className="stat-value">
                {summarizedCount.toString().padStart(2, "0")}
                <small> summarized</small>
              </div>
              <div className="stat-foot">Mistral summaries &amp; insights</div>
            </div>
          </section>

          <section className="sessions-section">
            <div className="section-heading">
              <div>
                <div className="eyebrow">YOUR LIBRARY</div>
                <h2>Recent sessions</h2>
              </div>
              <div className="session-tools">
                <div className="search-box">
                  <Search size={16} />
                  <input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search sessions..."
                  />
                </div>
                <button className="filter-btn" onClick={() => setQuery("")}>
                  All sessions <ChevronDown size={14} />
                </button>
              </div>
            </div>
            <div className="session-list">
              {loadingSessions ? (
                <div className="empty-state">
                  <Loader2 size={16} className="ws-spin" style={{ verticalAlign: "middle", marginRight: 8 }} />
                  Loading sessions from backend...
                </div>
              ) : (
                <>
                  {filtered.map((m) => {
                    const isSelected = m.session_id === selectedId;
                    const isDone = m.status === "summarized" || m.status === "transcribed";
                    return (
                      <article
                        className={`session-row ${isSelected ? "ws-selected" : ""}`}
                        key={m.session_id}
                        onClick={() => handleSelectSession(m.session_id)}
                        style={{ cursor: "pointer" }}
                      >
                        <div className="session-icon violet">
                          <FileAudio size={19} />
                        </div>
                        <div className="session-info">
                          <strong>{m.filename}</strong>
                          <div>
                            <span>{formatCreatedAt(m.created_at)}</span>
                            <i /> <span>{formatDuration(m.duration_seconds)}</span>
                          </div>
                        </div>
                        <span className="session-tag">
                          {m.transcript ? "Transcribed" : "Uploaded"}
                        </span>
                        <span className={`ready-tag ${isDone ? "" : "demo"}`}>
                          <span />
                          {m.status}
                        </span>
                        <button
                          type="button"
                          className="row-more"
                          aria-label={`Open ${m.filename}`}
                          onClick={(e) => {
                            e.stopPropagation();
                            handleSelectSession(m.session_id);
                          }}
                        >
                          <MoreHorizontal size={19} />
                        </button>
                      </article>
                    );
                  })}
                  {filtered.length === 0 && (
                    <div className="empty-state">
                      {sessions.length === 0
                        ? "No sessions yet. Upload an audio or video recording to get started."
                        : "No sessions match that search."}
                    </div>
                  )}
                </>
              )}
            </div>
            <button
              className="view-all"
              onClick={() => {
                setActive("My sessions");
                setQuery("");
              }}
            >
              View all sessions <ArrowRight size={15} />
            </button>
          </section>

          {selectedSession && (
            <SessionWorkspace
              session={selectedSession}
              onSessionUpdated={handleSessionUpdated}
              onNotice={setNotice}
            />
          )}

          <section className="bottom-grid">
            <div className="tip-card">
              <div className="tip-icon">
                <Zap size={18} />
              </div>
              <div>
                <strong>Timestamp-grounded retrieval</strong>
                <p>
                  Select any transcribed session above to generate Mistral insights and ask
                  questions with timestamp citations.
                </p>
              </div>
              <ArrowRight size={17} />
            </div>
            <div className="privacy-note">
              <ShieldCheck size={18} />
              <div>
                <strong>Environment-isolated credentials</strong>
                <p>
                  Mistral API keys remain strictly on the FastAPI backend; sessions reset
                  when the prototype backend restarts.
                </p>
              </div>
            </div>
          </section>
          <footer>
            © 2026 VidscenAi <span>Designed to make knowledge clearer.</span>
            <span className="footer-version">PHASE 2 CONNECTED</span>
          </footer>
        </div>
      </main>
      {notice && (
        <div className="toast">
          <Check size={16} />
          {notice}
          <button onClick={() => setNotice("")}>
            <X size={15} />
          </button>
        </div>
      )}
      {showNew && (
        <div
          className="modal-backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget && !uploading) setShowNew(false);
          }}
        >
          <form className="modal" onSubmit={handleCreateSession}>
            <div className="modal-head">
              <div>
                <div className="eyebrow">NEW WORKSPACE ITEM</div>
                <h2>Create a session</h2>
                <p>Upload a recording or paste an authorized YouTube video URL.</p>
              </div>
              <button
                type="button"
                className="icon-btn"
                disabled={uploading}
                onClick={() => setShowNew(false)}
              >
                <X size={19} />
              </button>
            </div>
            <div className="source-tabs">
              <button
                type="button"
                disabled={uploading}
                className={source === "file" ? "active" : ""}
                onClick={() => {
                  setSource("file");
                  setUploadError("");
                }}
              >
                <UploadCloud size={16} /> Upload file
              </button>
              <button
                type="button"
                disabled={uploading}
                className={source === "youtube" ? "active" : ""}
                onClick={() => {
                  setSource("youtube");
                  setUploadError("");
                }}
              >
                <Youtube size={16} /> YouTube link
              </button>
            </div>
            {source === "file" ? (
              <label className="upload-zone">
                <input
                  type="file"
                  disabled={uploading}
                  accept=".mp3,.wav,.m4a,.aac,.ogg,.flac,.mp4,.mov,.mkv,.webm,.mpeg,.mpga,audio/*,video/*"
                  onChange={(e) => {
                    setFile(e.target.files?.[0] || null);
                    setUploadError("");
                  }}
                />
                <div className="upload-symbol">
                  <Film size={22} />
                </div>
                <strong>{file ? file.name : "Drop your recording here"}</strong>
                <span>
                  {file
                    ? `${(file.size / (1024 * 1024)).toFixed(2)} MB selected`
                    : "or click to browse · MP3, WAV, M4A, MP4, MOV, WEBM"}
                </span>
              </label>
            ) : (
              <div className="ws-yt-box">
                <label className="url-field" style={{ paddingBottom: 12 }}>
                  <span>YouTube video URL</span>
                  <div>
                    <Youtube size={17} />
                    <input
                      type="url"
                      disabled={uploading}
                      value={url}
                      onChange={(e) => {
                        setUrl(e.target.value);
                        setUploadError("");
                      }}
                      placeholder="https://www.youtube.com/watch?v=..."
                    />
                  </div>
                </label>
                <label className="ws-checkbox">
                  <input
                    type="checkbox"
                    disabled={uploading}
                    checked={youtubeAuthorized}
                    onChange={(e) => {
                      setYoutubeAuthorized(e.target.checked);
                      setUploadError("");
                    }}
                  />
                  <span>
                    I confirm I own or am authorized to process this YouTube video.
                  </span>
                </label>
              </div>
            )}
            {uploading && uploadStage && (
              <div className="ws-alert info" role="status">
                <Loader2 size={15} className="ws-spin" />
                <span>{uploadStage}</span>
              </div>
            )}
            {uploadError && (
              <div className="ws-alert error" role="alert">
                <AlertCircle size={15} />
                <span>{uploadError}</span>
              </div>
            )}
            <div className="modal-note">
              <ShieldCheck size={15} />{" "}
              {source === "file"
                ? "Uploaded recordings are stored temporarily on the backend so Whisper and Mistral can process them."
                : "Audio is downloaded safely within duration/size limits without bypassing restrictions, DRM, or private access controls."}
            </div>
            <div className="modal-actions">
              <button
                type="button"
                className="secondary-btn"
                disabled={uploading}
                onClick={() => setShowNew(false)}
              >
                Cancel
              </button>
              <button
                className="primary-btn"
                type="submit"
                disabled={uploading}
              >
                {uploading ? (
                  <>
                    <Loader2 size={15} className="ws-spin" />{" "}
                    {source === "youtube" ? "Importing..." : "Uploading..."}
                  </>
                ) : (
                  <>
                    {source === "youtube" ? "Import & continue" : "Upload & continue"}{" "}
                    <ArrowRight size={16} />
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
