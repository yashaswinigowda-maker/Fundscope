import { useEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowDownToLine, BarChart3, Bot, Building2, ChevronDown,
  Copy, FileText, Globe2, GraduationCap, Info, Languages, Landmark, LayoutDashboard, MapPin,
  Menu, Mic, Moon, PieChart as PieIcon, Send, ShieldCheck, Sparkles, Sun, Trash2, Wallet,
  X, Zap,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import rawDashboard from "./data/dashboard.json";

const TEMPORARY_45S_OVERRIDE = {
  series: "45S",
  sanctioned: 8021800,
  projects: 1230,
  sanctionedPresent: 1230,
  totalSanctioned: 57474350,
  totalProjects: 11266,
};

const dashboard = {
  ...rawDashboard,
  overview: {
    ...rawDashboard.overview,
    sanctioned: TEMPORARY_45S_OVERRIDE.totalSanctioned,
    totalSanctioned: TEMPORARY_45S_OVERRIDE.totalSanctioned,
    projects: TEMPORARY_45S_OVERRIDE.totalProjects,
  },
  series: rawDashboard.series.map((row) =>
    row.series === TEMPORARY_45S_OVERRIDE.series
      ? {
          ...row,
          sanctioned: TEMPORARY_45S_OVERRIDE.sanctioned,
          projects: TEMPORARY_45S_OVERRIDE.projects,
          sanctionedPresent: TEMPORARY_45S_OVERRIDE.sanctionedPresent,
        }
      : row,
  ),
};
import { AssistantChart, DistributionChart, QualityChart, SanctionedSeriesChart, TrendChart } from "./components/Charts";
import { EmptyState, PageHeading, Panel, ViewAll } from "./components/Panel";
import KarnatakaMap from "./KarnatakaMap.jsx";

const navigation = [
  { to: "/", key: "dashboard", icon: LayoutDashboard, end: true },
  { to: "/funding", key: "funding", icon: BarChart3 },
  { to: "/colleges", key: "colleges", icon: GraduationCap },
  { to: "/assistant", key: "assistant", icon: Bot },
  { to: "/reports", key: "reports", icon: FileText },
  { to: "/about", key: "about", icon: Info },
];

const money = (amount) => `₹${Math.round(amount || 0).toLocaleString("en-IN")}`;
const sanctionedSummary = (row) => {
  if (!row.sanctionedPresent) return "Not available";
  const amount = money(row.sanctioned);
  return row.sanctionedPresent < row.projects
    ? `${amount} (${row.sanctionedPresent.toLocaleString("en-IN")} of ${row.projects.toLocaleString("en-IN")} projects)`
    : amount;
};
const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const shortMoney = (amount) => {
  if (amount >= 10000000) return `₹${(amount / 10000000).toFixed(2)} Cr`;
  if (amount >= 100000) return `₹${(amount / 100000).toFixed(1)} L`;
  return money(amount);
};

function Logo() {
  return <Link to="/" className="brand" aria-label="FundScope home">
    <span className="brand-mark">FS</span>
    <span className="brand-copy"><b>FundScope</b><small>Explore • Analyse • Understand</small></span>
  </Link>;
}

function Header({ theme, setTheme }) {
  const { t, i18n } = useTranslation();
  const [menuOpen, setMenuOpen] = useState(false);
  return (
    <header className="topbar">
      <Logo />
      <button className="mobile-menu" aria-label="Toggle navigation" onClick={() => setMenuOpen(!menuOpen)}>{menuOpen ? <X /> : <Menu />}</button>
      <nav className={`main-nav ${menuOpen ? "nav-open" : ""}`}>
        {navigation.map(({ to, key, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end} onClick={() => setMenuOpen(false)} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
            <Icon size={15} strokeWidth={2.2} /><span>{t(`nav.${key}`)}</span>
          </NavLink>
        ))}
      </nav>
      <div className="top-actions">
        <label className="language-select" aria-label="Select language">
          <Languages size={14} />
          <select value={i18n.language} onChange={(event) => i18n.changeLanguage(event.target.value)}>
            <option value="en">English</option><option value="kn">ಕನ್ನಡ</option><option value="hi">हिन्दी</option>
          </select>
          <ChevronDown size={12} />
        </label>
        <span className="location-badge"><MapPin size={13} /> Karnataka – KSCST SPP</span>
        <button className="theme-toggle" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}>
          {theme === "dark" ? <Moon size={14} /> : <Sun size={14} />}
          <span className="toggle-knob" />
        </button>
      </div>
    </header>
  );
}

