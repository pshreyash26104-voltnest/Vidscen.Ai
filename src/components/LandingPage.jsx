import React, { useState } from "react";
import {
  ArrowRight,
  AudioLines,
  CheckCircle2,
  Clock3,
  Cpu,
  FileAudio,
  HelpCircle,
  Layers,
  ListChecks,
  Menu,
  MessageSquareText,
  Moon,
  ShieldCheck,
  Sparkles,
  Sun,
  UploadCloud,
  X,
} from "lucide-react";
import ParticleBackground from "./ParticleBackground";

const FEATURES = [
  {
    icon: AudioLines,
    accent: "blue",
    tag: "TRANSCRIPTION",
    title: "Timestamped AI Transcription",
    description:
      "Convert meetings and lectures into structured [MM:SS] and [HH:MM:SS] transcripts built with Whisper.",
  },
  {
    icon: Sparkles,
    accent: "violet",
    tag: "SUMMARIES",
    title: "Structured Meeting Summaries",
    description:
      "Distill long conversations into executive overviews, key discussion points, and core topics.",
  },
  {
    icon: ListChecks,
    accent: "blue",
    tag: "EXECUTION",
    title: "Decisions & Action Items",
    description:
      "Surface concrete decisions, assigned owners, due dates, and priority signals without rewatching the recording.",
  },
  {
    icon: HelpCircle,
    accent: "violet",
    tag: "CLARITY",
    title: "Open Questions Tracking",
    description:
      "Capture unresolved questions, blockers, and pending follow-ups raised during the discussion.",
  },
  {
    icon: MessageSquareText,
    accent: "blue",
    tag: "MEETING Q&A",
    title: "Timestamp-Grounded Q&A",
    description:
      "Ask questions in plain language and get answers grounded in retrieved transcript excerpts with exact timestamps.",
  },
  {
    icon: ShieldCheck,
    accent: "violet",
    tag: "ARCHITECTURE",
    title: "Built for Controlled Workflows",
    description:
      "Designed with environment-isolated API keys and modular FastAPI + React architecture ready for workspace integration.",
  },
];

const STEPS = [
  {
    number: "01",
    icon: UploadCloud,
    title: "Upload Your Recording",
    description:
      "Open the workspace and bring in an audio or video recording (MP3, WAV, M4A, MP4, MOV, or WEBM) to organize your session.",
  },
  {
    number: "02",
    icon: Cpu,
    title: "Transcribe & Analyze",
    description:
      "Our Whisper and Mistral pipeline is built to convert speech into timestamped text, executive summaries, decisions, and action items.",
  },
  {
    number: "03",
    icon: CheckCircle2,
    title: "Ask & Move Into Action",
    description:
      "Query any moment with timestamp-grounded transcript Q&A and keep every team commitment tracked in one place.",
  },
];

const PREVIEW_ITEMS = [
  {
    time: "00:20",
    label: "Decision",
    text: "Ship v2 release on May 15 with updated checklist.",
    tone: "blue",
  },
  {
    time: "00:45",
    label: "Action Item",
    text: "Update release checklist by Wednesday · Owner: Bob",
    tone: "violet",
  },
  {
    time: "01:10",
    label: "Open Question",
    text: "Confirm final pricing sign-off with finance.",
    tone: "blue",
  },
];

