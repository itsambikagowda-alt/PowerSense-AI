const { useState, useEffect, useRef, useCallback } = React;

const API_HOST = window.location.hostname === "localhost" ? "localhost" : "127.0.0.1";
const API_BASE = `http://${API_HOST}:5000/api`;

const DEMO_EMAIL = "demo@powersense.ai";
const DEMO_PASSWORD = "PowerSense2026!";


const TRANSLATIONS = {
  "English": {
    home: "Home", devices: "Devices", analytics: "Analytics", alerts: "Alerts",
    history: "History", profile: "Profile", settings: "Settings",
    overviewTitle: "Energy Overview", voltage: "Voltage", current: "Current",
    activePower: "Active Power", energyToday: "Energy Today",
    connected: "Connected", offline: "Offline", logout: "Logout", askAi: "Ask AI",
    settingsTitle: "Appearance, Sound & Localization",
    alertRulesTitle: "Alert Thresholds & Monitoring Rules",
    savePrefs: "Save Preferences", resetDefaults: "Reset Defaults",
  },
  "Kannada (ಕನ್ನಡ)": {
    home: "ಮುಖಪುಟ", devices: "ಸಾಧನಗಳು", analytics: "ವಿಶ್ಲೇಷಣೆ", alerts: "ಎಚ್ಚರಿಕೆಗಳು",
    history: "ಇತಿಹಾಸ", profile: "ಪ್ರೊಫೈಲ್", settings: "ಸೆಟ್ಟಿಂಗ್‌ಗಳು",
    overviewTitle: "ಶಕ್ತಿ ಅವಲೋಕನ", voltage: "ವೋಲ್ಟೇಜ್", current: "ಕರೆಂಟ್",
    activePower: "ಸಕ್ರಿಯ ಶಕ್ತಿ", energyToday: "ಇಂದಿನ ಬಳಕೆ",
    connected: "ಸಂಪರ್ಕಿತ", offline: "ಆಫ್‌ಲೈನ್", logout: "ಲಾಗ್ ಔಟ್", askAi: "AI ಕೇಳಿ",
    settingsTitle: "ವಿನ್ಯಾಸ, ಶಬ್ದ ಮತ್ತು ಭಾಷೆ",
    alertRulesTitle: "ಎಚ್ಚರಿಕೆ ಮಿತಿಗಳು ಮತ್ತು ನಿಯಮಗಳು",
    savePrefs: "ಸೆಟ್ಟಿಂಗ್ಸ್ ಉಳಿಸಿ", resetDefaults: "ಡೀಫಾಲ್ಟ್‌ಗೆ ಮರುಹೊಂದಿಸಿ",
  },
  "Hindi (हिन्दी)": {
    home: "होम", devices: "उपकरण", analytics: "विश्लेषण", alerts: "अलर्ट",
    history: "इतिहास", profile: "प्रोफ़ाइल", settings: "सेटिंग्स",
    overviewTitle: "ऊर्जा अवलोकन", voltage: "वोल्टेज", current: "करंट",
    activePower: "सक्रिय शक्ति", energyToday: "आज की ऊर्जा",
    connected: "कनेक्टेड", offline: "ऑफ़लाइन", logout: "लॉग आउट", askAi: "AI से पूछें",
    settingsTitle: "थीम, ध्वनि और भाषा",
    alertRulesTitle: "अलर्ट सीमाएं और नियम",
    savePrefs: "सेटिंग्स सहेजें", resetDefaults: "रीसेट करें",
  },
};

const APPLIANCES_META = [
  { id: "light", name: "LED Light", watts: 12, icon: "💡", defaultOn: true },
  { id: "fan", name: "Ceiling Fan", watts: 75, icon: "🌀", defaultOn: true },
  { id: "tv", name: "Television", watts: 110, icon: "📺", defaultOn: false },
  { id: "fridge", name: "Refrigerator", watts: 150, icon: "❄️", defaultOn: true },
  { id: "ac", name: "Air Conditioner", watts: 1200, icon: "🌬️", defaultOn: false },
];

const TYPO_EMAIL_DOMAINS = {
  "gamil.com": "gmail.com",
  "gmial.com": "gmail.com",
  "gmal.com": "gmail.com",
  "gmail.co": "gmail.com",
  "yaho.com": "yahoo.com",
  "yahooo.com": "yahoo.com",
  "hotmal.com": "hotmail.com",
  "outlok.com": "outlook.com",
};

function validateEmailAddress(email) {
  const value = String(email || "").trim().toLowerCase();
  const re = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
  if (!re.test(value)) return "Enter a valid email address (e.g. name@example.com).";
  const [localPart, domainPart] = value.split("@");
  if (/^\d+$/.test(localPart)) return "Email username cannot contain only numbers.";
  if (TYPO_EMAIL_DOMAINS[domainPart]) {
    return `Invalid email domain '${domainPart}'. Did you mean '@${TYPO_EMAIL_DOMAINS[domainPart]}'?`;
  }
  return null;
}

function validatePasswordStrength(password) {
  if (typeof password !== "string" || password.length < 4) {
    return "Password must be at least 4 characters long.";
  }
  if (!/[A-Za-z]/.test(password)) return "Password must include at least one letter.";
  if (!/\d/.test(password)) return "Password must include at least one number.";
  if (!/[^A-Za-z0-9]/.test(password)) return "Password must include at least one special character.";
  return null;
}


function playUiTone(type = "tap") {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = type === "alert" ? "triangle" : "sine";
    osc.frequency.setValueAtTime(type === "alert" ? 660 : type === "success" ? 540 : 420, ctx.currentTime);
    gain.gain.setValueAtTime(0.05, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + (type === "alert" ? 0.18 : 0.07));
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + (type === "alert" ? 0.19 : 0.08));
  } catch {}
}

async function apiRequest(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const text = await res.text();
  let data;
  try {
    data = JSON.parse(text);
  } catch {
    throw new Error(`Invalid response from backend (${res.status})`);
  }
  if (!res.ok || data.status === "error") {
    throw new Error(data.message || `HTTP ${res.status}`);
  }
  return data;
}

/* ==================== REUSABLE UI COMPONENTS ==================== */

function TiltKpiCard({ title, value, unit, subtitle, accentClass, decimals = 2 }) {
  const cardRef = useRef(null);
  const numRef = useRef(null);
  const prevVal = useRef(0);

  useEffect(() => {
    if (typeof anime === "undefined" || !numRef.current) return;
    const numeric = Number(value);
    if (!Number.isFinite(numeric)) {
      numRef.current.textContent = "--";
      return;
    }
    const counter = { val: prevVal.current };
    anime({
      targets: counter,
      val: numeric,
      duration: 650,
      easing: "easeOutExpo",
      update: () => {
        if (numRef.current) {
          numRef.current.textContent = counter.val.toFixed(decimals);
        }
      },
    });
    prevVal.current = numeric;
  }, [value, decimals]);

  const handleMove = (e) => {
    const el = cardRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    el.style.transform = `perspective(700px) rotateX(${(-y * 8).toFixed(2)}deg) rotateY(${(x * 8).toFixed(2)}deg) translateY(-2px)`;
  };

  const handleLeave = () => {
    if (cardRef.current) {
      cardRef.current.style.transform = "perspective(700px) rotateX(0deg) rotateY(0deg) translateY(0px)";
    }
  };

  return (
    <div
      ref={cardRef}
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      className="tilt-card glass-panel relative overflow-hidden rounded-2xl border border-slate-200/80 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 p-5 shadow-lg"
    >
      <div className={`absolute -right-6 -top-6 h-24 w-24 rounded-full blur-2xl opacity-30 ${accentClass}`} />
      <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">{title}</p>
      <div className="mt-3 flex items-baseline gap-1.5">
        <span ref={numRef} className="font-display text-3xl font-bold text-slate-900 dark:text-white">--</span>
        <span className="text-sm font-semibold text-indigo-500 dark:text-indigo-400">{unit}</span>
      </div>
      <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">{subtitle}</p>
    </div>
  );
}

function EChartBox({ option, height = 280, deps = [] }) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);

  useEffect(() => {
    if (typeof echarts === "undefined" || !containerRef.current) return;
    if (!chartRef.current) {
      chartRef.current = echarts.init(containerRef.current);
    }
    const handleResize = () => chartRef.current?.resize();
    window.addEventListener("resize", handleResize);
    return () => {
      window.removeEventListener("resize", handleResize);
    };
  }, []);

  useEffect(() => {
    if (chartRef.current && option) {
      chartRef.current.setOption(option, true);
      setTimeout(() => chartRef.current?.resize(), 50);
    }
  }, [option, ...deps]);

  useEffect(() => {
    return () => {
      chartRef.current?.dispose();
      chartRef.current = null;
    };
  }, []);

  return <div ref={containerRef} style={{ width: "100%", height: `${height}px` }} />;
}

/* ==================== MAIN APP ==================== */