function Hero() {
  const { t } = useTranslation();
  return (
    <section className="hero">
      <div className="globe-orbit orbit-one" /><div className="globe-orbit orbit-two" />
      <div className="hero-copy">
        <div className="hero-kicker"><span className="live-dot" /> KSCST STUDENT PROJECT PROGRAMME</div>
        <h1>{t("heroLead")}<br /><span>{t("heroFocus")}</span></h1>
        <p>{t("heroSubtitle")}</p>
        <div className="hero-meta"><span><ShieldCheck size={14} /> Source-backed records</span><span className="sample-note">Extracted from KSCST SPP PDFs · 2026-12-29</span></div>
      </div>
      <div className="hero-building" aria-hidden="true">
        <img src="/kscst-building.svg" alt="" />
      </div>
      <div className="hero-grid-glow" />
    </section>
  );
}

function Sparkline({ data, color }) {
  const max = Math.max(...data.filter((value) => value != null), 1);
  const segments = [];
  let segment = [];
  data.forEach((value, index) => {
    if (value == null) {
      if (segment.length) segments.push(segment);
      segment = [];
      return;
    }
    segment.push(`${(index / Math.max(data.length - 1, 1)) * 100},${30 - (value / max) * 25}`);
  });
  if (segment.length) segments.push(segment);
  return <svg className="sparkline" viewBox="0 0 100 34" preserveAspectRatio="none" aria-hidden="true">
    {segments.map((points, index) => <polyline key={index} points={points.join(" ")} fill="none" stroke={color} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />)}
  </svg>;
}

function KpiCard({ icon: Icon, title, value, note, color, spark }) {
  return (
    <article className={`kpi-card ${color}`}>
      <div className="kpi-icon"><Icon size={23} strokeWidth={2.1} /></div>
      <div className="kpi-main"><span>{title}</span><strong>{value}</strong><small>{note}</small></div>
      <Sparkline data={spark} color={`var(--${color})`} />
    </article>
  );
}

function KPIs() {
  const { overview, series } = dashboard;
  const spark = series.map((item) => item.sanctioned);
  return (
    <div className="kpi-grid">
      <KpiCard icon={Wallet} color="blue" title="Total Sanctioned Funding" value={money(overview.totalSanctioned)} note={`${overview.sanctionedCoveragePercent}% amount coverage`} spark={spark} />
      <KpiCard icon={Zap} color="purple" title="Total Sponsored Projects" value={overview.projects.toLocaleString("en-IN")} note={`+${overview.projectGrowthFromFirstSeriesPercent}% project refs vs 40S`} spark={series.map((item) => item.projects)} />
      <KpiCard icon={Landmark} color="cyan" title="Colleges Covered" value={overview.colleges.toLocaleString("en-IN")} note="Colleges from 2016 to 2026" spark={series.map((item) => item.colleges)} />
    </div>
  );
}

