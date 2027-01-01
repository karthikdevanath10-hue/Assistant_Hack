import React, { useState } from "react";
import {
  ArrowRight,
  Bell,
  CheckCircle2,
  Eye,
  EyeOff,
  GitBranch,
  Globe,
  Languages,
  Lock,
  LogIn,
  Mic,
  ShieldCheck,
  Sparkles,
  Store,
  UserPlus,
  Users,
  Wallet,
  X,
} from "lucide-react";
import { validateLoginForm, validateSignUpForm } from "../utils/authHelpers";
import { SUPPORTED_LANGUAGES } from "../utils/i18n";

function PasswordInput({ id, label, value, onChange, placeholder, autoComplete }) {
  const [visible, setVisible] = useState(false);
  return (
    <label className="auth-field">
      <span>{label}</span>
      <div className="auth-password-wrap">
        <input
          id={id}
          className="text-input"
          type={visible ? "text" : "password"}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder}
          autoComplete={autoComplete}
          required
        />
        <button
          type="button"
          className="auth-eye-btn"
          onClick={() => setVisible((v) => !v)}
          aria-label={visible ? `Hide ${label}` : `Show ${label}`}
        >
          {visible ? <EyeOff size={16} /> : <Eye size={16} />}
        </button>
      </div>
    </label>
  );
}

/**
 * Login page rendered before entering the SmartKhata workspace.
 */
export function LoginPage({
  onSubmit,
  onSwitchToSignUp,
  loading = false,
  error = "",
}) {
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [localError, setLocalError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    const loginId = identifier.trim();
    const validationErr = validateLoginForm({ identifier: loginId, password });
    if (validationErr) {
      setLocalError(validationErr);
      return;
    }
    setLocalError("");
    await onSubmit({
      identifier: loginId,
      phone: loginId,
      email: loginId,
      password,
    });
  }

  const displayError = localError || error;

  return (
    <form className="auth-form" onSubmit={handleSubmit} noValidate>
      <div className="auth-card-head">
        <h2>Welcome back</h2>
        <p>Sign in to open your SmartKhata dashboard and customer ledgers.</p>
      </div>

      {displayError && (
        <div className="auth-error-banner" role="alert">
          {displayError}
        </div>
      )}

      <label className="auth-field">
        <span>Mobile Number (or Email) *</span>
        <input
          id="login-identifier"
          className="text-input"
          type="text"
          value={identifier}
          onChange={(e) => setIdentifier(e.target.value)}
          placeholder="Enter 10-digit mobile number or email"
          autoComplete="username tel"
          required
        />
      </label>

      <PasswordInput
        id="login-password"
        label="Password *"
        value={password}
        onChange={setPassword}
        placeholder="Enter your password"
        autoComplete="current-password"
      />

      <button className="btn btn-primary auth-submit-btn" type="submit" disabled={loading}>
        <LogIn size={16} /> {loading ? "Signing in..." : "Sign In"}
      </button>

      <div className="auth-switch-row">
        <span>New to SmartKhata?</span>
        <button type="button" className="auth-link-btn" onClick={onSwitchToSignUp}>
          Create an account
        </button>
      </div>
    </form>
  );
}

/**
 * Sign Up page creating a shopkeeper account before entering the dashboard.
 */
