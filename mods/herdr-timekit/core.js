// Pure clock rules for herdr-timekit: world-clock flags, clock and date text, timer and counter text from their saved
// state and a given time, and the world list parsed from timekit.py output. No herdr calls and no drawing here.

// Country code for the flag of each time zone the list is likely to hold; others show a globe.
export const COUNTRY = {
  "Asia/Seoul": "KR", "Asia/Tokyo": "JP", "Asia/Shanghai": "CN", "Asia/Hong_Kong": "HK", "Asia/Taipei": "TW",
  "Asia/Singapore": "SG", "Asia/Kolkata": "IN", "Asia/Dubai": "AE", "Europe/London": "GB", "Europe/Paris": "FR",
  "Europe/Berlin": "DE", "Europe/Madrid": "ES", "Europe/Rome": "IT", "Europe/Moscow": "RU", "America/New_York": "US",
  "America/Chicago": "US", "America/Denver": "US", "America/Los_Angeles": "US", "America/Toronto": "CA",
  "America/Sao_Paulo": "BR", "Australia/Sydney": "AU", "Pacific/Auckland": "NZ",
};

export const flagOf = (zone) => {
  const code = COUNTRY[zone];
  if (!code) return "🌐"; // globe
  return [...code].map((c) => String.fromCodePoint(0x1F1E6 + c.charCodeAt(0) - 65)).join("");
};

export const pad = (n) => String(n).padStart(2, "0");
export const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const clockText = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
export const dateText = (d) => `${DAYS[d.getDay()]}, ${MONTHS[d.getMonth()]} ${pad(d.getDate())}`;

// Same format as timekit.py format_seconds: M:SS, or H:MM:SS from one hour up.
export function fmtSeconds(seconds) {
  const s = Math.floor(seconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  return h ? `${h}:${pad(m)}:${pad(sec)}` : `${pad(m)}:${pad(sec)}`;
}

// Counter value from counter.json ({value, started_at}); nowSec is the current time in seconds.
export function counterText(c, nowSec) {
  if (!c || typeof c.value !== "number") return "0";
  return String(Math.floor(c.started_at == null ? c.value : c.value + (nowSec - c.started_at)));
}

// Timer text from timer.json ({status, remaining, end_at}); nowSec is the current time in seconds.
export function timerText(t, nowSec) {
  if (!t || !["idle", "running", "paused", "done"].includes(t.status)) return "--:--";
  if (t.status === "done") return "done";
  if (t.status === "running") return "▶ " + fmtSeconds(Math.max(0, t.end_at - nowSec));
  if (t.status === "paused") return "|| " + fmtSeconds(t.remaining);
  return fmtSeconds(t.remaining);
}

// World list from the output of `timekit.py world-times`: one zone, city and clock per line, tab separated.
export function parseWorldTimes(out) {
  return out ? out.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => {
    const [zone, city, clock] = l.split("\t");
    return { zone, city, clock };
  }) : [];
}
