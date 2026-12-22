import React, { useState } from "react";
import { ArrowRight, Eye, EyeOff, Globe, LogIn, UserPlus, X } from "lucide-react";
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
 * KAURA Landing Page & Auth Gateway
 * Serves as the futuristic first page with 3D logo, typography, orbital ring emblem,
 * and seamless glassmorphic login/signup modal interactions.
 */
export function AuthGateway({
  mode = "landing",
  onChangeMode,
  onLogin,
  onSignUp,
  loading = false,
  error = "",
  statusInfo = null,
}) {
  return (
    <div className="kaura-landing-shell">
      {/* Background Aurora Lighting Elements */}
      <div className="kaura-bg-glow top-left-glow" />
      <div className="kaura-bg-glow top-right-glow" />
      <div className="kaura-bg-glow bottom-glow" />
      <div className="kaura-bg-wave kaura-wave-top" />
      <div className="kaura-bg-wave kaura-wave-bottom" />

      {/* Top Navbar */}
      <header className="kaura-navbar">
        <div className="kaura-nav-brand" onClick={() => onChangeMode("landing")}>
          <img src="/kaura-logo.png" alt="SmartKhata" className="kaura-nav-logo" />
          <span className="kaura-nav-title">SmartKhata</span>
        </div>
        <div className="kaura-nav-actions">
          <button
            type="button"
            className="kaura-btn-signin"
            onClick={() => onChangeMode("login")}
          >
            Sign In
          </button>
          <button
            type="button"
            className="kaura-btn-signup"
            onClick={() => onChangeMode("signup")}
          >
            Sign Up
          </button>
        </div>
      </header>

      {/* Main Hero Container */}
      <main className="kaura-hero-main">
        <div className="kaura-hero-container">
          {/* Left Column: Welcome Typography & CTA */}
          <div className="kaura-hero-left">
            <h1 className="kaura-hero-heading">
              <span className="kaura-welcome">Welcome to</span>
              <span className="kaura-brand-highlight">SmartKhata</span>
            </h1>
            <p className="kaura-hero-tagline">
              Your voice-first kirana ledger, protected before you open the register.
            </p>
            <button
              type="button"
              className="kaura-hero-cta"
              onClick={() => onChangeMode("signup")}
            >
              <span>Get Started</span>
              <ArrowRight size={20} className="kaura-cta-arrow" />
            </button>
          </div>

          {/* Right Column: Floating Frosted Glass Card with 3D Emblem & Neon Orbital Ring */}
          <div className="kaura-hero-right">
            <div className="kaura-glass-card-wrapper">
              <img
                src="/kaura-3d-symbol.png"
                alt="SmartKhata 3D Emblem"
                className="kaura-3d-card-img"
              />
            </div>
          </div>
        </div>
      </main>

      {/* Glassmorphic Auth Modal overlay when in login or signup mode */}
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
              title="Return to welcome page"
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