function TopColleges({ navigate }) {
  return (
    <Panel title="Top 5 Colleges by Funding" icon={GraduationCap} action={<ViewAll onClick={() => navigate("/colleges")} />}>
      <div className="college-table-wrap">
        <table className="college-table">
          <thead><tr><th>#</th><th>College Name</th><th>Projects</th><th style={{ width: 105, textAlign: "right" }}>Sanctioned</th></tr></thead>
          <tbody>{dashboard.topColleges.slice(0, 5).map((college, index) => (
            <tr key={college.name}><td className="rank" style={{ padding: "5px 6px" }}>{index + 1}</td><td title={college.name} style={{ padding: "5px 6px", maxWidth: 160, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{college.shortName}</td><td style={{ padding: "5px 6px" }}>{college.projects}</td><td style={{ padding: "5px 6px", width: 105, textAlign: "right" }}><div style={{ whiteSpace: "nowrap" }}>{money(college.sanctioned)}</div><div style={{ fontSize: "10px", color: "#94a3b8", whiteSpace: "nowrap", textAlign: "right", lineHeight: 1.2 }}>{college.sanctionedPresent} of {college.projects} projects</div></td></tr>
          ))}</tbody>
        </table>
      </div>
      <p className="panel-footnote">Ranked by verified sanctioned amount</p>
    </Panel>
  );
}

function DistrictParticipation() {
  const [districtCounts, setDistrictCounts] = useState(null);
  const [error, setError] = useState("");
  const [retryTick, setRetryTick] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    const loadDistricts = async () => {
      try {
        const response = await fetch(`${API_BASE}/api/dashboard`, {
          cache: "no-store",
          signal: controller.signal,
        });
        if (!response.ok) throw new Error(`The funding API returned HTTP ${response.status}.`);
        const result = await response.json();
        if (!Array.isArray(result.district_distribution)) {
          throw new Error("The funding API returned invalid district data.");
        }
        setDistrictCounts(Object.fromEntries(
          result.district_distribution.map(({ district, project_refs }) => [district, project_refs]),
        ));
      } catch (loadError) {
        if (loadError.name !== "AbortError") setError(loadError.message);
      }
    };
    loadDistricts();
    return () => controller.abort();
  }, [retryTick]);

  return (
    <Panel title="District-wise Participation" icon={MapPin} className="district-panel">
      {districtCounts ? (
        <KarnatakaMap data={districtCounts} />
      ) : (
        <div className="empty-state">
          <EmptyState label={error || "Loading district participation…"} />
          {error && (
            <button type="button" className="export-button" onClick={() => setRetryTick((t) => t + 1)}>
              Retry
            </button>
          )}
        </div>
      )}
    </Panel>
  );
}