export default function LandingPage({ dark, onToggleTheme, onGetStarted }) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  function handleNavClick(sectionId) {
    setMobileNavOpen(false);
    const el = document.getElementById(sectionId);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  return (
    <div className={dark ? "lp dark" : "lp light"}>
      <ParticleBackground dark={dark} />
      <div className="lp-ambient lp-ambient-one" aria-hidden="true" />
      <div className="lp-ambient lp-ambient-two" aria-hidden="true" />

      <header className="lp-nav-wrap">
        <div className="lp-container lp-nav">
          <a
            href="#top"
            className="lp-brand"
            onClick={(e) => {
              e.preventDefault();
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
          >
            <span className="lp-brand-mark">
              <AudioLines size={20} />
            </span>
            <span className="lp-brand-text">
              vidscen<span className="lp-brand-ai">ai</span>
            </span>
          </a>

          <nav className="lp-nav-links" aria-label="Primary navigation">
            <a
              href="#features"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick("features");
              }}
            >
              Features
            </a>
            <a
              href="#how-it-works"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick("how-it-works");
              }}
            >
              How It Works
            </a>
            <a
              href="#about"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick("about");
              }}
            >
              About
            </a>
          </nav>

          <div className="lp-nav-actions">
            <button
              type="button"
              className="lp-icon-btn"
              onClick={onToggleTheme}
              aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
              title={dark ? "Switch to light theme" : "Switch to dark theme"}
            >
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
            <button type="button" className="lp-cta-btn lp-nav-cta" onClick={onGetStarted}>
              Get Started <ArrowRight size={15} />
            </button>
            <button
              type="button"
              className="lp-icon-btn lp-mobile-toggle"
              onClick={() => setMobileNavOpen((open) => !open)}
              aria-label={mobileNavOpen ? "Close navigation menu" : "Open navigation menu"}
              aria-expanded={mobileNavOpen}
            >
              {mobileNavOpen ? <X size={19} /> : <Menu size={19} />}
            </button>
          </div>
        </div>

        {mobileNavOpen && (
          <div className="lp-mobile-drawer">
            <a
              href="#features"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick("features");
              }}
            >
              Features
            </a>
            <a
              href="#how-it-works"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick("how-it-works");
              }}
            >
              How It Works
            </a>
            <a
              href="#about"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick("about");
              }}
            >
              About
            </a>
            <button
              type="button"
              className="lp-cta-btn lp-mobile-cta"
              onClick={() => {
                setMobileNavOpen(false);
                onGetStarted();
              }}
            >
              Get Started <ArrowRight size={16} />
            </button>
          </div>
        )}
      </header>

      <main id="top" className="lp-main">
        <section className="lp-hero lp-container">
          <div className="lp-hero-copy">
            <div className="lp-pill">
              <span className="lp-pill-dot" />
              AI MEETING INTELLIGENCE WORKSPACE
            </div>
            <h1>
              Turn Every Meeting Into <span>Action.</span>
            </h1>
            <p className="lp-hero-desc">
              VidscenAi pairs accurate AI transcription with structured meeting summaries,
              extracted decisions and action items, and timestamp-grounded meeting Q&amp;A — so
              nothing important gets lost after the call ends.
            </p>
            <div className="lp-hero-actions">
              <button type="button" className="lp-cta-btn lp-cta-lg" onClick={onGetStarted}>
                Get Started <ArrowRight size={17} />
              </button>
              <a
                href="#how-it-works"
                className="lp-ghost-btn"
                onClick={(e) => {
                  e.preventDefault();
                  handleNavClick("how-it-works");
                }}
              >
                How It Works
              </a>
            </div>
            <div className="lp-hero-meta">
              <div>
                <FileAudio size={15} />
                <span>Whisper Transcription</span>
              </div>
              <div>
                <Sparkles size={15} />
                <span>Mistral Insights</span>
              </div>
              <div>
                <Clock3 size={15} />
                <span>Timestamp Citations</span>
              </div>
            </div>
          </div>

          <div className="lp-hero-stage" aria-label="VidscenAi interface preview">
            <div className="lp-stage-glow" aria-hidden="true" />
            <div className="lp-stage-card">
              <div className="lp-stage-header">
                <div className="lp-window-dots" aria-hidden="true">
                  <span />
                  <span />
                  <span />
                </div>
                <span className="lp-stage-badge">Concept Preview · Sample Output</span>
              </div>

              <div className="lp-stage-title-row">
                <div>
                  <small>MEETING BRIEF</small>
                  <h3>Product Release Sync</h3>
                </div>
                <span className="lp-chip">
                  <Clock3 size={12} /> 31:40
                </span>
              </div>

              <div className="lp-stage-list">
                {PREVIEW_ITEMS.map((item) => (
                  <div className="lp-stage-item" key={item.time}>
                    <span className={`lp-time-badge ${item.tone}`}>[{item.time}]</span>
                    <div>
                      <strong>{item.label}</strong>
                      <p>{item.text}</p>
                    </div>
                  </div>
                ))}
              </div>

              <div className="lp-stage-qa">
                <div className="lp-qa-prompt">
                  <MessageSquareText size={14} />
                  <span>&ldquo;When did the team agree to ship v2?&rdquo;</span>
                </div>
                <div className="lp-qa-answer">
                  <Sparkles size={13} />
                  <span>
                    The team agreed to ship v2 on May 15 at <strong>[00:20]</strong>.
                  </span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section id="features" className="lp-section lp-container">
          <div className="lp-section-head">
            <div className="lp-eyebrow">CAPABILITIES</div>
            <h2>Built to understand every conversation</h2>
            <p>
              From raw meeting audio to searchable insights, VidscenAi organizes the entire
              lifecycle of a conversation.
            </p>
          </div>
          <div className="lp-features-grid">
            {FEATURES.map((feature) => {
              const Icon = feature.icon;
              return (
                <article className="lp-feature-card" key={feature.title}>
                  <div className={`lp-feature-icon ${feature.accent}`}>
                    <Icon size={20} />
                  </div>
                  <span className="lp-feature-tag">{feature.tag}</span>
                  <h3>{feature.title}</h3>
                  <p>{feature.description}</p>
                </article>
              );
            })}
          </div>
        </section>

        <section id="how-it-works" className="lp-section lp-container">
          <div className="lp-section-head">
            <div className="lp-eyebrow">WORKFLOW</div>
            <h2>How It Works</h2>
            <p>Three clear steps from recorded conversation to verified next steps.</p>
          </div>
          <div className="lp-steps-grid">
            {STEPS.map((step) => {
              const Icon = step.icon;
              return (
                <article className="lp-step-card" key={step.number}>
                  <div className="lp-step-top">
                    <span className="lp-step-num">{step.number}</span>
                    <div className="lp-step-icon">
                      <Icon size={19} />
                    </div>
                  </div>
                  <h3>{step.title}</h3>
                  <p>{step.description}</p>
                </article>
              );
            })}
          </div>
        </section>

        <section id="about" className="lp-section lp-container">
          <div className="lp-about-card">
            <div className="lp-about-main">
              <div className="lp-eyebrow">ABOUT VIDSCENAI</div>
              <h2>Clarity for teams, founders, and learners.</h2>
              <p>
                VidscenAi combines a React workspace with a modular Python intelligence engine
                powered by Whisper transcription, Mistral structured analysis, and retrieval-based
                transcript Q&amp;A. Every insight is designed to stay grounded in what was actually
                said — with timestamp references you can verify in seconds.
              </p>
            </div>
            <div className="lp-about-panel">
              <div className="lp-about-row">
                <Layers size={18} />
                <div>
                  <strong>Workspace &amp; Backend Integration</strong>
                  <p>
                    Clicking Get Started opens the workspace connected to the FastAPI backend for
                    file uploads, YouTube links, Whisper transcription, Mistral insights, and Q&amp;A.
                  </p>
                </div>
              </div>
              <div className="lp-about-row">
                <ShieldCheck size={18} />
                <div>
                  <strong>Honest Grounding</strong>
                  <p>
                    No fabricated owners, deadlines, or silent background processing — API keys stay
                    strictly server-side in environment variables.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="lp-cta-section lp-container">
          <div className="lp-final-cta">
            <div className="lp-final-glow" aria-hidden="true" />
            <div className="lp-eyebrow">READY TO EXPLORE</div>
            <h2>Turn your next conversation into clear next steps.</h2>
            <p>
              Launch the VidscenAi workspace to upload a recording, transcribe with Whisper,
              extract Mistral insights, and ask timestamp-grounded questions.
            </p>
            <button type="button" className="lp-cta-btn lp-cta-lg" onClick={onGetStarted}>
              Get Started <ArrowRight size={17} />
            </button>
          </div>
        </section>
      </main>

      <footer className="lp-footer">
        <div className="lp-container lp-footer-inner">
          <div className="lp-footer-brand">
            <span className="lp-brand-mark small">
              <AudioLines size={15} />
            </span>
            <span>
              vidscen<span className="lp-brand-ai">ai</span>
            </span>
            <small>© 2026 VidscenAi · AI Meeting Assistant</small>
          </div>
          <div className="lp-footer-links">
            <a
              href="#features"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick("features");
              }}
            >
              Features
            </a>
            <a
              href="#how-it-works"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick("how-it-works");
              }}
            >
              How It Works
            </a>
            <a
              href="#about"
              onClick={(e) => {
                e.preventDefault();
                handleNavClick("about");
              }}
            >
              About
            </a>
            <button type="button" className="lp-footer-cta" onClick={onGetStarted}>
              Workspace
            </button>
          </div>
        </div>
      </footer>
    </div>
  );
}