function App() {
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem("ps_v2_theme") !== "light");
  const [user, setUser] = useState(null);
  const [activeTab, setActiveTab] = useState("overview");
  const [backendConnected, setBackendConnected] = useState(false);
  const [toasts, setToasts] = useState([]);

  // Auth states
  const [authMode, setAuthMode] = useState("login"); // login | register
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authName, setAuthName] = useState("");
  const [authConfirm, setAuthConfirm] = useState("");
  const [otpStep, setOtpStep] = useState(false);
  const [otpCode, setOtpCode] = useState("");
  const [authMsg, setAuthMsg] = useState({ text: "", ok: false });
  const [authBusy, setAuthBusy] = useState(false);

  // Dashboard & data states
  const [dashboard, setDashboard] = useState(null);
  const [usagePeriod, setUsagePeriod] = useState("week");
  const [usageData, setUsageData] = useState([]);
  const [forecastHistory, setForecastHistory] = useState([]);
  const [anomalyHistory, setAnomalyHistory] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [alertFilter, setAlertFilter] = useState("all");
  const [personalHistory, setPersonalHistory] = useState([]);
  const [datasetHistory, setDatasetHistory] = useState([]);
  const [appliances, setAppliances] = useState([]);
  const [calcHours, setCalcHours] = useState({ light: 6, fan: 8, tv: 4, fridge: 24, ac: 5 });
  const [calcRate, setCalcRate] = useState(7);

  // Profile & Settings states
  const [profile, setProfile] = useState({ name: "", email: "", phone: "", location: "", meter_id: "", role: "user", reading_count: 0 });
  const [profileExtras, setProfileExtras] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem("ps_v2_profile_extras") || "{}") || {};
    } catch { return {}; }
  });
  const [profileSubTab, setProfileSubTab] = useState("account");
  const [historySearch, setHistorySearch] = useState("");
  const [historyView, setHistoryView] = useState("personal");
  const [pwForm, setPwForm] = useState({ current_password: "", new_password: "", confirm: "" });
  const [uiPrefs, setUiPrefs] = useState(() => {
    try {
      return {
        bgTheme: "indigo",
        soundEffects: true,
        touchSound: true,
        pushNotifications: true,
        weeklySummary: false,
        language: "English",
        currency: "₹ INR",
        ...JSON.parse(localStorage.getItem("ps_v2_ui_prefs") || "{}"),
      };
    } catch {
      return { bgTheme: "indigo", soundEffects: true, touchSound: true, pushNotifications: true, weeklySummary: false, language: "English", currency: "₹ INR" };
    }
  });
  const [alertSettings, setAlertSettings] = useState({
    anomaly_alerts: true, over_current_alerts: true, high_energy_alerts: true, forecast_alerts: true,
    current_threshold: 10, high_energy_threshold: 40, forecast_threshold: 40,
  });

  // Chat states
  const [chatOpen, setChatOpen] = useState(false);
  const [chatMessages, setChatMessages] = useState([
    { sender: "bot", text: "Hi! Ask me about your live readings, devices, alerts, forecast, or ways to save energy." }
  ]);
  const [chatInput, setChatInput] = useState("");
  const [chatBusy, setChatBusy] = useState(false);
  const chatEndRef = useRef(null);

  // Race-free device toggle guards
  const pendingToggleIds = useRef(new Set());
  const pollEpoch = useRef(0);

  const pushToast = useCallback((text, type = "info") => {
    const id = Date.now() + Math.random();
    setToasts(prev => [...prev, { id, text, type }]);
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 3500);
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", darkMode);
    localStorage.setItem("ps_v2_theme", darkMode ? "dark" : "light");
  }, [darkMode]);

  useEffect(() => {
    document.body.setAttribute("data-bg", uiPrefs.bgTheme || "indigo");
    localStorage.setItem("ps_v2_ui_prefs", JSON.stringify(uiPrefs));
  }, [uiPrefs]);

  useEffect(() => {
    if (!uiPrefs.touchSound) return;
    const onTap = (e) => {
      if (e.target.closest("button, input[type='checkbox'], a")) {
        playUiTone("tap");
      }
    };
    document.addEventListener("click", onTap);
    return () => document.removeEventListener("click", onTap);
  }, [uiPrefs.touchSound]);

  useEffect(() => {
    if (chatEndRef.current) {
      chatEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [chatMessages, chatOpen]);

  // Restore session on mount
  useEffect(() => {
    apiRequest("/me")
      .then(res => {
        if (res?.user) setUser(res.user);
      })
      .catch(() => {});
  }, []);

  const loadCoreData = useCallback(async () => {
    if (!user) return;
    try {
      const dash = await apiRequest("/dashboard");
      setDashboard(dash);
      setBackendConnected(true);
    } catch {
      setBackendConnected(false);
    }
  }, [user]);

  const loadAppliances = useCallback(async () => {
    if (!user) return;
    const epochAtStart = pollEpoch.current;
    try {
      const res = await apiRequest("/appliances/dashboard");
      if (epochAtStart !== pollEpoch.current) return;
      const incoming = res.appliances || [];
      setAppliances(prev => {
        if (!prev.length) return incoming;
        return incoming.map(item => {
          if (pendingToggleIds.current.has(item.appliance_id)) {
            return prev.find(p => p.appliance_id === item.appliance_id) || item;
          }
          return item;
        });
      });
    } catch {}
  }, [user]);

  const loadUsage = useCallback(async (period = usagePeriod) => {
    if (!user) return;
    try {
      const res = await apiRequest(`/usage?period=${period}`);
      setUsageData(res.data || []);
    } catch {}
  }, [user, usagePeriod]);

  const loadAllSections = useCallback(async () => {
    if (!user) return;
    await Promise.allSettled([
      loadCoreData(),
      loadAppliances(),
      loadUsage(usagePeriod),
      apiRequest("/forecast-history").then(r => setForecastHistory(r.data || [])),
      apiRequest("/anomaly-history").then(r => setAnomalyHistory(r.data || [])),
      apiRequest("/alerts").then(r => setAlerts(r.alerts || [])),
      apiRequest("/history").then(r => setPersonalHistory(r.data || [])),
      apiRequest("/dataset-history").then(r => setDatasetHistory(r.data || [])),
      apiRequest("/profile").then(r => r.profile && setProfile(r.profile)),
      apiRequest("/alert-settings").then(r => r.settings && setAlertSettings(r.settings)),
      apiRequest("/chat/history").then(r => {
        if (Array.isArray(r.messages) && r.messages.length) setChatMessages(r.messages);
      }),
    ]);
  }, [user, loadCoreData, loadAppliances, loadUsage, usagePeriod]);

  useEffect(() => {
    if (!user) return;
    loadAllSections();
    const timer = setInterval(() => {
      if (!document.hidden) {
        loadCoreData();
        loadAppliances();
        loadUsage(usagePeriod);
      }
    }, 15000);
    return () => clearInterval(timer);
  }, [user, loadAllSections, loadCoreData, loadAppliances, loadUsage, usagePeriod]);

  // Anime.js stagger animation when switching tabs
  useEffect(() => {
    if (!user || typeof anime === "undefined") return;
    anime({
      targets: ".stagger-in",
      opacity: [0, 1],
      translateY: [14, 0],
      delay: anime.stagger(55),
      duration: 420,
      easing: "easeOutCubic",
    });
  }, [activeTab, user]);

  /* ==================== AUTH HANDLERS ==================== */

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthMsg({ text: "", ok: false });
    const email = authEmail.trim().toLowerCase();

    if (authMode === "register") {
      if (!authName.trim()) return setAuthMsg({ text: "Enter your full name.", ok: false });
      const emailErr = validateEmailAddress(email);
      if (emailErr) return setAuthMsg({ text: emailErr, ok: false });
      const pwErr = validatePasswordStrength(authPassword);
      if (pwErr) return setAuthMsg({ text: pwErr, ok: false });
      if (authPassword !== authConfirm) return setAuthMsg({ text: "Passwords do not match.", ok: false });
    }

    setAuthBusy(true);
    try {
      if (authMode === "login") {
        if (!otpStep) {
          const res = await apiRequest("/login/send-otp", {
            method: "POST",
            body: JSON.stringify({ email, password: authPassword }),
          });
          if (!res.otp_required) {
            setUser(res.user);
            pushToast("Signed in to Demo account.", "success");
          } else {
            setOtpStep(true);
            setAuthMsg({ text: res.message, ok: true });
          }
        } else {
          if (!/^\d{4}$/.test(otpCode.trim())) throw new Error("Enter the 4-digit OTP.");
          const res = await apiRequest("/login", {
            method: "POST",
            body: JSON.stringify({ email, password: authPassword, otp: otpCode.trim() }),
          });
          setUser(res.user);
          setOtpStep(false);
          setOtpCode("");
          pushToast("Welcome back!", "success");
        }
      } else {
        if (!otpStep) {
          const res = await apiRequest("/register/send-otp", {
            method: "POST",
            body: JSON.stringify({ name: authName.trim(), email, password: authPassword }),
          });
          setOtpStep(true);
          setAuthMsg({ text: res.message, ok: true });
        } else {
          if (!/^\d{4}$/.test(otpCode.trim())) throw new Error("Enter the 4-digit OTP.");
          const res = await apiRequest("/register", {
            method: "POST",
            body: JSON.stringify({ name: authName.trim(), email, password: authPassword, otp: otpCode.trim() }),
          });
          setUser(res.user);
          setOtpStep(false);
          setOtpCode("");
          pushToast("Account created & verified!", "success");
        }
      }
    } catch (err) {
      setAuthMsg({ text: err.message, ok: false });
    } finally {
      setAuthBusy(false);
    }
  };

  const handleDemoLogin = async () => {
    setAuthBusy(true);
    try {
      const res = await apiRequest("/login", {
        method: "POST",
        body: JSON.stringify({ email: DEMO_EMAIL, password: DEMO_PASSWORD }),
      });
      setUser(res.user);
      pushToast("Demo session started.", "success");
    } catch (err) {
      setAuthMsg({ text: err.message, ok: false });
    } finally {
      setAuthBusy(false);
    }
  };

  const handleLogout = async () => {
    try { await apiRequest("/logout", { method: "POST" }); } catch {}
    setUser(null);
    setDashboard(null);
    setAppliances([]);
    setOtpStep(false);
    setOtpCode("");
    setAuthPassword("");
    setChatMessages([{ sender: "bot", text: "Hi! Ask me about your live readings, devices, alerts, forecast, or ways to save energy." }]);
  };

  /* ==================== DEVICE TOGGLE HANDLER ==================== */

  const handleToggleDevice = async (applianceId, nextState) => {
    pendingToggleIds.current.add(applianceId);
    pollEpoch.current += 1;
    setAppliances(prev => prev.map(a => a.appliance_id === applianceId ? { ...a, is_on: nextState } : a));
    try {
      const res = await apiRequest("/appliances/state", {
        method: "POST",
        body: JSON.stringify({ appliance_id: applianceId, is_on: nextState }),
      });
      pushToast(`${applianceId.toUpperCase()} turned ${nextState ? "ON" : "OFF"} (${res.source === "local_fallback" ? "local fallback" : "saved"}).`, "success");
    } catch (err) {
      setAppliances(prev => prev.map(a => a.appliance_id === applianceId ? { ...a, is_on: !nextState } : a));
      pushToast(`Toggle failed: ${err.message}`, "error");
    } finally {
      pendingToggleIds.current.delete(applianceId);
      loadAppliances();
      loadCoreData();
    }
  };

  /* ==================== CHAT HANDLER ==================== */

  const handleSendChat = async (textOverride = null) => {
    const msg = String(textOverride ?? chatInput).trim();
    if (!msg || chatBusy) return;
    if (!textOverride) setChatInput("");
    setChatMessages(prev => [...prev, { sender: "user", text: msg }]);
    setChatBusy(true);
    try {
      const res = await apiRequest("/chat", { method: "POST", body: JSON.stringify({ message: msg }) });
      setChatMessages(prev => [...prev, { sender: "bot", text: res.reply }]);
    } catch (err) {
      setChatMessages(prev => [...prev, { sender: "bot", text: `Error: ${err.message}` }]);
    } finally {
      setChatBusy(false);
    }
  };

  const handleClearChat = async () => {
    try { await apiRequest("/chat/history", { method: "DELETE" }); } catch {}
    setChatMessages([{ sender: "bot", text: "Chat cleared. Ask me about your readings, devices, alerts, or forecast!" }]);
  };

  /* ==================== ECHARTS OPTIONS ==================== */

  const latest = dashboard?.latest_reading || {};
  const powerKw = Number(latest.active_power || 0);
  const textColor = darkMode ? "#cbd5e1" : "#334155";
  const gridLineColor = darkMode ? "rgba(148,163,184,0.12)" : "rgba(15,23,42,0.08)";

  const gaugeOption = {
    series: [{
      type: "gauge",
      min: 0,
      max: 6,
      splitNumber: 6,
      progress: { show: true, width: 14, itemStyle: { color: "#6366f1" } },
      axisLine: { lineStyle: { width: 14, color: [[1, darkMode ? "#1e293b" : "#e2e8f0"]] } },
      axisTick: { show: false },
      splitLine: { length: 10, lineStyle: { width: 2, color: textColor } },
      axisLabel: { distance: 20, color: textColor, fontSize: 11 },
      pointer: { itemStyle: { color: "#a855f7" } },
      detail: {
        valueAnimation: true,
        formatter: "{value} kW",
        color: darkMode ? "#ffffff" : "#0f172a",
        fontSize: 20,
        fontWeight: 700,
        offsetCenter: [0, "65%"],
      },
      data: [{ value: Number(powerKw.toFixed(3)) }],
    }],
  };

  const usageOption = {
    tooltip: { trigger: "axis" },
    grid: { left: 45, right: 16, top: 20, bottom: 28 },
    xAxis: {
      type: "category",
      data: usageData.map(d => d.period),
      axisLabel: { color: textColor },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: textColor },
      splitLine: { lineStyle: { color: gridLineColor } },
    },
    series: [{
      name: "Energy (kWh)",
      type: "bar",
      data: usageData.map(d => d.energy_kwh),
      barMaxWidth: 36,
      itemStyle: {
        borderRadius: [8, 8, 0, 0],
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: "#6366f1" },
          { offset: 1, color: "#a855f7" },
        ]),
      },
    }],
  };

  const forecastOption = {
    tooltip: { trigger: "axis" },
    legend: { data: ["Actual kWh", "Predicted kWh"], textStyle: { color: textColor } },
    grid: { left: 68, right: 20, top: 36, bottom: 55 },
    dataZoom: [{ type: "inside" }, { type: "slider", height: 18, bottom: 8 }],
    xAxis: {
      type: "category",
      data: forecastHistory.map(d => d.timestamp),
      axisLabel: { color: textColor },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: textColor },
      splitLine: { lineStyle: { color: gridLineColor } },
    },
    series: [
      {
        name: "Actual kWh",
        type: "line",
        smooth: true,
        data: forecastHistory.map(d => d.actual_energy_kwh),
        lineStyle: { width: 3, color: "#38bdf8" },
        areaStyle: { color: "rgba(56,189,248,0.14)" },
      },
      {
        name: "Predicted kWh",
        type: "line",
        smooth: true,
        data: forecastHistory.map(d => d.predicted_energy_kwh),
        lineStyle: { width: 3, type: "dashed", color: "#22c55e" },
      },
    ],
  };

  const anomalyOption = {
    tooltip: { trigger: "axis" },
    grid: { left: 45, right: 20, top: 24, bottom: 28 },
    xAxis: {
      type: "category",
      data: anomalyHistory.map(d => d.date),
      axisLabel: { color: textColor },
    },
    yAxis: {
      type: "value",
      axisLabel: { color: textColor, formatter: "{value}%" },
      splitLine: { lineStyle: { color: gridLineColor } },
    },
    series: [{
      name: "Anomaly Rate (%)",
      type: "bar",
      data: anomalyHistory.map(d => Number(d.anomaly_rate || 0)),
      itemStyle: { color: "#f43f5e", borderRadius: [6, 6, 0, 0] },
      markLine: {
        silent: true,
        data: [
          { yAxis: 1, lineStyle: { color: "#f59e0b", type: "dashed" }, label: { formatter: "1% Attention" } },
          { yAxis: 2, lineStyle: { color: "#ef4444", type: "dashed" }, label: { formatter: "2% Alert" } },
        ],
      },
    }],
  };

  /* ==================== LANDING + AUTH SCREEN (WATERMELON STYLE) ==================== */

  if (!user) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 sm:p-8">
        <div className="w-full max-w-5xl grid lg:grid-cols-2 gap-8 items-center">
          {/* Left Hero */}
          <div className="space-y-6 text-center lg:text-left">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-indigo-500/15 border border-indigo-400/30 text-indigo-300 text-xs font-semibold">
              ⚡ PowerSense AI • v2.0 Next-Gen Edition
            </div>
            <h1 className="font-display text-4xl sm:text-5xl font-bold tracking-tight text-white leading-tight">
              Intelligent Energy <span className="bg-gradient-to-r from-indigo-400 via-purple-400 to-cyan-400 bg-clip-text text-transparent">Forecasting &amp; Control</span>
            </h1>
            <p className="text-slate-400 text-base max-w-lg mx-auto lg:mx-0">
              Monitor live household voltage, current, and kWh consumption with Random Forest forecasting, Isolation Forest anomaly detection, 4-digit Email OTP security, and an AI assistant.
            </p>
            <div className="grid grid-cols-3 gap-3 max-w-md mx-auto lg:mx-0 pt-2">
              <div className="rounded-xl border border-white/10 bg-white/5 p-3">
                <div className="text-lg font-bold text-white">2.04M+</div>
                <div className="text-xs text-slate-400">UCI Records</div>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/5 p-3">
                <div className="text-lg font-bold text-indigo-400">ECharts</div>
                <div className="text-xs text-slate-400">Live Gauges</div>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/5 p-3">
                <div className="text-lg font-bold text-emerald-400">4-Digit</div>
                <div className="text-xs text-slate-400">Email OTP</div>
              </div>
            </div>
          </div>

          {/* Right Auth Card */}
          <div className="glass-panel rounded-3xl border border-white/15 bg-slate-900/80 p-7 sm:p-8 shadow-2xl">
            <div className="flex gap-2 p-1 rounded-xl bg-slate-800/80 mb-6">
              <button
                type="button"
                onClick={() => { setAuthMode("login"); setOtpStep(false); setAuthMsg({ text: "", ok: false }); }}
                className={`flex-1 py-2 rounded-lg text-sm font-semibold transition ${authMode === "login" ? "bg-indigo-600 text-white shadow" : "text-slate-400 hover:text-white"}`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => { setAuthMode("register"); setOtpStep(false); setAuthMsg({ text: "", ok: false }); }}
                className={`flex-1 py-2 rounded-lg text-sm font-semibold transition ${authMode === "register" ? "bg-indigo-600 text-white shadow" : "text-slate-400 hover:text-white"}`}
              >
                Create Account
              </button>
            </div>

            <form onSubmit={handleAuthSubmit} className="space-y-4">
              {authMode === "register" && (
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Full Name</label>
                  <input
                    type="text"
                    required
                    disabled={otpStep}
                    value={authName}
                    onChange={e => setAuthName(e.target.value)}
                    placeholder="Enter your full name"
                    className="w-full rounded-xl border border-white/10 bg-slate-800/70 px-4 py-3 text-sm text-white focus:border-indigo-500 focus:outline-none"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Email Address</label>
                <input
                  type="email"
                  required
                  disabled={otpStep}
                  value={authEmail}
                  onChange={e => setAuthEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl border border-white/10 bg-slate-800/70 px-4 py-3 text-sm text-white focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1.5">Password</label>
                <input
                  type="password"
                  required
                  disabled={otpStep}
                  value={authPassword}
                  onChange={e => setAuthPassword(e.target.value)}
                  placeholder={authMode === "register" ? "Min 4 chars (letter, number & symbol)" : "Enter password"}
                  className="w-full rounded-xl border border-white/10 bg-slate-800/70 px-4 py-3 text-sm text-white focus:border-indigo-500 focus:outline-none"
                />
              </div>

              {authMode === "register" && (
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1.5">Confirm Password</label>
                  <input
                    type="password"
                    required
                    disabled={otpStep}
                    value={authConfirm}
                    onChange={e => setAuthConfirm(e.target.value)}
                    placeholder="Re-enter password"
                    className="w-full rounded-xl border border-white/10 bg-slate-800/70 px-4 py-3 text-sm text-white focus:border-indigo-500 focus:outline-none"
                  />
                </div>
              )}

              {otpStep && (
                <div className="rounded-xl border border-indigo-500/40 bg-indigo-500/10 p-3.5 space-y-2">
                  <label className="block text-xs font-semibold text-indigo-300">Enter 4-Digit Email OTP</label>
                  <input
                    type="text"
                    inputMode="numeric"
                    maxLength={4}
                    required
                    value={otpCode}
                    onChange={e => setOtpCode(e.target.value)}
                    placeholder="4-digit code"
                    className="w-full rounded-lg border border-indigo-400/30 bg-slate-900 px-3 py-2.5 text-center text-lg tracking-widest font-bold text-white focus:outline-none"
                  />
                  <button type="button" onClick={() => setOtpStep(false)} className="text-xs text-indigo-300 underline">
                    Change email / re-enter details
                  </button>
                </div>
              )}

              {authMsg.text && (
                <p className={`text-xs font-medium px-3 py-2 rounded-lg ${authMsg.ok ? "bg-emerald-500/15 text-emerald-300" : "bg-rose-500/15 text-rose-300"}`}>
                  {authMsg.text}
                </p>
              )}

              <button
                type="submit"
                disabled={authBusy}
                className="w-full py-3 rounded-xl bg-gradient-to-r from-indigo-600 to-purple-600 hover:from-indigo-500 hover:to-purple-500 text-white font-semibold text-sm shadow-lg shadow-indigo-500/25 transition disabled:opacity-60"
              >
                {authBusy ? "Please wait..." : otpStep ? "Verify OTP & Continue →" : authMode === "login" ? "Continue →" : "Send 4-Digit OTP →"}
              </button>
            </form>

            <div className="mt-5 pt-5 border-t border-white/10 flex items-center justify-between gap-3">
              <span className="text-xs text-slate-400">Want to preview quickly?</span>
              <button
                type="button"
                onClick={handleDemoLogin}
                disabled={authBusy}
                className="px-3.5 py-2 rounded-lg border border-indigo-400/30 bg-indigo-500/10 hover:bg-indigo-500/20 text-indigo-300 text-xs font-semibold transition"
              >
                ⚡ Instant Demo Login
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  /* ==================== AUTHENTICATED DASHBOARD SHELL ==================== */

  const t = TRANSLATIONS[uiPrefs.language] || TRANSLATIONS["English"];
  const currencySym = (uiPrefs.currency || "₹ INR").split(" ")[0];

  const navItems = [
    { id: "overview", label: t.home, icon: "⌂" },
    { id: "appliances", label: t.devices, icon: "⚡" },
    { id: "analytics", label: t.analytics, icon: "▥" },
    { id: "alerts", label: t.alerts, icon: "🔔" },
    { id: "history", label: t.history, icon: "◷" },
    { id: "profile", label: t.profile, icon: "👤" },
    { id: "settings", label: t.settings, icon: "⚙" },
  ];

  const filteredAlerts = alerts.filter(a => {
    const sev = a.severity === "high" ? "critical" : "warning";
    return alertFilter === "all" || sev === alertFilter;
  });

  const activeAppliancesCount = appliances.filter(a => a.is_on).length;
  const totalSimWatts = appliances.reduce((s, a) => s + Number(a.power_watts || 0), 0);
  const initials = (user.name || user.email || "P").split(/\s+/).slice(0, 2).map(p => p[0]?.toUpperCase()).join("");

  return (
    <div className="min-h-screen flex bg-transparent text-slate-900 dark:text-slate-100">
      {/* Sidebar */}
      <aside className="hidden md:flex md:flex-col w-64 shrink-0 border-r border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 glass-panel p-5">
        <div className="flex items-center gap-3 mb-8">
          <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 grid place-items-center text-white text-xl shadow-lg">⚡</div>
          <div>
            <div className="font-display font-bold text-lg leading-none">PowerSense <span className="text-indigo-500">v2</span></div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">ECharts + React UI</div>
          </div>
        </div>

        <nav className="space-y-1.5 flex-1">
          {navItems.map(item => (
            <button
              key={item.id}
              type="button"
              onClick={() => setActiveTab(item.id)}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-semibold transition ${
                activeTab === item.id
                  ? "bg-indigo-600 text-white shadow-md shadow-indigo-500/25"
                  : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-white/5"
              }`}
            >
              <span className="w-5 text-center">{item.icon}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>

        <div className="mt-6 rounded-2xl border border-indigo-500/20 bg-indigo-500/10 p-4">
          <div className="text-xs font-bold text-indigo-400">✦ Smart Tip</div>
          <p className="text-xs text-slate-500 dark:text-slate-300 mt-1">
            Switch off idle high-wattage devices like AC to cut monthly bills.
          </p>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="sticky top-0 z-30 glass-panel border-b border-slate-200 dark:border-white/10 bg-white/95 dark:bg-slate-950/95 px-4 sm:px-8 py-4 flex items-center justify-between gap-4">
          <div>
            <div className="text-xs text-slate-500 dark:text-slate-400">PowerSense AI / <span className="text-indigo-500 font-semibold capitalize">{activeTab}</span></div>
            <h1 className="font-display text-xl sm:text-2xl font-bold capitalize">{activeTab === "overview" ? t.overviewTitle : (navItems.find(n => n.id === activeTab)?.label || activeTab)}</h1>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={loadAllSections}
              className={`px-3 py-1.5 rounded-full text-xs font-semibold border flex items-center gap-1.5 ${
                backendConnected
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-500"
                  : "border-rose-500/30 bg-rose-500/10 text-rose-500"
              }`}
              title="Click to refresh & verify connection"
            >
              <span className={`h-2 w-2 rounded-full ${backendConnected ? "bg-emerald-500" : "bg-rose-500"}`} />
              {backendConnected ? t.connected : t.offline}
            </button>

            <button
              type="button"
              onClick={() => setDarkMode(d => !d)}
              className="h-9 w-9 rounded-xl border border-slate-200 dark:border-white/10 grid place-items-center hover:bg-slate-100 dark:hover:bg-white/10"
              title="Toggle Light/Dark theme"
            >
              {darkMode ? "☀" : "☾"}
            </button>

            <button
              type="button"
              onClick={loadAllSections}
              className="h-9 w-9 rounded-xl border border-slate-200 dark:border-white/10 grid place-items-center hover:bg-slate-100 dark:hover:bg-white/10"
              title="Refresh all data"
            >
              ↻
            </button>

            <button
              type="button"
              onClick={handleLogout}
              className="px-3 py-1.5 rounded-xl border border-rose-500/30 text-rose-500 hover:bg-rose-500/10 text-xs font-semibold"
            >
              {t.logout}
            </button>

            <button
              type="button"
              onClick={() => setActiveTab("profile")}
              title="Open User Profile"
              className="h-9 w-9 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 text-white font-bold text-xs grid place-items-center shadow hover:scale-105 transition"
            >
              {initials}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-8 pb-24 md:pb-10 space-y-6 max-w-7xl w-full mx-auto">
          {/* OVERVIEW */}
          {activeTab === "overview" && (
            <>
              <div className="stagger-in grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <TiltKpiCard title={t.voltage} value={latest.voltage} unit="V" decimals={1} subtitle="Electrical supply" accentClass="bg-indigo-500" />
                <TiltKpiCard title={t.current} value={latest.current} unit="A" decimals={2} subtitle="Current draw" accentClass="bg-cyan-500" />
                <TiltKpiCard title={t.activePower} value={latest.active_power} unit="kW" decimals={3} subtitle="Instantaneous load" accentClass="bg-amber-500" />
                <TiltKpiCard title={t.energyToday} value={latest.energy_kwh} unit="kWh" decimals={4} subtitle="Accumulated use" accentClass="bg-emerald-500" />
              </div>

              <div className="stagger-in grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-2 rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 glass-panel p-5 shadow-lg">
                  <div className="flex items-center justify-between mb-4">
                    <div>
                      <h3 className="font-display font-bold text-base">Energy Consumption</h3>
                      <p className="text-xs text-slate-500 dark:text-slate-400">Interactive Apache ECharts breakdown</p>
                    </div>
                    <div className="flex gap-1 p-1 rounded-xl bg-slate-100 dark:bg-slate-800">
                      {["week", "month", "year"].map(p => (
                        <button
                          key={p}
                          type="button"
                          onClick={() => { setUsagePeriod(p); loadUsage(p); }}
                          className={`px-3 py-1 rounded-lg text-xs font-semibold capitalize transition ${
                            usagePeriod === p ? "bg-indigo-600 text-white" : "text-slate-500 dark:text-slate-400"
                          }`}
                        >
                          {p}
                        </button>
                      ))}
                    </div>
                  </div>
                  <EChartBox option={usageOption} height={260} deps={[usageData, darkMode]} />
                </div>

                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 glass-panel p-5 shadow-lg flex flex-col justify-between">
                  <div>
                    <h3 className="font-display font-bold text-base">Live Power Gauge</h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">Real-time load meter</p>
                  </div>
                  <EChartBox option={gaugeOption} height={220} deps={[powerKw, darkMode]} />
                  <div className="grid grid-cols-2 gap-2 pt-2 border-t border-slate-200 dark:border-white/10 text-xs">
                    <div><span className="text-slate-400">Active Devices:</span> <strong>{activeAppliancesCount} / 5</strong></div>
                    <div><span className="text-slate-400">Forecast:</span> <strong>{dashboard?.forecast?.predicted_energy_kwh ?? "--"} kWh</strong></div>
                  </div>
                </div>
              </div>
            </>
          )}

          {/* DEVICES */}
          {activeTab === "appliances" && (
            <>
              <div className="stagger-in grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 p-4">
                  <div className="text-xs text-slate-400">Active Devices</div>
                  <div className="text-2xl font-bold mt-1">{activeAppliancesCount} / 5</div>
                </div>
                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 p-4">
                  <div className="text-xs text-slate-400">Simulated Load</div>
                  <div className="text-2xl font-bold mt-1 text-indigo-400">{totalSimWatts.toFixed(1)} W</div>
                </div>
                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 p-4">
                  <div className="text-xs text-slate-400">Hourly Energy</div>
                  <div className="text-2xl font-bold mt-1 text-emerald-400">{(totalSimWatts / 1000).toFixed(3)} kWh</div>
                </div>
              </div>

              <div className="stagger-in grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {APPLIANCES_META.map(meta => {
                  const item = appliances.find(a => a.appliance_id === meta.id);
                  const isOn = item ? Boolean(item.is_on) : meta.defaultOn;
                  const watts = item ? Number(item.power_watts || 0) : (isOn ? meta.watts : 0);
                  return (
                    <div key={meta.id} className={`rounded-2xl border p-5 transition shadow-md ${isOn ? "border-indigo-500/50 bg-indigo-500/10" : "border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70"}`}>
                      <div className="flex items-center justify-between mb-4">
                        <span className="text-2xl">{meta.icon}</span>
                        <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold ${isOn ? "bg-emerald-500/20 text-emerald-400" : "bg-slate-500/20 text-slate-400"}`}>
                          {isOn ? "ON" : "OFF"}
                        </span>
                      </div>
                      <h3 className="font-display font-bold text-base">{meta.name}</h3>
                      <p className="text-xs text-slate-400 mt-0.5">Live draw: <strong className="text-slate-900 dark:text-slate-100">{watts.toFixed(1)} W</strong> (rated {meta.watts} W)</p>
                      <div className="mt-4 flex items-center justify-between pt-3 border-t border-white/10">
                        <span className="text-xs font-semibold text-slate-400">Power Switch</span>
                        <label className="ps-switch">
                          <input type="checkbox" checked={isOn} onChange={e => handleToggleDevice(meta.id, e.target.checked)} />
                          <span className="ps-switch-track" />
                        </label>
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Appliance Energy Calculator */}
              <div className="stagger-in rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <h3 className="font-display font-bold text-lg">Monthly Bill Estimator</h3>
                    <p className="text-xs text-slate-400">Adjust daily usage hours and electricity tariff (₹/kWh)</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold">Tariff ₹/kWh:</span>
                    <input
                      type="number" min="0" step="0.5" value={calcRate}
                      onChange={e => setCalcRate(Math.max(0, Number(e.target.value) || 0))}
                      className="w-20 rounded-lg border border-slate-300 dark:border-white/10 bg-white dark:bg-slate-800 px-2.5 py-1.5 text-sm font-bold text-slate-900 dark:text-white"
                    />
                  </div>
                </div>
                <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
                  {APPLIANCES_META.map(m => {
                    const hrs = calcHours[m.id] ?? 0;
                    const daily = (m.watts * hrs) / 1000;
                    return (
                      <div key={m.id} className="rounded-xl border border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-slate-800/40 p-3 space-y-1.5">
                        <div className="text-xs font-bold">{m.name}</div>
                        <input
                          type="number" min="0" max="24" step="0.5" value={hrs}
                          onChange={e => setCalcHours(prev => ({ ...prev, [m.id]: Math.min(24, Math.max(0, Number(e.target.value) || 0)) }))}
                          className="w-full rounded-lg border border-slate-300 dark:border-white/10 bg-white dark:bg-slate-900 px-2.5 py-1 text-xs text-slate-900 dark:text-white"
                        />
                        <div className="text-[11px] text-slate-400">{daily.toFixed(2)} kWh/day</div>
                      </div>
                    );
                  })}
                </div>
                {(() => {
                  const dailyTotal = APPLIANCES_META.reduce((s, m) => s + (m.watts * (calcHours[m.id] || 0)) / 1000, 0);
                  const monthlyTotal = dailyTotal * 30;
                  return (
                    <div className="grid sm:grid-cols-3 gap-3 pt-2">
                      <div className="rounded-xl bg-indigo-500/15 p-3"><div className="text-xs text-indigo-700 dark:text-indigo-300 font-semibold">Daily Total</div><div className="text-xl font-bold">{dailyTotal.toFixed(2)} kWh</div></div>
                      <div className="rounded-xl bg-emerald-500/15 p-3"><div className="text-xs text-emerald-700 dark:text-emerald-300 font-semibold">Monthly Total</div><div className="text-xl font-bold">{monthlyTotal.toFixed(2)} kWh</div></div>
                      <div className="rounded-xl bg-amber-500/15 p-3"><div className="text-xs text-amber-700 dark:text-amber-300 font-semibold">Estimated Bill</div><div className="text-xl font-bold">{currencySym}{(monthlyTotal * calcRate).toFixed(2)}</div></div>
                    </div>
                  );
                })()}
              </div>
            </>
          )}

          {/* ANALYTICS */}
          {activeTab === "analytics" && (
            <div className="space-y-6">
              <div className="stagger-in rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 p-6 shadow-lg">
                <h3 className="font-display font-bold text-lg mb-1">Forecast Analysis (Zoomable)</h3>
                <p className="text-xs text-slate-400 mb-4">Drag the slider below the chart to zoom into specific intervals</p>
                <EChartBox option={forecastOption} height={340} deps={[forecastHistory, darkMode]} />
              </div>
              <div className="stagger-in rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 p-6 shadow-lg">
                <h3 className="font-display font-bold text-lg mb-4">Consumption Trends ({usagePeriod})</h3>
                <EChartBox option={usageOption} height={300} deps={[usageData, darkMode]} />
              </div>
            </div>
          )}

          {/* ALERTS */}
          {activeTab === "alerts" && (
            <div className="space-y-6">
              <div className="stagger-in flex flex-wrap items-center justify-between gap-4">
                <div className="flex gap-2">
                  {["all", "warning", "critical"].map(f => (
                    <button
                      key={f}
                      type="button"
                      onClick={() => setAlertFilter(f)}
                      className={`px-4 py-2 rounded-full text-xs font-bold capitalize transition ${
                        alertFilter === f ? "bg-indigo-600 text-white" : "border border-slate-200 dark:border-white/10 text-slate-400"
                      }`}
                    >
                      {f === "all" ? "All Alerts" : f === "warning" ? "Warnings" : "Critical"}
                    </button>
                  ))}
                </div>
                <div className="text-xs text-slate-400">
                  ML Status: <strong className="text-indigo-400">{dashboard?.anomaly?.message || "Checking..."}</strong>
                </div>
              </div>

              <div className="stagger-in grid sm:grid-cols-2 gap-4">
                {filteredAlerts.length ? filteredAlerts.map((a, idx) => (
                  <div key={idx} className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-rose-400">{a.type} • {a.severity}</span>
                    <p className="text-sm font-medium mt-1">{a.message}</p>
                  </div>
                )) : (
                  <div className="sm:col-span-2 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-5 text-sm font-medium text-emerald-700 dark:text-emerald-300">
                    No active alerts in this category.
                  </div>
                )}
              </div>

              <div className="stagger-in rounded-2xl border border-slate-200 dark:border-white/10 bg-white/80 dark:bg-slate-900/70 p-6">
                <h3 className="font-display font-bold text-lg mb-4">Daily Anomaly Rate History (%)</h3>
                <EChartBox option={anomalyOption} height={300} deps={[anomalyHistory, darkMode]} />
              </div>
            </div>
          )}

          {/* HISTORY */}
          {activeTab === "history" && (() => {
            const activeRows = historyView === "personal" ? personalHistory : datasetHistory;
            const filteredRows = activeRows.filter(r => {
              if (!historySearch.trim()) return true;
              const q = historySearch.toLowerCase();
              return JSON.stringify(r).toLowerCase().includes(q);
            });
            const peakKw = activeRows.reduce((m, r) => Math.max(m, Number(r.Global_active_power ?? r.active_power ?? 0)), 0);
            const avgVolt = activeRows.length
              ? activeRows.reduce((s, r) => s + Number(r.Voltage ?? r.voltage ?? 0), 0) / activeRows.length
              : 0;
            const sumKwh = activeRows.reduce((s, r) => s + Number(r.energy_kwh ?? 0), 0);

            const historyChartOpt = {
              tooltip: { trigger: "axis" },
              grid: { left: 55, right: 16, top: 20, bottom: 28 },
              xAxis: {
                type: "category",
                data: filteredRows.slice().reverse().map(r => r.timestamp ? new Date(r.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : "--"),
                axisLabel: { color: textColor },
              },
              yAxis: { type: "value", axisLabel: { color: textColor }, splitLine: { lineStyle: { color: gridLineColor } } },
              series: [{
                name: "Active Power (kW)",
                type: "line",
                smooth: true,
                data: filteredRows.slice().reverse().map(r => Number(r.Global_active_power ?? r.active_power ?? 0)),
                lineStyle: { width: 3, color: "#6366f1" },
                areaStyle: { color: "rgba(99, 102, 241, 0.16)" },
              }],
            };

            const exportCsv = () => {
              const header = "Timestamp,Voltage_V,Current_A,ActivePower_kW,Energy_kWh\n";
              const body = filteredRows.map(r => [
                r.timestamp || "",
                Number(r.Voltage ?? r.voltage ?? 0).toFixed(2),
                Number(r.Global_intensity ?? r.current ?? 0).toFixed(2),
                Number(r.Global_active_power ?? r.active_power ?? 0).toFixed(4),
                Number(r.energy_kwh ?? 0).toFixed(5),
              ].join(",")).join("\n");
              const blob = new Blob([header + body], { type: "text/csv" });
              const a = document.createElement("a");
              a.href = URL.createObjectURL(blob);
              a.download = `powersense_${historyView}_history.csv`;
              a.click();
              pushToast("History exported as CSV!", "success");
            };

            return (
              <div className="space-y-6">
                <div className="stagger-in grid grid-cols-2 lg:grid-cols-4 gap-4">
                  <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-4 shadow">
                    <div className="text-xs text-slate-500 dark:text-slate-400">Records Shown</div>
                    <div className="text-2xl font-bold mt-1">{filteredRows.length}</div>
                  </div>
                  <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-4 shadow">
                    <div className="text-xs text-slate-500 dark:text-slate-400">Peak Power</div>
                    <div className="text-2xl font-bold mt-1 text-indigo-500">{peakKw.toFixed(3)} kW</div>
                  </div>
                  <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-4 shadow">
                    <div className="text-xs text-slate-500 dark:text-slate-400">Avg Voltage</div>
                    <div className="text-2xl font-bold mt-1 text-cyan-500">{avgVolt.toFixed(1)} V</div>
                  </div>
                  <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-4 shadow">
                    <div className="text-xs text-slate-500 dark:text-slate-400">Total Energy</div>
                    <div className="text-2xl font-bold mt-1 text-emerald-500">{sumKwh.toFixed(4)} kWh</div>
                  </div>
                </div>

                <div className="stagger-in rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-5 shadow">
                  <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
                    <div>
                      <h3 className="font-display font-bold text-base">Power Load Trend</h3>
                      <p className="text-xs text-slate-500 dark:text-slate-400">Visual timeline of recent readings</p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <button type="button" onClick={() => setHistoryView("personal")} className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${historyView === "personal" ? "bg-indigo-600 text-white" : "border border-slate-300 dark:border-white/10 text-slate-600 dark:text-slate-300"}`}>Personal</button>
                      <button type="button" onClick={() => setHistoryView("dataset")} className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${historyView === "dataset" ? "bg-indigo-600 text-white" : "border border-slate-300 dark:border-white/10 text-slate-600 dark:text-slate-300"}`}>UCI Dataset</button>
                      <button type="button" onClick={exportCsv} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold">⬇ Export CSV</button>
                    </div>
                  </div>
                  <EChartBox option={historyChartOpt} height={220} deps={[filteredRows, darkMode]} />
                </div>

                <div className="stagger-in rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-5 shadow overflow-x-auto">
                  <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                    <h3 className="font-display font-bold text-base">{historyView === "personal" ? "Personal Energy Log" : "UCI Training Dataset Log"}</h3>
                    <input
                      type="search"
                      value={historySearch}
                      onChange={e => setHistorySearch(e.target.value)}
                      placeholder="Filter by timestamp, voltage, power..."
                      className="w-64 rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800 px-3 py-1.5 text-xs text-slate-900 dark:text-white"
                    />
                  </div>
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 dark:border-white/10 text-slate-500 dark:text-slate-400 uppercase">
                      <tr><th className="py-2.5 pr-4">Time</th><th className="py-2.5 pr-4">Voltage</th><th className="py-2.5 pr-4">Current</th><th className="py-2.5 pr-4">Power</th><th className="py-2.5 pr-4">Energy</th><th className="py-2.5">Status</th></tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200/70 dark:divide-white/5">
                      {filteredRows.length ? filteredRows.map((r, i) => {
                        const kw = Number(r.Global_active_power ?? r.active_power ?? 0);
                        const high = kw > 1.0;
                        return (
                          <tr key={i} className="hover:bg-indigo-500/5 transition">
                            <td className="py-2.5 pr-4 font-medium">{r.timestamp ? new Date(r.timestamp).toLocaleString() : "--"}</td>
                            <td className="py-2.5 pr-4">{Number(r.Voltage ?? r.voltage ?? 0).toFixed(1)} V</td>
                            <td className="py-2.5 pr-4">{Number(r.Global_intensity ?? r.current ?? 0).toFixed(2)} A</td>
                            <td className="py-2.5 pr-4 font-semibold">{kw.toFixed(3)} kW</td>
                            <td className="py-2.5 pr-4">{Number(r.energy_kwh ?? 0).toFixed(4)} kWh</td>
                            <td className="py-2.5">
                              <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${high ? "bg-amber-500/20 text-amber-600 dark:text-amber-300" : "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300"}`}>
                                {high ? "High Load" : "Normal"}
                              </span>
                            </td>
                          </tr>
                        );
                      }) : <tr><td colSpan={6} className="py-6 text-center text-slate-400">No matching records found.</td></tr>}
                    </tbody>
                  </table>
                </div>
              </div>
            );
          })()}

          {/* PROFILE */}
          {activeTab === "profile" && (
            <div className="space-y-6">
              {/* Hero Card with Photo Upload & Bio */}
              <div className="stagger-in rounded-3xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-6 shadow-lg flex flex-wrap items-center justify-between gap-6">
                <div className="flex items-center gap-5">
                  <div className="relative">
                    {profileExtras.photo ? (
                      <img src={profileExtras.photo} alt="Profile" className="h-20 w-20 rounded-2xl object-cover border-2 border-indigo-500 shadow" />
                    ) : (
                      <div className="h-20 w-20 rounded-2xl bg-gradient-to-br from-indigo-500 to-purple-600 text-white font-bold text-2xl grid place-items-center shadow-lg">{initials}</div>
                    )}
                    <label className="absolute -bottom-2 -right-2 px-2 py-0.5 rounded-full bg-indigo-600 text-white text-[10px] font-bold cursor-pointer shadow">
                      📷 Edit
                      <input
                        type="file"
                        accept="image/*"
                        className="hidden"
                        onChange={e => {
                          const file = e.target.files?.[0];
                          if (!file) return;
                          const reader = new FileReader();
                          reader.onload = () => {
                            const updated = { ...profileExtras, photo: reader.result };
                            setProfileExtras(updated);
                            localStorage.setItem("ps_v2_profile_extras", JSON.stringify(updated));
                            pushToast("Profile photo updated!", "success");
                          };
                          reader.readAsDataURL(file);
                        }}
                      />
                    </label>
                  </div>
                  <div>
                    <h2 className="font-display text-xl font-bold">{profile.name || user.name || "PowerSense User"}</h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">{profile.email || user.email}</p>
                    <p className="text-xs text-slate-600 dark:text-slate-300 mt-1 max-w-md">{profileExtras.bio || "Smart energy enthusiast monitoring home consumption with PowerSense AI."}</p>
                    <div className="flex flex-wrap gap-2 mt-2">
                      <span className="px-2.5 py-0.5 rounded-full bg-indigo-500/15 text-indigo-600 dark:text-indigo-300 text-[11px] font-bold">⚡ {profile.role === "demo" ? "Demo Account" : "Verified User"}</span>
                      <span className="px-2.5 py-0.5 rounded-full bg-emerald-500/15 text-emerald-600 dark:text-emerald-300 text-[11px] font-bold">🛡 Email OTP Active</span>
                    </div>
                  </div>
                </div>
                <div className="flex gap-3 text-center">
                  <div className="rounded-xl bg-slate-100 dark:bg-slate-800 px-4 py-2.5">
                    <div className="text-lg font-bold">{activeAppliancesCount}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">Devices ON</div>
                  </div>
                  <div className="rounded-xl bg-slate-100 dark:bg-slate-800 px-4 py-2.5">
                    <div className="text-lg font-bold">{personalHistory.length}</div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">Readings</div>
                  </div>
                </div>
              </div>

              {/* Profile Sub-Navigation */}
              <div className="flex flex-wrap gap-2">
                {[
                  { id: "account", label: "👤 Account & Bio" },
                  { id: "devices", label: "🔌 Linked Devices" },
                  { id: "payments", label: "💳 Billing & Payments" },
                  { id: "privacy", label: "🔒 Privacy & Storage" },
                ].map(t => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setProfileSubTab(t.id)}
                    className={`px-4 py-2 rounded-xl text-xs font-bold transition ${
                      profileSubTab === t.id ? "bg-indigo-600 text-white shadow" : "border border-slate-200 dark:border-white/10 bg-white/70 dark:bg-slate-900/60 text-slate-600 dark:text-slate-300"
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              {profileSubTab === "account" && (
                <div className="grid lg:grid-cols-2 gap-6">
                  <form
                    onSubmit={async e => {
                      e.preventDefault();
                      localStorage.setItem("ps_v2_profile_extras", JSON.stringify(profileExtras));
                      try {
                        const res = await apiRequest("/profile", {
                          method: "PUT",
                          body: JSON.stringify({ name: profile.name, phone: profile.phone, location: profile.location, meter_id: profile.meter_id }),
                        });
                        if (res.profile) setProfile(res.profile);
                        pushToast("Profile & bio saved!", "success");
                      } catch (err) { pushToast(err.message, "error"); }
                    }}
                    className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-6 space-y-3.5 shadow"
                  >
                    <h3 className="font-display font-bold text-base">Personal Details &amp; Bio</h3>
                    <input type="text" value={profile.name} onChange={e => setProfile(p => ({ ...p, name: e.target.value }))} placeholder="Full Name" className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white" />
                    <input type="email" readOnly value={profile.email} className="w-full rounded-xl border border-slate-200 dark:border-white/10 bg-slate-100 dark:bg-slate-800/30 px-4 py-2.5 text-sm text-slate-500 dark:text-slate-400" />
                    <textarea rows={2} value={profileExtras.bio || ""} onChange={e => setProfileExtras(x => ({ ...x, bio: e.target.value }))} placeholder="Short bio (e.g. Home energy setup, solar user...)" className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white" />
                    <div className="grid sm:grid-cols-2 gap-3">
                      <input type="text" value={profile.phone} onChange={e => setProfile(p => ({ ...p, phone: e.target.value }))} placeholder="Phone Number" className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white" />
                      <input type="text" value={profile.location} onChange={e => setProfile(p => ({ ...p, location: e.target.value }))} placeholder="City / Location" className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white" />
                    </div>
                    <input type="text" value={profile.meter_id} onChange={e => setProfile(p => ({ ...p, meter_id: e.target.value }))} placeholder="Smart Meter ID" className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white" />
                    <button type="submit" className="px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold">Save Profile</button>
                  </form>

                  <form
                    onSubmit={async e => {
                      e.preventDefault();
                      const pwErr = validatePasswordStrength(pwForm.new_password);
                      if (pwErr) return pushToast(pwErr, "error");
                      if (pwForm.new_password !== pwForm.confirm) return pushToast("Passwords do not match.", "error");
                      try {
                        await apiRequest("/profile/password", {
                          method: "PUT",
                          body: JSON.stringify({ current_password: pwForm.current_password, new_password: pwForm.new_password }),
                        });
                        setPwForm({ current_password: "", new_password: "", confirm: "" });
                        pushToast("Password updated!", "success");
                      } catch (err) { pushToast(err.message, "error"); }
                    }}
                    className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-6 space-y-3.5 shadow"
                  >
                    <h3 className="font-display font-bold text-base">Security &amp; Password</h3>
                    <input type="password" required value={pwForm.current_password} onChange={e => setPwForm(p => ({ ...p, current_password: e.target.value }))} placeholder="Current Password" className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white" />
                    <input type="password" required value={pwForm.new_password} onChange={e => setPwForm(p => ({ ...p, new_password: e.target.value }))} placeholder="New Password (min 4 chars, letter+digit+symbol)" className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white" />
                    <input type="password" required value={pwForm.confirm} onChange={e => setPwForm(p => ({ ...p, confirm: e.target.value }))} placeholder="Confirm New Password" className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white" />
                    <button type="submit" className="px-5 py-2.5 rounded-xl border border-indigo-500/40 text-indigo-600 dark:text-indigo-300 text-sm font-semibold">Update Password</button>
                  </form>
                </div>
              )}

              {profileSubTab === "devices" && (
                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-6 space-y-4 shadow">
                  <h3 className="font-display font-bold text-base">Linked Smart Meter &amp; Appliances</h3>
                  <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
                    <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/10 p-4">
                      <div className="text-xs font-bold text-indigo-500">PRIMARY METER</div>
                      <div className="font-bold mt-1">{profile.meter_id || "SIM-METER-01"}</div>
                      <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">Status: Connected ({dashboard?.reading_source || "simulated"})</div>
                    </div>
                    {APPLIANCES_META.map(m => {
                      const st = appliances.find(a => a.appliance_id === m.id);
                      return (
                        <div key={m.id} className="rounded-xl border border-slate-200 dark:border-white/10 p-4 flex items-center justify-between">
                          <div>
                            <div className="font-semibold text-sm">{m.icon} {m.name}</div>
                            <div className="text-xs text-slate-500 dark:text-slate-400">{m.watts} W rated</div>
                          </div>
                          <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${st?.is_on ? "bg-emerald-500/15 text-emerald-600 dark:text-emerald-300" : "bg-slate-200 dark:bg-slate-800 text-slate-500"}`}>
                            {st?.is_on ? "Active" : "Standby"}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}

              {profileSubTab === "payments" && (
                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-6 space-y-4 shadow max-w-2xl">
                  <h3 className="font-display font-bold text-base">Utility Billing &amp; Payment Preferences</h3>
                  <div className="grid sm:grid-cols-2 gap-3">
                    <input
                      type="text"
                      value={profileExtras.provider || "BESCOM / CESCOM"}
                      onChange={e => setProfileExtras(x => ({ ...x, provider: e.target.value }))}
                      placeholder="Electricity Board / Provider"
                      className="rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white"
                    />
                    <input
                      type="text"
                      value={profileExtras.upi || ""}
                      onChange={e => setProfileExtras(x => ({ ...x, upi: e.target.value }))}
                      placeholder="Saved UPI ID (e.g. name@upi)"
                      className="rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800/60 px-4 py-2.5 text-sm text-slate-900 dark:text-white"
                    />
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      localStorage.setItem("ps_v2_profile_extras", JSON.stringify(profileExtras));
                      pushToast("Billing details saved locally!", "success");
                    }}
                    className="px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold"
                  >
                    Save Billing Info
                  </button>
                </div>
              )}

              {profileSubTab === "privacy" && (
                <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-6 space-y-4 shadow max-w-2xl">
                  <h3 className="font-display font-bold text-base">Privacy, Storage &amp; Data Controls</h3>
                  <div className="flex flex-wrap gap-3">
                    <button
                      type="button"
                      onClick={() => {
                        const dump = { user, profile, personalHistory, alertSettings, exported_at: new Date().toISOString() };
                        const blob = new Blob([JSON.stringify(dump, null, 2)], { type: "application/json" });
                        const a = document.createElement("a");
                        a.href = URL.createObjectURL(blob);
                        a.download = "powersense_account_data.json";
                        a.click();
                        pushToast("Account data downloaded!", "success");
                      }}
                      className="px-4 py-2.5 rounded-xl bg-indigo-600 text-white text-xs font-semibold"
                    >
                      ⬇ Export My Data (JSON)
                    </button>
                    <button
                      type="button"
                      onClick={handleClearChat}
                      className="px-4 py-2.5 rounded-xl border border-amber-500/40 text-amber-600 dark:text-amber-300 text-xs font-semibold"
                    >
                      🗑 Clear AI Chat History
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        localStorage.removeItem("ps_v2_profile_extras");
                        localStorage.removeItem("ps_v2_ui_prefs");
                        pushToast("Local browser cache cleared!", "success");
                      }}
                      className="px-4 py-2.5 rounded-xl border border-rose-500/40 text-rose-500 text-xs font-semibold"
                    >
                      Reset Local Cache
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* SETTINGS */}
          {activeTab === "settings" && (
            <div className="stagger-in grid lg:grid-cols-2 gap-6">
              {/* Left: Appearance, Background, Sound & Language */}
              <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-6 space-y-5 shadow">
                <h3 className="font-display font-bold text-lg">{t.settingsTitle}</h3>

                <div className="flex items-center justify-between py-2 border-b border-slate-200 dark:border-white/10">
                  <div>
                    <div className="text-sm font-semibold">Dark Mode</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">Switch between crisp Light and Dark UI</div>
                  </div>
                  <label className="ps-switch">
                    <input type="checkbox" checked={darkMode} onChange={e => setDarkMode(e.target.checked)} />
                    <span className="ps-switch-track" />
                  </label>
                </div>

                <div className="space-y-2 py-2 border-b border-slate-200 dark:border-white/10">
                  <div className="text-sm font-semibold">Background Ambient Glow</div>
                  <div className="flex flex-wrap gap-2">
                    {[
                      { id: "indigo", label: "Indigo Glow", dot: "bg-indigo-500" },
                      { id: "cyan", label: "Cyber Cyan", dot: "bg-cyan-500" },
                      { id: "emerald", label: "Emerald", dot: "bg-emerald-500" },
                      { id: "amber", label: "Sunset Amber", dot: "bg-amber-500" },
                    ].map(bg => (
                      <button
                        key={bg.id}
                        type="button"
                        onClick={() => setUiPrefs(p => ({ ...p, bgTheme: bg.id }))}
                        className={`px-3 py-1.5 rounded-xl text-xs font-semibold flex items-center gap-2 border ${
                          uiPrefs.bgTheme === bg.id ? "border-indigo-500 bg-indigo-500/15 text-indigo-600 dark:text-indigo-300" : "border-slate-200 dark:border-white/10"
                        }`}
                      >
                        <span className={`h-2.5 w-2.5 rounded-full ${bg.dot}`} />
                        {bg.label}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex items-center justify-between py-2 border-b border-slate-200 dark:border-white/10">
                  <div>
                    <div className="text-sm font-semibold">Touch &amp; Button Click Sounds</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">Play subtle audio feedback on taps</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button type="button" onClick={() => playUiTone("success")} className="px-2.5 py-1 rounded-lg border border-slate-300 dark:border-white/10 text-[11px] font-semibold">Test</button>
                    <label className="ps-switch">
                      <input type="checkbox" checked={uiPrefs.touchSound} onChange={e => setUiPrefs(p => ({ ...p, touchSound: e.target.checked }))} />
                      <span className="ps-switch-track" />
                    </label>
                  </div>
                </div>

                <div className="flex items-center justify-between py-2 border-b border-slate-200 dark:border-white/10">
                  <div>
                    <div className="text-sm font-semibold">Alert Sound Effects</div>
                    <div className="text-xs text-slate-500 dark:text-slate-400">Chime when high-load alerts trigger</div>
                  </div>
                  <label className="ps-switch">
                    <input type="checkbox" checked={uiPrefs.soundEffects} onChange={e => setUiPrefs(p => ({ ...p, soundEffects: e.target.checked }))} />
                    <span className="ps-switch-track" />
                  </label>
                </div>

                <div className="grid sm:grid-cols-2 gap-3 pt-1">
                  <div>
                    <label className="block text-xs font-semibold text-slate-500 dark:text-slate-400 mb-1">App Language</label>
                    <select
                      value={uiPrefs.language}
                      onChange={e => setUiPrefs(p => ({ ...p, language: e.target.value }))}
                      className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-xs font-semibold text-slate-900 dark:text-white"
                    >
                      <option>English</option>
                      <option>Kannada (ಕನ್ನಡ)</option>
                      <option>Hindi (हिन्दी)</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-500 dark:text-slate-400 mb-1">Billing Currency</label>
                    <select
                      value={uiPrefs.currency}
                      onChange={e => setUiPrefs(p => ({ ...p, currency: e.target.value }))}
                      className="w-full rounded-xl border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800 px-3 py-2 text-xs font-semibold text-slate-900 dark:text-white"
                    >
                      <option>₹ INR</option>
                      <option>$ USD</option>
                      <option>€ EUR</option>
                    </select>
                  </div>
                </div>
              </div>

              {/* Right: Backend Alert Thresholds & Rules */}
              <div className="rounded-2xl border border-slate-200 dark:border-white/10 bg-white/85 dark:bg-slate-900/75 p-6 space-y-5 shadow">
                <h3 className="font-display font-bold text-lg">{t.alertRulesTitle}</h3>
                {[
                  { key: "anomaly_alerts", label: "ML Anomaly Alerts", desc: "Isolation Forest unusual pattern detection" },
                  { key: "over_current_alerts", label: "Over-Current Alerts", desc: "Trigger above max Amperes", numKey: "current_threshold", unit: "A" },
                  { key: "high_energy_alerts", label: "High Energy Alerts", desc: "Trigger above kWh limit", numKey: "high_energy_threshold", unit: "kWh" },
                  { key: "forecast_alerts", label: "Forecast Threshold Alerts", desc: "Trigger when predicted kWh exceeds limit", numKey: "forecast_threshold", unit: "kWh" },
                ].map(row => (
                  <div key={row.key} className="flex items-center justify-between gap-4 py-2.5 border-b border-slate-200 dark:border-white/10">
                    <div>
                      <div className="text-sm font-semibold">{row.label}</div>
                      <div className="text-xs text-slate-500 dark:text-slate-400">{row.desc}</div>
                    </div>
                    <div className="flex items-center gap-3">
                      {row.numKey && (
                        <div className="flex items-center gap-1">
                          <input
                            type="number" min="0.1" step="0.5"
                            value={alertSettings[row.numKey]}
                            onChange={e => setAlertSettings(s => ({ ...s, [row.numKey]: Number(e.target.value) || 0.1 }))}
                            className="w-20 rounded-lg border border-slate-300 dark:border-white/10 bg-slate-50 dark:bg-slate-800 px-2.5 py-1 text-xs font-bold text-slate-900 dark:text-white text-right"
                          />
                          <span className="text-xs text-slate-500 dark:text-slate-400">{row.unit}</span>
                        </div>
                      )}
                      <label className="ps-switch">
                        <input type="checkbox" checked={Boolean(alertSettings[row.key])} onChange={e => setAlertSettings(s => ({ ...s, [row.key]: e.target.checked }))} />
                        <span className="ps-switch-track" />
                      </label>
                    </div>
                  </div>
                ))}
                <div className="flex flex-wrap gap-3 pt-2">
                  <button
                    type="button"
                    onClick={async () => {
                      try {
                        await apiRequest("/alert-settings", { method: "PUT", body: JSON.stringify(alertSettings) });
                        if (uiPrefs.soundEffects) playUiTone("success");
                        pushToast("Settings & thresholds saved!", "success");
                      } catch (err) { pushToast(err.message, "error"); }
                    }}
                    className="px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold"
                  >
                    Save Preferences
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      const defaults = { anomaly_alerts: true, over_current_alerts: true, high_energy_alerts: true, forecast_alerts: true, current_threshold: 10, high_energy_threshold: 40, forecast_threshold: 40 };
                      setAlertSettings(defaults);
                      setUiPrefs({ bgTheme: "indigo", soundEffects: true, touchSound: true, pushNotifications: true, weeklySummary: false, language: "English", currency: "₹ INR" });
                      pushToast("Reset to default preferences.", "info");
                    }}
                    className="px-4 py-2.5 rounded-xl border border-slate-300 dark:border-white/10 text-xs font-semibold"
                  >
                    Reset Defaults
                  </button>
                </div>
              </div>
            </div>
          )}
        </main>        
      </div>

      {/* Mobile Bottom Nav */}
      <nav className="md:hidden fixed bottom-0 inset-x-0 z-40 glass-panel border-t border-white/10 bg-slate-900/90 grid grid-cols-5 py-2 text-[11px]">
        {navItems.slice(0, 5).map(item => (
          <button key={item.id} type="button" onClick={() => setActiveTab(item.id)} className={`flex flex-col items-center gap-0.5 ${activeTab === item.id ? "text-indigo-400 font-bold" : "text-slate-400"}`}>
            <span>{item.icon}</span><span>{item.label}</span>
          </button>
        ))}
      </nav>

      {/* Floating AI Chat Box */}
      <button
        type="button"
        onClick={() => setChatOpen(o => !o)}
        className="fixed right-5 bottom-20 md:bottom-6 z-50 px-4 py-3 rounded-full bg-gradient-to-r from-indigo-600 to-purple-600 text-white text-sm font-bold shadow-xl hover:scale-105 transition"
      >
        💬 {t.askAi}
      </button>

      {chatOpen && (
        <div className="fixed right-5 bottom-36 md:bottom-20 z-50 w-[min(380px,calc(100vw-28px))] rounded-2xl border border-white/15 bg-slate-900/95 glass-panel shadow-2xl overflow-hidden flex flex-col max-h-[520px]">
          <div className="px-4 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white flex items-center justify-between">
            <div>
              <div className="font-bold text-sm">⚡ PowerSense AI</div>
              <div className="text-[11px] text-indigo-100">Persistent energy assistant</div>
            </div>
            <div className="flex gap-2">
              <button type="button" onClick={handleClearChat} className="text-xs px-2 py-1 rounded bg-white/15">Clear</button>
              <button type="button" onClick={() => setChatOpen(false)} className="text-xs px-2 py-1 rounded bg-white/15">×</button>
            </div>
          </div>
          <div className="px-3 py-2 flex flex-wrap gap-1.5 border-b border-white/10">
            {["Summary", "Devices", "Alerts", "Forecast", "Save tips"].map(chip => (
              <button key={chip} type="button" onClick={() => handleSendChat(chip)} className="px-2.5 py-1 rounded-full bg-indigo-500/15 text-indigo-300 text-[11px] font-semibold">
                {chip}
              </button>
            ))}
          </div>
          <div className="flex-1 overflow-y-auto p-3 space-y-2.5 min-h-[190px]">
            {chatMessages.map((m, i) => (
              <div key={i} className={`max-w-[85%] px-3 py-2 rounded-xl text-xs whitespace-pre-line ${m.sender === "user" ? "ml-auto bg-indigo-600 text-white" : "bg-slate-800 text-slate-100"}`}>
                {m.text}
              </div>
            ))}
            <div ref={chatEndRef} />
          </div>
          <form onSubmit={e => { e.preventDefault(); handleSendChat(); }} className="p-2.5 border-t border-white/10 flex gap-2">
            <input
              type="text" value={chatInput} onChange={e => setChatInput(e.target.value)}
              placeholder="Ask about your energy..."
              className="flex-1 rounded-xl bg-slate-800 border border-white/10 px-3 py-2 text-xs text-white focus:outline-none"
            />
            <button type="submit" disabled={chatBusy} className="px-3.5 py-2 rounded-xl bg-indigo-600 text-white text-xs font-bold">Send</button>
          </form>
        </div>
      )}

      {/* Toasts */}
      <div className="fixed left-1/2 -translate-x-1/2 bottom-5 z-50 space-y-2">
        {toasts.map(t => (
          <div key={t.id} className={`px-4 py-2.5 rounded-xl text-xs font-semibold shadow-lg ${t.type === "error" ? "bg-rose-600 text-white" : "bg-emerald-600 text-white"}`}>
            {t.text}
          </div>
        ))}
      </div>
    </div>
  );
}

ReactDOM.createRoot(document.getElementById("root")).render(<App />);