function AssistantResultTable({ rows, title, collegeName }) {
  const fields = [
    ["college_name", "College"],
    ["project_ref", "Project"],
    ["district", "District"],
    ["department", "Department"],
    ["academic_year", "Academic year"],
    ["spp_series", "Series"],
    ["project_refs", "Projects"],
    ["project_count", "Projects"],
    ["amount_records", "Projects with sanctioned amounts"],
    ["sanctioned_total_inr", "Sanctioned amount"],
    ["sanctioned_amount", "Sanctioned amount"],
  ].filter(([key]) => rows.some((row) => Object.hasOwn(row, key)));
  if (collegeName && !fields.some(([key]) => key === "college_name")) {
    fields.unshift(["college_name", "College"]);
  }
  if (!fields.length) return null;

  return (
    <div className="assistant-result-table">
      {title && <h4>{title}</h4>}
      <div className="full-table-wrap">
        <table className="full-table">
          <thead><tr>{fields.map(([, label]) => <th key={label}>{label}</th>)}</tr></thead>
          <tbody>{rows.map((row, index) => (
            <tr key={row.project_ref || row.college_name || index}>
              {fields.map(([key]) => {
                const value = key === "college_name" && collegeName ? (row[key] || collegeName) : row[key];
                const amountCount = row.sanctioned_records ?? row.amount_records;
                const formatted = key.endsWith("_inr") || key === "sanctioned_amount"
                  ? (value == null
                    ? "Not available"
                    : key === "sanctioned_total_inr" && row.project_refs != null && amountCount < row.project_refs
                      ? `${money(value)} (${amountCount.toLocaleString("en-IN")} of ${row.project_refs.toLocaleString("en-IN")} projects)`
                      : money(value))
                  : (value ?? "Not available");
                return <td key={key}>{formatted}</td>;
              })}
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}

function assistantRows(analytics = {}) {
  if (Array.isArray(analytics.rows) && analytics.rows.length) return analytics.rows;
  if (Array.isArray(analytics.projects) && analytics.projects.length) return analytics.projects;
  return [];
}

function assistantChart(message) {
  const chart = message.chart;
  if (!chart) return chart;
  const rows = message.analytics?.rows || message.analytics?.year_wise_breakup || [];
  if (!rows.length) return chart;
  const isTrend = /year|trend/i.test(chart.title || "");
  const yearsBySeries = Object.fromEntries(
    rows.filter((row) => row.spp_series && row.academic_year)
      .map((row) => [row.spp_series, row.academic_year]),
  );
  const sanctionedCoverage = Object.fromEntries(rows.flatMap((row) => {
    const label = row.spp_series
      ? yearsBySeries[row.spp_series] || row.spp_series
      : row.college_name || row.department || row.name || row.project_ref;
    const available = row.sanctioned_records ?? row.amount_records;
    const projects = row.project_refs ?? row.total_projects;
    return label != null && available != null && projects != null
      ? [[label, { available, projects }]]
      : [];
  }));
  return {
    ...chart,
    x: isTrend ? chart.x.map((series) => yearsBySeries[series] || series) : chart.x,
    sanctionedCoverage: Object.keys(sanctionedCoverage).length ? sanctionedCoverage : undefined,
  };
}

function AssistantSummaryTable({ analytics }) {
  const fields = [
    ["sanctioned_total_inr", "Sanctioned total"],
    ["project_records", "Project records"],
    ["sanctioned_records", "Records with sanctioned amounts"],
  ].filter(([key]) => analytics && Object.hasOwn(analytics, key));
  if (!fields.length) return null;
  return (
    <div className="assistant-result-table">
      <div className="full-table-wrap">
        <table className="full-table">
          <thead><tr><th>Measure</th><th>Value</th></tr></thead>
          <tbody>{fields.map(([key, label]) => (
            <tr key={key}>
              <td>{label}</td>
              <td>{key.endsWith("_inr")
                ? (analytics[key] == null
                  ? "Not available"
                  : key === "sanctioned_total_inr" && analytics.sanctioned_records != null && analytics.project_records != null && analytics.sanctioned_records < analytics.project_records
                    ? `${money(analytics[key])} (${analytics.sanctioned_records.toLocaleString("en-IN")} of ${analytics.project_records.toLocaleString("en-IN")} projects)`
                    : money(analytics[key]))
                : Number(analytics[key]).toLocaleString("en-IN")}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}

function sanitizedAssistantResult(result) {
  const removeReleaseFields = (value) => {
    if (Array.isArray(value)) return value.map(removeReleaseFields);
    if (!value || typeof value !== "object") return value;
    return Object.fromEntries(
      Object.entries(value)
        .filter(([key]) => !/release/i.test(key))
        .map(([key, item]) => [key, removeReleaseFields(item)]),
    );
  };
  const analytics = removeReleaseFields(result.analytics || {});
  const hasReleaseText = /release/i.test(result.answer);
  let answer = result.answer;
  if (hasReleaseText) {
    let total = analytics.sanctioned_total_inr ?? analytics.total_sanctioned_inr;
    let available = analytics.sanctioned_records;
    let projects = analytics.project_records;
    if (Array.isArray(analytics.rows) && analytics.rows.length) {
      const rows = analytics.rows;
      total ??= rows.reduce((sum, row) => sum + (row.sanctioned_total_inr || 0), 0);
      available ??= rows.reduce((sum, row) => sum + (row.sanctioned_records || 0), 0);
      projects ??= rows.reduce((sum, row) => sum + (row.project_refs || 0), 0);
    }
    answer = available === 0 || total == null
      ? "Sanctioned amount is not available in the matching records."
      : `Verified sanctioned amount: ${money(total)}${available != null && projects != null
        ? ` (${available.toLocaleString("en-IN")} of ${projects.toLocaleString("en-IN")} projects)`
        : ""}.`;
  }
  const chart = result.chart
    ? (() => {
        const series = result.chart.series?.filter((item) => !/release/i.test(item.name || ""));
        const includesReleasedSeries = result.chart.series?.some((item) => /release/i.test(item.name || ""));
        const title = /release/i.test(result.chart.title || "") || includesReleasedSeries
          ? (/year|trend/i.test(result.chart.title) ? "Year-wise Sanctioned Amounts" : "Sanctioned amount by series")
          : result.chart.title;
        return { ...result.chart, title, series, y: series?.[0]?.data || [] };
      })()
    : result.chart;
  return { answer, analytics, chart };
}

function Assistant({ compact = false }) {
  const { i18n } = useTranslation();
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [listening, setListening] = useState(false);
  const [connection, setConnection] = useState("checking");
  const recognitionRef = useRef(null);
  const requestRef = useRef(null);
  const endOfMessagesRef = useRef(null);

  useEffect(() => {
    let active = true;
    const checkConnection = async () => {
      try {
        const response = await fetch(`${API_BASE}/health`, { cache: "no-store" });
        const health = await response.json();
        if (active) setConnection(response.ok && health.status === "ok" ? "online" : "offline");
      } catch {
        if (active) setConnection("offline");
      }
    };
    checkConnection();
    const interval = window.setInterval(checkConnection, 30000);
    window.addEventListener("focus", checkConnection);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener("focus", checkConnection);
      requestRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    endOfMessagesRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, busy]);

  const respond = async (question) => {
    const text = question.trim();
    if (!text || requestRef.current) return;
    setMessages((items) => [...items, { role: "user", text }]);
    setQuery("");
    setBusy(true);
    setNotice("");
    const controller = new AbortController();
    requestRef.current = controller;
    try {
      const response = await fetch(`${API_BASE}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: text }),
        signal: controller.signal,
      });
      const result = await response.json().catch(() => null);
      if (!response.ok) {
        throw new Error(result?.detail || `The funding API returned HTTP ${response.status}.`);
      }
      if (!result || typeof result.answer !== "string") {
        throw new Error("The funding API returned an unexpected response.");
      }
      setConnection("online");
      const assistantResult = sanitizedAssistantResult(result);
      setMessages((items) => [...items, {
        role: "assistant",
        query: text,
        text: assistantResult.answer,
        chart: assistantResult.chart,
        analytics: assistantResult.analytics,
      }]);
    } catch (error) {
      if (error.name !== "AbortError" && requestRef.current === controller) {
        if (error instanceof TypeError) setConnection("offline");
        setMessages((items) => [...items, {
          role: "assistant",
          text: `I could not retrieve an answer from the funding API. ${error.message}`,
          error: true,
        }]);
      }
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;
        setBusy(false);
      }
    }
  };

  const suggestions = [
    "Which college received the highest funding?",
    "Show year-wise funding trends.",
    "Compare funding across colleges.",
    "Which department received the highest funding?",
    "Show the top 10 funded projects.",
    "What is the total sanctioned funding?",
    "Show year-wise sanctioned amounts by series.",
    "Summarize the latest available KSCST funding records.",
  ];
  const clearChat = () => {
    requestRef.current?.abort();
    requestRef.current = null;
    setMessages([]);
    setBusy(false);
    setNotice("");
  };
  const copyAnswer = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      setNotice("Response copied.");
    } catch {
      setNotice("Could not copy the response from this browser.");
    }
  };
  const startVoiceInput = () => {
    if (listening) {
      recognitionRef.current?.stop();
      return;
    }
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setNotice("Voice input is not available in this browser.");
      return;
    }
    const recognition = new SpeechRecognition();
    recognitionRef.current = recognition;
    recognition.lang = { kn: "kn-IN", hi: "hi-IN" }[i18n.language] || "en-IN";
    recognition.onresult = (event) => {
      setQuery(event.results[0][0].transcript);
      setNotice("");
      setListening(false);
    };
    recognition.onerror = (event) => {
      setNotice(`Voice input failed: ${event.error}.`);
      setListening(false);
    };
    recognition.onend = () => setListening(false);
    setNotice("");
    setListening(true);
    recognition.start();
  };
  return (
    <section className={`assistant-card ${compact ? "assistant-compact" : "assistant-workspace"}`}>
      <div className="assistant-heading">
        <div className="assistant-title"><span className="assistant-title-icon"><Bot size={20} /></span><span><strong>FundScope AI Assistant</strong><small>Your intelligent KSCST funding research assistant.</small></span></div>
        <span className={`online-badge status-${connection}`} role="status"><i />{connection === "checking" ? "Checking API" : connection === "online" ? "API online" : "API offline"}</span>
        <button className="clear-chat" type="button" onClick={clearChat} aria-label="Clear chat"><Trash2 size={14} />Clear chat</button>
      </div>
      <div className={`chat-messages ${messages.length ? "has-messages" : "is-empty"}`} aria-live="polite">
        {!messages.length && <div className="assistant-intro">
          <div className="robot-illustration" aria-hidden="true"><div className="robot-aura" /><div className="robot-head"><span /><span /></div><div className="robot-body" /><div className="robot-arm arm-left" /><div className="robot-arm arm-right" /></div>
          <h2>Explore KSCST SPP records</h2>
          <p>Ask a question for a concise answer and explore the results in a chart or table.</p>
        </div>}
        {messages.map((message, index) => (
          <article key={`${message.role}-${index}`} className={`chat-message ${message.role} ${message.error ? "message-error" : ""}`}>
            <div className="message-label">{message.role === "assistant" ? "FundScope AI" : "You"}</div>
            <p className="message-text">{message.text}</p>
            {message.chart && (
              /comparison|year-wise|trend/i.test(message.chart.title || "")
                || message.chart.type === "line"
                || /\b(compare|comparison|versus|vs\.?)\b/i.test(message.query || "")
                ? <AssistantChart chart={assistantChart(message)} compact={compact} />
                : <AssistantResultTable
                    rows={assistantRows(message.analytics)}
                    title={message.chart.title}
                    collegeName={message.analytics?.college_name}
                  />
            )}
            {!message.chart && assistantRows(message.analytics).length > 0 && (
              <AssistantResultTable
                rows={assistantRows(message.analytics)}
                collegeName={message.analytics?.college_name}
              />
            )}
            {!message.chart && assistantRows(message.analytics).length === 0 && (
              <AssistantSummaryTable analytics={message.analytics} />
            )}
            {message.role === "assistant" && !message.error && <button className="copy-response" type="button" onClick={() => copyAnswer(message.text)}><Copy size={13} />Copy response</button>}
          </article>
        ))}
        {busy && <div className="chat-message assistant typing" role="status"><div className="message-label">FundScope AI</div><span>Searching processed records and PDF sources</span><i /><i /><i /></div>}
        <div ref={endOfMessagesRef} />
      </div>
      <div className="suggestion-area">
        <div className="suggestion-heading"><Sparkles size={14} /> Suggested questions</div>
        <div className={`suggestions ${compact ? "compact-suggestions" : ""}`}>
          {(compact ? suggestions.slice(0, 2) : suggestions).map((item) => <button key={item} type="button" disabled={busy} onClick={() => respond(item)}>{item}</button>)}
        </div>
      </div>
      <form className="chat-form" onSubmit={(event) => { event.preventDefault(); respond(query); }}>
        <input aria-label="Ask about KSCST funding" placeholder="Ask a question about colleges, projects, departments or funding..." value={query} onChange={(event) => setQuery(event.target.value)} />
        <button className={`voice-button ${listening ? "listening" : ""}`} type="button" aria-label={listening ? "Stop voice input" : "Voice input"} onClick={startVoiceInput}><Mic size={15} /></button>
        <button className="send-button" type="submit" disabled={!query.trim() || busy} aria-label="Send message"><Send size={15} /></button>
      </form>
      {notice && <p className="assistant-notice" role="status">{notice}</p>}
      <div className="assistant-source"><FileText size={13} /> Answers include concise summaries with charts or tables.</div>
    </section>
  );
}

function DashboardPage() {
  const navigate = useNavigate();
  const trend = dashboard.series;
  return (
    <>
      <Hero />
      <KPIs />
      <div className="dashboard-layout">
        <div className="analytics-area">
          <div className="top-charts">
            <Panel title="Year-wise Sanctioned Amount" icon={BarChart3}>
              <TrendChart data={trend} />
              <p className="panel-footnote">Missing sanctioned amounts are shown as gaps, not zero.</p>
            </Panel>
            <Panel title="Funding Distribution" icon={PieIcon}>
              <DistributionChart data={dashboard.departments} total={dashboard.overview.projects} />
              <p className="panel-footnote">Projects by department</p>
            </Panel>
            <TopColleges navigate={navigate} />
          </div>
          <div className="bottom-charts">
            <DistrictParticipation />
            <Panel title="Sanctioned amount by series" icon={BarChart3}>
              <SanctionedSeriesChart data={trend} />
              <p className="panel-footnote">Amounts are incomplete; missing values are not treated as zero.</p>
            </Panel>
            <Panel title="Data Quality Overview" icon={ShieldCheck}>
              <QualityChart data={dashboard.quality} />
              <p className="panel-footnote">Duplicate flags can overlap missing-amount records.</p>
            </Panel>
          </div>
        </div>
        <Assistant compact />
      </div>
    </>
  );
}

function FundingPage() {
  return <main className="content-page">
    <PageHeading eyebrow="FUNDING ANALYTICS" title="Funding, with context." description="Explore sanctioned amounts across SPP series." />
    <div className="page-stat-row"><div className="page-stat"><span>Verified sanctioned amount</span><b>{money(dashboard.overview.totalSanctioned)}</b><small>From {dashboard.overview.sanctionedPresent.toLocaleString("en-IN")} records with an extracted amount</small></div><div className="page-stat"><span>Project records</span><b>{dashboard.overview.projects.toLocaleString("en-IN")}</b><small>Across SPP series 40S–49S</small></div></div>
    <div className="page-chart-grid">
      <Panel title="Year-wise Sanctioned Amount" icon={BarChart3} className="page-wide-panel"><TrendChart data={dashboard.series} /><p className="panel-footnote">Sanctioned bars are partial where project coverage is below 100%; missing values are gaps.</p></Panel>
      <Panel title="Sanctioned amount by series" icon={Wallet}><SanctionedSeriesChart data={dashboard.series} /></Panel>
    </div>
  </main>;
}

function CollegesPage() {
  const [search, setSearch] = useState("");
  const filtered = useMemo(() => dashboard.colleges.filter((item) => item.name.toLowerCase().includes(search.toLowerCase())), [search]);
  return <main className="content-page">
    <PageHeading eyebrow="COLLEGE INSIGHTS" title="Funding across Karnataka." description="Search colleges and compare their recorded projects and verified sanctioned amounts." />
    <div className="college-search"><Building2 size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search college name..." aria-label="Search college name" /><span>{filtered.length} colleges</span></div>
    <Panel title="College Funding Overview" icon={GraduationCap}>
      {filtered.length ? <div className="full-table-wrap"><table className="full-table"><thead><tr><th>Rank</th><th>College</th><th>District</th><th>Projects</th><th>Amount records</th><th>Sanctioned total</th></tr></thead><tbody>
        {filtered.slice(0, 50).map((college, index) => <tr key={college.name}><td>{index + 1}</td><td>{college.name}</td><td>{college.district || "Not mapped"}</td><td>{college.projects}</td><td>{college.sanctionedPresent}</td><td>{sanctionedSummary(college)}</td></tr>)}
      </tbody></table></div> : <EmptyState label="No colleges match your search." />}
      <p className="panel-footnote">Showing up to 50 matching colleges. Amount totals exclude records where the sanctioned amount was not extracted.</p>
    </Panel>
  </main>;
}

function AssistantPage() {
  return <main className="content-page assistant-page"><Assistant /></main>;
}

function ReportsPage() {
  const createCsv = () => {
    const rows = [["Series", "Academic year", "Projects", "Projects with sanctioned amount", "Sanctioned total"], ...dashboard.series.map((row) => [row.series, row.year, row.projects, row.sanctionedPresent, sanctionedSummary(row)])];
    const csv = rows.map((row) => row.map((field) => `"${String(field).replaceAll('"', '""')}"`).join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url; link.download = "fundscope-series-summary.csv"; link.click();
    URL.revokeObjectURL(url);
  };
  return <main className="content-page">
    <PageHeading eyebrow="REPORTS" title="Share the evidence." description="Export an at-a-glance summary of series-level records in CSV format." />
    <Panel title="KSCST SPP Series Summary" icon={FileText} action={<button className="export-button" onClick={createCsv}><ArrowDownToLine size={14} /> Download CSV</button>}>
      <div className="full-table-wrap"><table className="full-table"><thead><tr><th>Series</th><th>Academic year</th><th>Projects</th><th>Sanctioned total</th></tr></thead><tbody>
        {dashboard.series.map((row) => <tr key={row.series}><td>{row.series}</td><td>{row.year}</td><td>{row.projects.toLocaleString("en-IN")}</td><td>{sanctionedSummary(row)}</td></tr>)}
      </tbody></table></div>
      <p className="panel-footnote">Download contains only available extracted aggregates. Missing values are labeled, not inferred.</p>
      <p className="panel-footnote">45S: recommended budget from the KSCST PDF, added manually.</p>
    </Panel>
  </main>;
}

function AboutPage() {
  return <main className="content-page">
    <PageHeading eyebrow="ABOUT FUNDSCOPE" title="Understand the records." description="FundScope helps explore Karnataka State Council for Science and Technology (KSCST) Student Project Programme records." />
    <div className="about-grid"><Panel title="What this dashboard covers" icon={Globe2}><p className="about-copy">The dashboard summarizes available KSCST SPP project records from 40S to 49S, including project participation, college coverage and extracted sanctioned amounts.</p></Panel>
      <Panel title="Data transparency" icon={ShieldCheck}><p className="about-copy">{dashboard.overview.projects.toLocaleString("en-IN")} project references are included. Sanctioned amounts are present for {dashboard.overview.sanctionedPresent.toLocaleString("en-IN")} records; other amounts remain missing. These figures are sample data and should be verified against source PDFs.</p></Panel>
    </div>
  </main>;
}

function Footer() {
  return <footer className="footer"><div><b>FundScope</b><span /> KSCST Student Project Funding Analytics Platform</div><div>Powered by KSCST SPP Records <span /> 2016 – 2026</div></footer>;
}

export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem("fundscope-theme") || "dark");
  const location = useLocation();
  const updateTheme = (nextTheme) => {
    setTheme(nextTheme);
    localStorage.setItem("fundscope-theme", nextTheme);
  };
  return (
    <div className={`app-shell theme-${theme} ${location.pathname === "/assistant" ? "assistant-shell" : ""}`}>
      <div className="ambient-globe" aria-hidden="true" />
      <Header theme={theme} setTheme={updateTheme} />
      <div className="page-content">
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/funding" element={<FundingPage />} />
          <Route path="/colleges" element={<CollegesPage />} />
          <Route path="/assistant" element={<AssistantPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/about" element={<AboutPage />} />
          <Route path="*" element={<DashboardPage />} />
        </Routes>
      </div>
      <Footer />
    </div>
  );
}
