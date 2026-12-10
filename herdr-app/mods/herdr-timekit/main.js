// herdr-app view for herdr-timekit: local time and date, refreshed every second, plus the counter, timer and
// world-clock controls. The buttons run src/timekit.py (same commands as the plugin's actions); the counter and timer
// values are read from the plugin's state files and worked out from their timestamps.

import { View, div, svg } from "gpui-kit";
import { v_flex, h_flex, Input, InputState } from "gpui-base";
import { exec, readTextFile, theme, props, openOverlay, closeOverlay } from "herdr";

const TK = "C:/work/app/herdr-timekit/src/timekit.py";

// Colours from the web design (the gradient is approximated with its blue stop: mods take solid colours).
const C = {
  ink: "#18254c", muted: "#7885a5", blue: "#4d82f5", sky: "#75c9f5", white: "#ffffff",
  line: "#8599c930", surface: "#ffffffc7", card: "#ffffffe6", green: "#34c759",
};

// Icons from herdr-app's shared icon folder (~/.config/herdr-app/icons).
const TAB_ICON = { clock: "icons/lucide/clock.svg", timer: "icons/lucide/timer.svg", counter: "icons/lucide/hash.svg", world: "icons/lucide/globe.svg" };

// Country code for the flag of each time zone the list is likely to hold; others show a globe.
const COUNTRY = {
  "Asia/Seoul": "KR", "Asia/Tokyo": "JP", "Asia/Shanghai": "CN", "Asia/Hong_Kong": "HK", "Asia/Taipei": "TW",
  "Asia/Singapore": "SG", "Asia/Kolkata": "IN", "Asia/Dubai": "AE", "Europe/London": "GB", "Europe/Paris": "FR",
  "Europe/Berlin": "DE", "Europe/Madrid": "ES", "Europe/Rome": "IT", "Europe/Moscow": "RU", "America/New_York": "US",
  "America/Chicago": "US", "America/Denver": "US", "America/Los_Angeles": "US", "America/Toronto": "CA",
  "America/Sao_Paulo": "BR", "Australia/Sydney": "AU", "Pacific/Auckland": "NZ",
};
const flag = (zone) => {
  const code = COUNTRY[zone];
  if (!code) return "\uD83C\uDF10"; // globe
  return [...code].map((c) => String.fromCodePoint(0x1F1E6 + c.charCodeAt(0) - 65)).join("");
};

const pad = (n) => String(n).padStart(2, "0");
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// Same format as timekit.py format_seconds: M:SS, or H:MM:SS from one hour up.
function fmtSeconds(seconds) {
  const s = Math.floor(seconds);
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  return h ? `${h}:${pad(m)}:${pad(sec)}` : `${pad(m)}:${pad(sec)}`;
}

// Runs a timekit.py command and reports the first line of its output or error.
function talk(cmd, cx, label, args = []) {
  this.status = label + "…";
  cx.notify();
  cx.spawn(async (cx) => {
    const r = await exec("python", ["-X", "utf8", TK, cmd, ...args], { timeout: 15000 }).catch((e) => ({ stderr: String(e) }));
    const err = (r.stderr ?? "").trim();
    const out = (r.stdout ?? "").trim();
    if (cmd === "world-times" && !err) this.worlds = out ? out.split("\n").map((l) => l.trim()).filter(Boolean).map((l) => {
      const [zone, city, clock] = l.split("\t");
      return { zone, city, clock };
    }) : [];
    this.status = err ? "error: " + err.split("\n")[0] : label + " done";
    cx.notify();
    // a world-add, world-remove or world-clear changed the list: read it again so the tab shows the saved list
    if (cmd.startsWith("world-") && cmd !== "world-times" && !err) talk.call(this, "world-times", cx, "world times");
  });
}

const askClose = () => openOverlay({ mod: "confirm", kind: "dialog", props: { title: "Close this window?", detail: "Enter closes it. Esc keeps it open.", command: { name: "overlay.close", args: { id: props().overlay } } } });

