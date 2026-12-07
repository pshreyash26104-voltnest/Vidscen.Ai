import React, { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { Activity, ArrowDownToLine, ArrowRight, AudioLines, Bell, BookOpen, Check, CheckCircle2, ChevronDown, Clock3, FileAudio, FileText, Film, FolderOpen, HelpCircle, LayoutDashboard, ListChecks, Menu, MessageCircle, Moon, MoreHorizontal, Plus, Search, Settings, ShieldCheck, Sparkles, Sun, UploadCloud, X, Youtube, Zap } from "lucide-react";
import "./styles.css";

const seed = [
  { id: 1, title: "Product Design Review", date: "Today · 10:30 AM", duration: "42 min", tag: "Team meeting", color: "violet", status: "Ready" },
  { id: 2, title: "Human Computer Interaction", date: "Yesterday · 2:15 PM", duration: "58 min", tag: "Lecture", color: "blue", status: "Ready" },
  { id: 3, title: "Project Planning — Sprint 04", date: "Dec 4 · 11:00 AM", duration: "31 min", tag: "Team meeting", color: "orange", status: "Ready" }
];

function App() {
  const [dark, setDark] = useState(true);
  const [active, setActive] = useState("Overview");
  const [query, setQuery] = useState("");
  const [showNew, setShowNew] = useState(false);
  const [showMenu, setShowMenu] = useState(false);
  const [source, setSource] = useState("file");
  const [url, setUrl] = useState("");
  const [file, setFile] = useState(null);
  const [meetings, setMeetings] = useState(seed);
  const [notice, setNotice] = useState("");
  const filtered = useMemo(() => meetings.filter(m => m.title.toLowerCase().includes(query.toLowerCase())), [meetings, query]);

  function createSession(e) {
    e.preventDefault();
    if (source === "file" && !file) return setNotice("Choose an audio or video file to continue.");
    if (source === "youtube" && !url.trim()) return setNotice("Paste a YouTube link to continue.");
    const title = source === "file" ? file.name.replace(/\.[^/.]+$/, "") : "YouTube session";
    setMeetings([{ id: Date.now(), title, date: "Just now · Processing not connected", duration: "—", tag: "New session", color: "violet", status: "Demo" }, ...meetings]);
    setShowNew(false); setFile(null); setUrl("");
    setNotice("Session added to the demo workspace. AI processing is not connected yet.");
  }

  return <div className={dark ? "app dark" : "app light"}>
    <aside className={`sidebar ${showMenu ? "mobile-open" : ""}`}>
      <div className="brand"><div className="brand-mark"><AudioLines size={21}/></div><span>vidscen<span className="brand-ai">ai</span></span></div>
      <div className="workspace-switch"><div className="workspace-avatar">V</div><div><strong>My workspace</strong><small>Personal space</small></div><ChevronDown size={15}/></div>
      <div className="nav-label">WORKSPACE</div>
      <nav>{[[LayoutDashboard,"Overview"],[FolderOpen,"My sessions"],[MessageCircle,"AI conversations"],[BookOpen,"Knowledge library"]].map(([Icon,name]) => <button key={name} className={`nav-item ${active === name ? "selected" : ""}`} onClick={() => {setActive(name);setShowMenu(false);}}><Icon size={18}/><span>{name}</span>{name === "My sessions" && <small className="nav-count">{meetings.length}</small>}</button>)}</nav>
      <div className="nav-label tools-label">TOOLS</div>
      <nav><button className="nav-item" onClick={() => setNotice("Exports will be enabled when the backend is connected.")}><ArrowDownToLine size={18}/><span>Exports</span></button><button className="nav-item" onClick={() => setNotice("Settings are coming in a later build stage.")}><Settings size={18}/><span>Settings</span></button></nav>
      <div className="sidebar-bottom"><div className="upgrade-card"><div className="upgrade-icon"><Sparkles size={16}/></div><strong>Your ideas, made clear.</strong><p>Turn long conversations into focused next steps.</p><button onClick={() => setShowNew(true)}>Create a session <ArrowRight size={14}/></button></div><div className="profile"><div className="profile-avatar">V</div><div><strong>My account</strong><small>Free workspace</small></div><MoreHorizontal size={18}/></div></div>
    </aside>
    <main className="main">
      <header className="topbar"><button className="icon-btn mobile-menu" onClick={() => setShowMenu(!showMenu)} aria-label="Menu"><Menu size={19}/></button><div className="breadcrumb">Workspace <span>/</span> <strong>{active}</strong></div><div className="top-actions"><div className="status-pill"><span/> All systems ready</div><button className="icon-btn" aria-label="Help" onClick={() => setNotice("Help centre coming soon.")}><HelpCircle size={18}/></button><button className="icon-btn" aria-label="Notifications" onClick={() => setNotice("You're all caught up.")}><Bell size={18}/></button><button className="icon-btn" aria-label="Toggle theme" onClick={() => setDark(!dark)}>{dark ? <Sun size={18}/> : <Moon size={18}/>}</button></div></header>
      <div className="content">
        <section className="welcome-row"><div><div className="eyebrow"><span className="eyebrow-dot"/> YOUR AI WORKSPACE</div><h1>Make every conversation <span>count.</span></h1><p className="welcome-copy">Your lectures, meetings and ideas — organised, understood and ready for action.</p></div><button className="primary-btn" onClick={() => setShowNew(true)}><Plus size={18}/> New session</button></section>
        <section className="hero-card"><div className="hero-glow"/><div className="hero-content"><div className="hero-kicker"><Sparkles size={14}/> MEET YOUR THINKING PARTNER</div><h2>Less note-taking.<br/><em>More understanding.</em></h2><p>Upload a recording or add a YouTube link. VidscenAi is designed to turn it into a searchable, structured knowledge space.</p><button className="hero-btn" onClick={() => setShowNew(true)}>Start with a recording <ArrowRight size={16}/></button></div><div className="hero-visual"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="visual-core"><AudioLines size={42}/></div><div className="float-card float-top"><Sparkles size={14}/> Smart summary <span>Ready</span></div><div className="float-card float-bottom"><ListChecks size={15}/> Action items <b>04</b></div></div><div className="hero-index">01 <span>/ 03</span></div></section>
        <section className="stats-grid"><div className="stat-card"><div className="stat-top"><span>SESSIONS</span><div className="stat-icon purple"><FileText size={17}/></div></div><div className="stat-value">{meetings.length.toString().padStart(2,"0")}<small> saved</small></div><div className="stat-foot">Your organised conversations</div></div><div className="stat-card"><div className="stat-top"><span>HOURS CAPTURED</span><div className="stat-icon blue"><Clock3 size={17}/></div></div><div className="stat-value">02.4<small> hrs</small></div><div className="stat-foot">Across your workspace</div></div><div className="stat-card"><div className="stat-top"><span>ACTION ITEMS</span><div className="stat-icon orange"><CheckCircle2 size={17}/></div></div><div className="stat-value">12<small> tracked</small></div><div className="stat-foot">Ideas turned into next steps</div></div></section>
        <section className="sessions-section"><div className="section-heading"><div><div className="eyebrow">YOUR LIBRARY</div><h2>Recent sessions</h2></div><div className="session-tools"><div className="search-box"><Search size={16}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search sessions..."/></div><button className="filter-btn" onClick={() => setQuery("")}>All sessions <ChevronDown size={14}/></button></div></div><div className="session-list">{filtered.map(m => <article className="session-row" key={m.id}><div className={`session-icon ${m.color}`}>{m.tag === "Lecture" ? <BookOpen size={19}/> : <FileAudio size={19}/>}</div><div className="session-info"><strong>{m.title}</strong><div><span>{m.date}</span><i/> <span>{m.duration}</span></div></div><span className="session-tag">{m.tag}</span><span className={`ready-tag ${m.status === "Ready" ? "" : "demo"}`}><span/>{m.status}</span><button className="row-more" onClick={() => setNotice("Session details will be available after backend integration.")}><MoreHorizontal size={19}/></button></article>)}{filtered.length === 0 && <div className="empty-state">No sessions match that search.</div>}</div><button className="view-all" onClick={() => {setActive("My sessions");setQuery("");}}>View all sessions <ArrowRight size={15}/></button></section>
        <section className="bottom-grid"><div className="tip-card"><div className="tip-icon"><Zap size={18}/></div><div><strong>A smarter way to study</strong><p>Turn long lectures into revision notes, key concepts and questions to practise.</p></div><ArrowRight size={17}/></div><div className="privacy-note"><ShieldCheck size={18}/><div><strong>Built with privacy in mind</strong><p>Privacy controls will be added with account and storage features.</p></div></div></section>
        <footer>© 2026 VidscenAi <span>Designed to make knowledge clearer.</span><span className="footer-version">PREVIEW BUILD 01</span></footer>
      </div>
    </main>
    {notice && <div className="toast"><Check size={16}/>{notice}<button onClick={() => setNotice("")}><X size={15}/></button></div>}
    {showNew && <div className="modal-backdrop" onMouseDown={e => {if(e.target === e.currentTarget) setShowNew(false);}}><form className="modal" onSubmit={createSession}><div className="modal-head"><div><div className="eyebrow">NEW WORKSPACE ITEM</div><h2>Create a session</h2><p>Bring in a recording or a YouTube video to get started.</p></div><button type="button" className="icon-btn" onClick={() => setShowNew(false)}><X size={19}/></button></div><div className="source-tabs"><button type="button" className={source === "file" ? "active" : ""} onClick={() => setSource("file")}><UploadCloud size={16}/> Upload file</button><button type="button" className={source === "youtube" ? "active" : ""} onClick={() => setSource("youtube")}><Youtube size={16}/> YouTube link</button></div>{source === "file" ? <label className="upload-zone"><input type="file" accept="audio/*,video/*" onChange={e => setFile(e.target.files?.[0] || null)}/><div className="upload-symbol"><Film size={22}/></div><strong>{file ? file.name : "Drop your recording here"}</strong><span>{file ? "File selected" : "or click to browse · MP3, WAV, MP4, M4A"}</span></label> : <label className="url-field"><span>YouTube video URL</span><div><Youtube size={17}/><input value={url} onChange={e => setUrl(e.target.value)} placeholder="https://youtube.com/watch?v=..."/></div></label>}<div className="modal-note"><ShieldCheck size={15}/> Your content is only added to this demo workspace. AI processing is not connected yet.</div><div className="modal-actions"><button type="button" className="secondary-btn" onClick={() => setShowNew(false)}>Cancel</button><button className="primary-btn" type="submit">Create session <ArrowRight size={16}/></button></div></form></div>}
  </div>;
}
createRoot(document.getElementById("root")).render(<App />);