export function SignUpPage({ onSubmit, onSwitchToLogin, loading = false, error = "" }) {
  const [name, setName] = useState("");
  const [shopName, setShopName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [preferredLanguage, setPreferredLanguage] = useState(() => {
    try {
      return localStorage.getItem("preferred_language") || "hi-IN";
    } catch {
      return "hi-IN";
    }
  });
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [localError, setLocalError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    const validationErr = validateSignUpForm({ name, phone, email, password, confirmPassword });
    if (validationErr) {
      setLocalError(validationErr);
      return;
    }
    setLocalError("");
    await onSubmit({
      name: name.trim(),
      shop_name: shopName.trim() || null,
      phone: phone.trim(),
      email: email.trim() || null,
      preferred_language: preferredLanguage,
      password,
    });
  }

  const displayError = localError || error;

  return (
    <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <div className="auth-card-head">
          <h2>Create your Khata account</h2>
          <p>Sign up to access your kirana voice ledger and per-customer accounts.</p>
        </div>

        {displayError && (
          <div className="auth-error-banner" role="alert">
            {displayError}
          </div>
        )}

        <div className="auth-two-col">
          <label className="auth-field">
            <span>Full Name *</span>
            <input
              id="signup-name"
              className="text-input"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Karthik Achar"
              autoComplete="name"
              required
            />
          </label>

          <label className="auth-field">
            <span>Shop / Store Name (Optional)</span>
            <input
              id="signup-shop"
              className="text-input"
              type="text"
              value={shopName}
              onChange={(e) => setShopName(e.target.value)}
              placeholder="e.g. Sri Lakshmi Kirana"
              autoComplete="organization"
            />
          </label>
        </div>

        <div className="auth-two-col">
          <label className="auth-field">
            <span>Mobile Number * (Mandatory)</span>
            <input
              id="signup-phone"
              className="text-input"
              type="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="10-digit mobile number (e.g. 9876543210)"
              autoComplete="tel"
              required
            />
          </label>

          <label className="auth-field">
            <span>Email Address (Optional)</span>
            <input
              id="signup-email"
              className="text-input"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@gmail.com (optional)"
              autoComplete="email"
            />
          </label>
        </div>

        <label className="auth-field" style={{ gridColumn: "1 / -1" }}>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 6, fontWeight: 700 }}>
            <Globe size={15} style={{ color: "var(--accent)" }} /> Default Account Language * (डिफ़ॉल्ट भाषा)
          </span>
          <select
            id="signup-language"
            className="text-input"
            value={preferredLanguage}
            onChange={(e) => setPreferredLanguage(e.target.value)}
            style={{ fontWeight: 600 }}
          >
            {SUPPORTED_LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.flag} {l.native} · {l.en} ({l.code})
              </option>
            ))}
          </select>
          <small style={{ color: "var(--muted)", fontSize: "0.76rem", marginTop: 4 }}>
            This will be your default voice assistant, ledger, and workspace language whenever you log in.
          </small>
        </label>

        <div className="auth-two-col">
          <PasswordInput
            id="signup-password"
            label="Password (min 6 chars) *"
            value={password}
            onChange={setPassword}
            placeholder="Create password"
            autoComplete="new-password"
          />

          <PasswordInput
            id="signup-confirm-password"
            label="Confirm Password *"
            value={confirmPassword}
            onChange={setConfirmPassword}
            placeholder="Re-enter password"
            autoComplete="new-password"
          />
        </div>

        <button className="btn btn-primary auth-submit-btn" type="submit" disabled={loading}>
          <UserPlus size={16} /> {loading ? "Creating account..." : "Create Account & Enter Dashboard"}
        </button>

        <div className="auth-switch-row">
          <span>Already have an account?</span>
          <button type="button" className="auth-link-btn" onClick={onSwitchToLogin}>
            Sign in here
          </button>
        </div>
      </form>
  );
}

/**
 * SmartKhata Official Landing Page & Auth Gateway
 * Obsidian Black & Brushed Gold design with sticky navbar, product showcase,
 * features, workflow, Voqalize voice architecture callout, and auth modal.
 */