export default class PluginView extends View {
  init(_props, cx) {
    this.handle = cx.focus_handle();
    this.now = new Date();
    this.status = "ready";
    this.helpOpen = false; // Ctrl+H opens the key help; Esc closes it (and only it)
    this.helpTitle = "";
    this.helpLines = []; // filled from `timekit.py help`, the same text the TUI shows
    this.tab = "clock"; // clock, timer, counter or world
    this.worlds = null; // null until the world list is asked for
    this.autoRefresh = false; // re-read the world list every 30 seconds while the World tab is open
    this.zone = InputState.new({ placeholder: "City or time zone (e.g. Seoul, Asia/Tokyo)" });
    // Enter or leaving the field adds the typed zone (either one, so a missed Enter still applies).
    this.zone.on("submit", (_e, cx) => this.addZone(cx));
    this.zone.on("blur", (_e, cx) => this.addZone(cx));
    this.counter = null; // {value, started_at} from counter.json
    this.timer = null; // {status, remaining, end_at} from timer.json
    cx.spawn(async (cx) => {
      // Plugin state folder on Windows: %LOCALAPPDATA%\herdr\plugins\herdr-timekit (see default_state_dir in timekit.py).
      const local = (await exec("powershell", ["-NoProfile", "-Command", "$env:LOCALAPPDATA"]).catch(() => ({ stdout: "" }))).stdout.trim();
      this.stateDir = local + "\\herdr\\plugins\\herdr-timekit\\";
      await this.loadState();
      cx.notify();
    });
    cx.timer.every(1000, (cx) => {
      this.now = new Date();
      if (this.autoRefresh && this.tab === "world" && this.now.getSeconds() % 30 === 0) talk.call(this, "world-times", cx, "world times");
      if (this.stateDir) this.loadState().then(() => cx.notify());
      cx.notify();
    });
  }

  addZone(cx) {
    const v = this.zone.value().trim();
    if (!v) return;
    this.zone.set_value("");
    talk.call(this, "world-add", cx, "world add", [v]);
  }

  // Opens the help panel and reads its title and lines from timekit.py help (first line = title).
  openHelp(cx) {
    this.helpOpen = true;
    cx.notify();
    cx.spawn(async (cx) => {
      const r = await exec("python", ["-X", "utf8", TK, "help"], { timeout: 15000 }).catch(() => ({ stdout: "" }));
      const lines = (r.stdout ?? "").trim().split("\n");
      this.helpTitle = lines[0] ?? "";
      this.helpLines = lines.slice(1);
      cx.notify();
    });
  }

  selectTab(key, cx) {
    this.tab = key;
    if (key === "world") talk.call(this, "world-times", cx, "world times");
    cx.notify();
  }

  // Reads counter.json and timer.json; a missing or broken file leaves the value at its default.
  async loadState() {
    const read = (name) => readTextFile(this.stateDir + name).then((text) => JSON.parse(text)).catch(() => null);
    this.counter = await read("counter.json");
    this.timer = await read("timer.json");
  }

  counterText() {
    const c = this.counter;
    if (!c || typeof c.value !== "number") return "0";
    const now = Date.now() / 1000;
    return String(Math.floor(c.started_at == null ? c.value : c.value + (now - c.started_at)));
  }

  timerText() {
    const t = this.timer;
    if (!t || !["idle", "running", "paused", "done"].includes(t.status)) return "--:--";
    if (t.status === "done") return "done";
    if (t.status === "running") return "▶ " + fmtSeconds(Math.max(0, t.end_at - Date.now() / 1000));
    if (t.status === "paused") return "|| " + fmtSeconds(t.remaining);
    return fmtSeconds(t.remaining);
  }