export function AuthGateway({
  mode = "landing",
  onChangeMode,
  onLogin,
  onSignUp,
  loading = false,
  error = "",
}) {
  const features = [
    {
      icon: Mic,
      title: "Voice-First Udhaar Entries",
      desc: "Record credits and payments hands-free at the counter. Speak naturally while serving customers—no typing required.",
    },
    {
      icon: Languages,
      title: "Multilingual & Code-Mixed",
      desc: "Understands Hindi, Kannada, Tamil, Telugu, and English spoken numbers including 'teen sau chaalis' and 'three-forty'.",
    },
    {
      icon: Users,
      title: "Duplicate Name Disambiguation",
      desc: "When two customers share a first name, SmartKhata pauses and asks which ledger to update before saving a rupee.",
    },
    {
      icon: GitBranch,
      title: "Auditable Instant Corrections",
      desc: "Say 'Nahi, 430' to correct the previous entry in place. Every edit is tracked in an immutable audit log—zero double counting.",
    },
    {
      icon: Bell,
      title: "Polite Opt-In Reminders",
      desc: "Send respectful payment reminders strictly to opted-in customers with automated threat and pressure guardrails.",
    },
    {
      icon: ShieldCheck,
      title: "Encrypted & DPDP Ready",
      desc: "AES-256-GCM encryption at rest for phone numbers and voice transcripts, ephemeral mode, and 1-click transcript deletion.",
    },
  ];

  const steps = [
    {
      num: "STEP 01",
      title: "Speak Naturally at Your Shop",
      desc: "Tap the gold mic and say 'Suresh ka 340 udhaar, kal 200 diya tha'—even in busy market noise.",
    },
    {
      num: "STEP 02",
      title: "Deterministic Engine Verifies",
      desc: "Our Python ledger engine computes exact balances, resolves relative dates, and confirms every rupee without LLM math errors.",
    },
    {
      num: "STEP 03",
      title: "Track, Export & Remind",
      desc: "Inspect customer totals, download clean PDF/CSV statements, or share polite receipts in one tap.",
    },
  ];

  return (
    <div className="sk-landing">
      <div className="sk-landing-grid-bg" />

      {/* Sticky Official Navbar */}
      <header className="sk-navbar">
        <button
          type="button"
          className="sk-nav-brand"
          onClick={() => onChangeMode("landing")}
        >
          <span className="sk-nav-icon">
            <Store size={19} />
          </span>
          <span className="sk-nav-wordmark">
            <strong>SmartKhata</strong>
            <span>AI Voice Ledger</span>
          </span>
        </button>

        <nav className="sk-nav-links" aria-label="Primary navigation">
          <a href="#features">Features</a>
          <a href="#how-it-works">How It Works</a>
          <a href="#voice-ai">Voice AI</a>
          <a href="#security">Security</a>
        </nav>

        <div className="sk-nav-actions">
          <button
            type="button"
            className="sk-btn-ghost"
            onClick={() => onChangeMode("login")}
          >
            Sign In
          </button>
          <button
            type="button"
            className="sk-btn-gold"
            onClick={() => onChangeMode("signup")}
          >
            <span>Get Started</span>
            <ArrowRight size={15} />
          </button>
        </div>
      </header>

      {/* Main Content */}
      <main className="sk-container">
        {/* Hero */}
        <section className="sk-hero">
          <div>
            <div className="sk-eyebrow">
              <Sparkles size={13} />
              <span>Powered by Voqalize Self-Hosted Voice AI</span>
            </div>
            <h1>
              Your Kirana Ledger,{" "}
              <span className="sk-gold-text">Run Entirely by Voice</span>
            </h1>
            <p className="sk-hero-sub">
              Replace paper notebooks and manual entry with a fast, multilingual AI
              accountant built for Indian retail counters. Exact math, encrypted
              records, and real-time voice confirmations in under a second.
            </p>
            <div className="sk-hero-ctas">
              <button
                type="button"
                className="sk-btn-gold sk-btn-lg"
                onClick={() => onChangeMode("signup")}
              >
                <span>Open Your Khata</span>
                <ArrowRight size={18} />
              </button>
              <button
                type="button"
                className="sk-btn-ghost sk-btn-lg"
                onClick={() => onChangeMode("login")}
              >
                Sign In to Store
              </button>
            </div>
            <div className="sk-hero-checks">
              <span><CheckCircle2 size={15} /> Sub-20ms fast-path</span>
              <span><CheckCircle2 size={15} /> 5 Indian languages</span>
              <span><CheckCircle2 size={15} /> Zero LLM math</span>
            </div>
          </div>

          {/* Live Ledger Preview Card (matching inside-app Obsidian & Gold UI) */}
          <div className="sk-preview-shell" aria-label="SmartKhata interface preview">
            <div className="sk-preview-top">
              <div className="sk-preview-store">
                <span className="sk-preview-badge">
                  <Store size={17} />
                </span>
                <div>
                  <strong>Kirana Digital Ledger</strong>
                  <small>SmartKhata · Voice Accountant</small>
                </div>
              </div>
              <span className="sk-live-pill">
                <span className="sk-live-dot" />
                Voice Live
              </span>
            </div>

            <div className="sk-preview-kpis">
              <div className="sk-kpi-mini">
                <span>All-Time Credit</span>
                <strong>₹6,830</strong>
              </div>
              <div className="sk-kpi-mini paid">
                <span>All-Time Paid</span>
                <strong>₹6,580</strong>
              </div>
              <div className="sk-kpi-mini due">
                <span>Net Due</span>
                <strong>₹250</strong>
              </div>
            </div>

            <div className="sk-preview-rows">
              <div className="sk-preview-row">
                <div className="sk-preview-user">
                  <span className="sk-preview-avatar">S</span>
                  <div>
                    <strong>Suresh Patel</strong>
                    <small>Credit ₹340 · Today</small>
                  </div>
                </div>
                <strong style={{ color: "#f87171" }}>₹340 due</strong>
              </div>
              <div className="sk-preview-row">
                <div className="sk-preview-user">
                  <span className="sk-preview-avatar">L</span>
                  <div>
                    <strong>Lakshmi Devi</strong>
                    <small>Settled · Verified</small>
                  </div>
                </div>
                <strong style={{ color: "#34d399" }}>₹0</strong>
              </div>
              <div className="sk-preview-row">
                <div className="sk-preview-user">
                  <span className="sk-preview-avatar">R</span>
                  <div>
                    <strong>Ramesh Gowda</strong>
                    <small>Disambiguated · Audited</small>
                  </div>
                </div>
                <strong style={{ color: "#eccb71" }}>₹430</strong>
              </div>
            </div>

            <div className="sk-voice-strip">
              <span className="sk-orb-mini">
                <Mic size={19} />
              </span>
              <div>
                <small>Voqalize Brain · Replied in 0.2s</small>
                <p>&ldquo;Suresh Patel ke khate mein ₹340 udhaar jod diya.&rdquo;</p>
              </div>
            </div>
          </div>
        </section>

        {/* Metrics Bar */}
        <section className="sk-metrics" aria-label="Key capabilities">
          <div className="sk-metric-card">
            <strong>&lt; 20 ms</strong>
            <span>Deterministic fast-path parsing</span>
          </div>
          <div className="sk-metric-card">
            <strong>5+</strong>
            <span>Indian languages &amp; code-mix</span>
          </div>
          <div className="sk-metric-card">
            <strong>AES-256</strong>
            <span>Field-level encryption at rest</span>
          </div>
          <div className="sk-metric-card">
            <strong>100%</strong>
            <span>Audited ledger math accuracy</span>
          </div>
        </section>

        {/* Features */}
        <section className="sk-section" id="features">
          <div className="sk-section-head">
            <h2>Built for Real Countertop Chaos</h2>
            <p>
              Every interaction is engineered for speed, clarity, and trust—from
              code-mixed spoken amounts to strict opt-in customer privacy.
            </p>
          </div>
          <div className="sk-features-grid">
            {features.map((f) => {
              const Icon = f.icon;
              return (
                <article className="sk-feature-card" key={f.title}>
                  <span className="sk-feature-icon">
                    <Icon size={20} />
                  </span>
                  <h3>{f.title}</h3>
                  <p>{f.desc}</p>
                </article>
              );
            })}
          </div>
        </section>

        {/* How It Works */}
        <section className="sk-section" id="how-it-works">
          <div className="sk-section-head">
            <h2>Three Steps from Voice to Verified Ledger</h2>
            <p>
              SmartKhata separates speech transport from accounting math so your
              books stay accurate on every turn.
            </p>
          </div>
          <div className="sk-steps-grid">
            {steps.map((s) => (
              <article className="sk-step-card" key={s.num}>
                <span className="sk-step-num">{s.num}</span>
                <h3>{s.title}</h3>
                <p>{s.desc}</p>
              </article>
            ))}
          </div>
        </section>

        {/* Voqalize Voice AI Callout */}
        <section className="sk-section" id="voice-ai">
          <div className="sk-voice-banner">
            <div>
              <div className="sk-eyebrow" style={{ marginBottom: 12 }}>
                <Wallet size={13} />
                <span>Self-Hosted Voice Architecture</span>
              </div>
              <h3>Powered by Voqalize Cortex &amp; SmartKhata&rsquo;s Deterministic Brain</h3>
              <p>
                Voqalize handles real-time audio, turn-taking, and low-latency
                conversations while every balance calculation, correction, and
                customer lookup executes strictly inside your encrypted Python
                ledger—never guessed by a language model.
              </p>
            </div>
            <button
              type="button"
              className="sk-btn-gold sk-btn-lg"
              onClick={() => onChangeMode("signup")}
            >
              <span>Try SmartKhata</span>
              <ArrowRight size={17} />
            </button>
          </div>
        </section>

        {/* Security Strip */}
        <section className="sk-section" id="security">
          <div className="sk-section-head" style={{ marginBottom: 22 }}>
            <h2>Privacy-First &amp; DPDP Act Aligned</h2>
            <p>
              Synthetic demo data only, encrypted phone numbers and transcripts,
              AI identity disclosure on the first turn, and one-click transcript
              wipe directly from your dashboard.
            </p>
          </div>
        </section>
      </main>

      {/* Footer */}
      <footer className="sk-footer">
        <div className="sk-container sk-footer-inner">
          <div style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
            <Lock size={14} style={{ color: "var(--accent)" }} />
            <span>SmartKhata · Secure · Private · Encrypted</span>
          </div>
          <div className="sk-footer-badges">
            <span>Voqalize × Developers Assemble</span>
          </div>
        </div>
      </footer>

      {/* Glassmorphic Obsidian-Gold Auth Modal */}
      {(mode === "login" || mode === "signup") && (
        <div
          className="kaura-auth-modal-backdrop"
          onClick={(e) => {
            if (e.target === e.currentTarget) onChangeMode("landing");
          }}
        >
          <div className="kaura-auth-modal-card">
            <button
              type="button"
              className="kaura-modal-close-btn"
              onClick={() => onChangeMode("landing")}
              aria-label="Close"
              title="Return to home page"
            >
              <X size={20} />
            </button>

            <div className="kaura-auth-modal-tabs">
              <button
                type="button"
                className={`kaura-auth-tab ${mode === "login" ? "active" : ""}`}
                onClick={() => onChangeMode("login")}
              >
                <LogIn size={15} /> Sign In
              </button>
              <button
                type="button"
                className={`kaura-auth-tab ${mode === "signup" ? "active" : ""}`}
                onClick={() => onChangeMode("signup")}
              >
                <UserPlus size={15} /> Sign Up
              </button>
            </div>

            <div className="kaura-auth-modal-content">
              {mode === "login" ? (
                <LoginPage
                  onSubmit={onLogin}
                  onSwitchToSignUp={() => onChangeMode("signup")}
                  loading={loading}
                  error={error}
                />
              ) : (
                <SignUpPage
                  onSubmit={onSignUp}
                  onSwitchToLogin={() => onChangeMode("login")}
                  loading={loading}
                  error={error}
                />
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