  render(cx) {
    const d = this.now;
    const time = `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
    const date = `${DAYS[d.getDay()]}, ${MONTHS[d.getMonth()]} ${pad(d.getDate())}`;

    // Buttons: primary (blue, white text) for Start and Refresh, the rest white translucent with a thin border.
    const btn = (id, label, onClick, primary = false) => div().id(id).flex_1().h(40).flex().items_center().justify_center().rounded(12)
      .bg(primary ? C.blue : C.surface).border(primary ? 0 : 1).border_color(C.line)
      .text_color(primary ? C.white : C.ink).text_size(13).font_semibold()
      .on_click(onClick).child(label);
    const row = (...children) => h_flex().gap(8).children(children);
    const bigValue = (text) => div().text_size(56).font_bold().text_color(C.ink).font_family("JetBrains Mono").child(text);

    // Icon-only tab row: selected = blue fill with white icon, others = white translucent with muted icon.
    const tab = (key) => {
      const on = this.tab === key;
      return div().id("herdr-timekit-tab-" + key).flex_1().h(49).flex().items_center().justify_center().rounded(15)
        .bg(on ? C.blue : C.surface).border(on ? 0 : 1).border_color(C.line)
        .on_click((_e, cx) => this.selectTab(key, cx))
        .child(svg(TAB_ICON[key]).size(20).text_color(on ? C.white : C.muted));
    };

    let body;
    if (this.tab === "clock") {
      body = [
        v_flex().flex_1().items_center().justify_center().gap(6)
          .child(div().text_size(56).font_bold().text_color(C.ink).font_family("JetBrains Mono").child(time))
          .child(div().text_size(14).text_color(C.muted).child(date)),
      ];
    } else if (this.tab === "timer") {
      body = [
        v_flex().flex_1().items_center().justify_center().gap(6)
          .child(bigValue(this.timerText())),
        row(
          btn("herdr-timekit-timer-start", "Start", (_e, cx) => talk.call(this, "timer-start", cx, "timer start"), true),
          btn("herdr-timekit-timer-pause", "Pause", (_e, cx) => talk.call(this, "timer-pause", cx, "timer pause")),
          btn("herdr-timekit-timer-reset", "Reset", (_e, cx) => talk.call(this, "timer-reset", cx, "timer reset"))),
      ];
    } else if (this.tab === "counter") {
      body = [
        v_flex().flex_1().items_center().justify_center().gap(6)
          .child(bigValue(this.counterText())),
        row(
          btn("herdr-timekit-counter-toggle", this.counter?.started_at != null ? "Stop" : "Start",
            (_e, cx) => talk.call(this, "counter-toggle", cx, "counter toggle"), true),
          btn("herdr-timekit-counter-reset", "Reset", (_e, cx) => talk.call(this, "counter-reset", cx, "counter reset"))),
      ];
    } else {
      body = [
        div().h(44).rounded(15).bg(C.surface).border(1).border_color(C.line).px(12).flex().items_center()
          .child(div().flex_1().min_w(0).child(Input.new(this.zone))),
        v_flex().h(2 * 52 + 6).gap(6).overflow_y_scroll() // two rows visible; a third or later row scrolls
          .children(this.worlds == null ? [div().text_size(12).text_color(C.muted).child("Loading…")]
            : this.worlds.length ? this.worlds.map((w, i) => h_flex().h(52).px(12).gap(10).items_center().rounded(14)
                .bg(C.card).border(1).border_color(C.line)
                .child(div().text_size(18).child(flag(w.zone)))
                .child(div().flex_1().min_w(150).text_size(14).font_semibold().text_color(C.ink).truncate().child(w.city))
                .child(div().text_size(14).text_color(C.muted).font_family("JetBrains Mono").child(w.clock))
                .child(div().id("herdr-timekit-world-remove-" + i).w(28).h(28).rounded(8).flex().items_center().justify_center()
                  .text_color(C.muted).text_size(16)
                  .on_click((_e, cx) => talk.call(this, "world-remove", cx, "world remove", [w.zone])).child("\u00D7")))
            : [div().flex_1().flex().items_center().justify_center().text_size(13).text_color(C.muted).child("No cities added yet")]),
        // auto-refresh checkbox: re-reads the world list every 30 seconds while this tab is open
        h_flex().id("herdr-timekit-world-auto").h(40).px(12).gap(8).items_center().rounded(12)
          .bg(C.surface).border(1).border_color(C.line)
          .on_click((_e, cx) => { this.autoRefresh = !this.autoRefresh; cx.notify(); })
          .child(div().w(14).h(14).rounded(4).border(1).border_color(C.line).bg(this.autoRefresh ? C.blue : C.white))
          .child(div().text_size(13).text_color(C.ink).child("Auto refresh")),
      ];
    }

    // Help panel laid over the whole view; only Esc closes it.
    const helpPanel = v_flex().id("herdr-timekit-help").absolute().inset_0().p(16).gap(10).rounded(30).bg(C.card).shadow_lg()
      .child(div().text_size(16).font_bold().text_color(C.ink).child(this.helpTitle))
      .children(this.helpLines.map((line) => div().text_size(13).text_color(C.ink).child(line)));

    return v_flex()
      .id("herdr-timekit")
      .track_focus(this.handle)
      .on_key_down((e, cx) => {
        if (this.helpOpen) {
          if (e.key === "escape") { this.helpOpen = false; cx.notify(); }
          return;
        }
        if (e.keystroke === "ctrl-h") return this.openHelp(cx);
        if (e.keystroke === "ctrl-q") return askClose();
      })
      .w(360).h_full().min_h(0).overflow_hidden()
      .child(v_flex().flex_1().min_h(0).p(16).gap(14).rounded(30).overflow_hidden().bg(C.surface).shadow_lg()
        // header: gradient-style logo tile, title, green status dot
        .child(h_flex().gap(10).items_center()
          .child(div().w(28).h(28).rounded(9).flex().items_center().justify_center().bg(C.blue)
            .child(svg("mods/herdr-timekit/icon.svg").size(14).text_color(C.white)))
          .child(div().flex_1().text_size(16).font_bold().text_color(C.ink).child("Timekit"))
          .child(div().id("herdr-timekit-close").w(24).h(24).rounded(8).flex().items_center().justify_center()
            .text_color(C.muted).text_size(14).on_click((_e, cx) => askClose()).child("✕"))
          .child(div().w(8).h(8).rounded(4).bg(C.green)))
        .child(h_flex().gap(6).children(["clock", "timer", "counter", "world"].map(tab)))
        .child(div().h(1).bg(C.line))
        .child(v_flex().h(250).min_h(0).gap(12).overflow_hidden().children(body))
        .child(div().text_size(11).text_color(C.muted).truncate().child(this.status))
        .when(this.helpOpen, (el) => el.child(helpPanel)));
  }
}
