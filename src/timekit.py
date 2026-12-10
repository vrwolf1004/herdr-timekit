"""herdr-timekit: 현재 시간, 세계 시간, 카운터, 타이머를 herdr 사이드바 맨 아래 블록에 보여 준다.

동작 방식
  - 공용 "herdr-dock" workspace 에 pane 하나를 두고 가짜 agent(timekit)로 등록한다. dock 이 없으면 만들고,
    이미 있으면(다른 플러그인이 만든 경우) pane 을 나눠 들어간다.
    agents 패널은 spaces 순서로 정렬되므로 dock 을 항상 맨 뒤로 옮기면 블록이 맨 아래에 온다.
  - 그 pane 에서 host 루프가 돈다. 별도 백그라운드 프로세스를 두지 않으므로 pane 을 닫으면 같이 끝난다.
  - 값은 $tk_now, $tk_world, $tk_counter, $tk_timer 토큰으로 이 pane 에만 붙는다.
  - 카운터와 타이머는 state dir 의 파일로 저장한다. 액션은 파일만 바꾸고, host 가 매초 파일을 읽어 반영한다.

명령
  ensure          workspace 와 host 를 확인하고 없으면 띄운다 (startup / event hook)
  stop            host 를 멈추고 자기 pane 을 닫는다 (dock 이 비면 workspace 도 닫는다)
  host            timekit pane 안에서 도는 루프. 상세 화면 표시 + 사이드바 토큰 갱신
  counter-reset   카운터를 0으로
  timer-start     타이머 시작 (멈춘 상태면 이어서, 끝났거나 처음이면 기본 시간부터)
  timer-pause     타이머 일시정지
  timer-reset     타이머를 기본 시간으로 되돌림
"""

import argparse
import json
import os
import re
import select
import sys
import threading
import time
import unicodedata
from datetime import datetime
import zoneinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import grid_path  # noqa: F401  (herdr-dock-grid on sys.path, before herdr_api)
import herdr_api


import dock_layout as dock
import holiday_source
import i18n
from i18n import t

# 입력줄에서 쓰는 제어 문자
CR = chr(13)
LF = chr(10)
ESC = chr(27)
BS = chr(8)
DEL = chr(127)

PLUGIN_ID = "herdr-timekit"
SOURCE = f"plugin:{PLUGIN_ID}"
# 하단 고정 블록을 두는 공용 workspace. feedbag, stockpulse 와 같은 이름을 쓴다.
DOCK_LABEL = "herdr-dock"
# 도크 블록이 3개일 때 빈 4번째 칸에 띄우는 소개 pane 의 이름 (정의는 intro.py 에 있다)
INTRO_LABEL = "herdr-dock-intro"
INTRO_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "intro.py")
AGENT_ID = "timekit"
DISPLAY_AGENT = "timekit"

TICK_SECONDS = 1             # 루프 한 바퀴 (heartbeat, 토큰 갱신)
HEARTBEAT_STALE_SECONDS = 10  # 이보다 오래 heartbeat 가 없으면 host 가 죽은 것으로 본다
TOKEN_TTL_MS = 15_000         # host 가 죽으면 토큰이 이 시간 뒤 사라진다
LAYOUT_EVERY_TICKS = 5        # 맨 아래 위치 확인, agent 재등록 주기
MAX_SOCKET_FAILURES = 10
DEFAULT_TIMER_SECONDS = 1500
# 키 1~6 으로 고르는 타이머 프리셋 (초)
TIMER_PRESETS = {"1": 10, "2": 30, "3": 60, "4": 1200, "5": 1800, "6": 3600}
# now_style 설정으로 고르는 현재 시간 표시 형식. 초는 표시하지 않는다. 모르는 값이면 기본(hm)을 쓴다.
# kor12 는 한국어 오전/오후 표기라 아래 now_text 에서 따로 만든다.
NOW_STYLES = {
    "hm": "%H:%M",
    "12h": "%I:%M %p",
    "date": "%m/%d %H:%M",
    "week": "%a %H:%M",
    "dateweek": "%m/%d %a %H:%M",
    "compact": "%H%M",
    "ymd": "%Y-%m-%d",
    "ymdhm": "%Y-%m-%d %H:%M",
    "kor12": None,
    "full_kor": None,
    "full_en": None,
}
DEFAULT_NOW_STYLE = "hm"
# herdr-sidebar 는 포커스된 탭마다 사이드바를 자동으로 띄운다. dock 에 뜨면 잠시 뒤 숨기기 키(b)를 보낸다.
SIDEBAR_TOKEN_PREFIX = "herdr-sidebar"
SIDEBAR_HIDE_KEY = "b"
SIDEBAR_HIDE_DELAY_SECONDS = 1
SIDEBAR_HIDE_RETRY_SECONDS = 5


# ---------------------------------------------------------------- 경로/설정


def default_state_dir():
    path = os.environ.get("HERDR_PLUGIN_STATE_DIR")
    if path:
        return path
    base = os.environ.get("LOCALAPPDATA") if herdr_api.IS_WINDOWS else os.path.expanduser("~/.local/state")
    return os.path.join(base or os.path.expanduser("~"), "herdr", "plugins", PLUGIN_ID)


def default_config_dir():
    path = os.environ.get("HERDR_PLUGIN_CONFIG_DIR")
    if path:
        return path
    if herdr_api.IS_WINDOWS:
        base = os.environ.get("APPDATA", os.path.expanduser("~/AppData/Roaming"))
    else:
        base = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    return os.path.join(base, "herdr", "plugins", "config", PLUGIN_ID)


def load_config(config_dir):
    """config.json 을 읽는다. 파일이 없으면 빈 설정, 형식이 틀리면 ValueError."""
    path = os.path.join(config_dir, "config.json")
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, encoding="utf-8") as file:
            loaded = json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"cannot read {path}: {error}") from error
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return loaded


def display_width(text):
    """터미널에서 차지하는 칸 수. 한글과 전각 문자는 두 칸으로 세고, 색 코드는 세지 않는다."""
    text = re.sub(r"\x1b\[[0-9;]*m", "", text)
    return sum(2 if unicodedata.east_asian_width(char) in ("W", "F") else 1 for char in text)


def dim_keys(text):
    """줄마다 첫 [ 부터 끝까지, 단축키 안내를 회색으로 한다."""
    lines = []
    for line in text.split("\n"):
        index = line.find("[")
        lines.append(line if index < 0 else line[:index] + "\x1b[2m" + line[index:] + "\x1b[0m")
    return "\n".join(lines)


PANEL_INNER = 46
PROGRESS_WIDTH = 16
TIMER_STATUS_TEXT = {"idle": "ready", "running": "running", "paused": "paused", "done": "done"}


def pad_to(text, width):
    return text + " " * max(0, width - display_width(text))


def panel_row(text):
    """패널 한 줄. 양쪽 테두리 사이를 PANEL_INNER 칸으로 맞춘다."""
    return "│ " + pad_to(text, PANEL_INNER - 1) + "│"


def timer_bar(timer, now, default_seconds, width=PROGRESS_WIDTH):
    """남은 시간을 막대로 보여 준다. 기본 시간이 모두 남아 있으면 가득 찬다."""
    if timer["status"] == "running":
        remaining = max(0.0, timer["end_at"] - now)
    elif timer["status"] == "done":
        remaining = 0.0
    else:
        remaining = float(timer["remaining"])
    total = timer.get("total", default_seconds)
    fraction = min(1.0, remaining / total) if total else 0.0
    filled = round(fraction * width)
    return "█" * filled + "░" * (width - filled)


def center(text, width):
    space = width - display_width(text)
    left = space // 2
    return " " * left + text + " " * (space - left)


# box_style 설정으로 고르는 시계 테두리 모양. corners 는 왼위, 오른위, 왼아래, 오른아래 순서다.
BOX_STYLES = {
    "double_star": {"corners": "╔╗╚╝", "edge": "═", "side": "║", "ornament": "⭐"},
    "square_dot": {"corners": "┌┐└┘", "edge": "─", "side": "│", "ornament": "·"},
    "round_star": {"corners": "╭╮╰╯", "edge": "─", "side": "│", "ornament": "✦"},
    "heavy_diamond": {"corners": "┏┓┗┛", "edge": "━", "side": "┃", "ornament": "◆"},
    "round_heart": {"corners": "╭╮╰╯", "edge": "─", "side": "│", "ornament": "♥"},
    "emoji_flower": {"corners": "╔╗╚╝", "edge": "═", "side": "║", "ornament": "🌸"},
    "emoji_sparkle": {"corners": "╭╮╰╯", "edge": "─", "side": "│", "ornament": "✨"},
    "emoji_person": {"corners": "┌┐└┘", "edge": "─", "side": "│", "ornament": "🧍"},
    "emoji_tulip": {"corners": "╔╗╚╝", "edge": "═", "side": "║", "ornament": "🌷"},
    "emoji_rose": {"corners": "╭╮╰╯", "edge": "─", "side": "│", "ornament": "🌹"},
}
DEFAULT_BOX_STYLE = "double_star"


def watch_lines(moment, mark, box_style=DEFAULT_BOX_STYLE, timer_label=None, counter_label=None):
    """선택한 테두리 안에 장식, 시각, 날짜, 장식을 넣은 여섯 줄을 돌려준다. 휴일이면 날짜 앞에 이모지를 붙인다.
    timer_label 이 있으면 시각 자리에 타이머 값을, 날짜 자리에 TIMER 를 넣는다."""
    style = BOX_STYLES.get(box_style, BOX_STYLES[DEFAULT_BOX_STYLE])
    top_left, top_right, bottom_left, bottom_right = style["corners"]
    period = t("box.pm") if moment.hour >= 12 else t("box.am")
    time_text = f"{period} {moment.hour % 12 or 12}:{moment.minute:02d}"
    date_text = moment.strftime("%m/%d")
    if mark:
        date_text = f"{mark['emoji']} {date_text}"
    if counter_label:
        time_text = counter_label
        date_text = t("box.counter")
    elif timer_label:
        time_text = timer_label
        date_text = t("box.timer")
    width = max(display_width(time_text), display_width(date_text)) + 6
    ornament = style["ornament"]
    count = width // (display_width(ornament) + 1)
    stars = center(" ".join([ornament] * count), width)
    side = style["side"]
    return [
        top_left + style["edge"] * width + top_right,
        side + stars + side,
        side + center(time_text, width) + side,
        side + center(date_text, width) + side,
        side + stars + side,
        bottom_left + style["edge"] * width + bottom_right,
    ]


def valid_holiday(entry):
    """날짜는 YYYY-MM-DD 로 실제 있는 날이고, emoji 와 name 은 문자열이어야 한다. 아니면 이유를 돌려준다."""
    if not isinstance(entry, dict):
        return "not an object"
    try:
        datetime.strptime(str(entry.get("date")), "%Y-%m-%d")
    except ValueError:
        return f"bad date {entry.get('date')!r}"
    if not isinstance(entry.get("emoji"), str) or not isinstance(entry.get("name"), str):
        return "emoji and name must be strings"
    return None


def load_holidays(path=None):
    """holidays.json 을 읽어 날짜(YYYY-MM-DD) → 휴일 항목 사전을 만든다. 파일이 없거나 고장나면 빈 사전이다.
    형식이 틀린 항목은 건너뛰고 stderr 에 이유를 한 줄씩 남긴다."""
    if path is None:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "holidays.json")
    try:
        with open(path, encoding="utf-8") as file:
            entries = json.load(file).get("holidays", [])
    except (OSError, json.JSONDecodeError, AttributeError):
        return {}
    holidays = {}
    for entry in entries if isinstance(entries, list) else []:
        problem = valid_holiday(entry)
        if problem:
            print(f"holidays.json: skipped entry ({problem})", file=sys.stderr)
            continue
        holidays[entry["date"]] = entry
    return holidays


def holiday_mark(moment, config, holidays):
    """오늘이 휴일이면 그 항목을, 아니면 None 을 돌려준다. holiday_theme 을 false 로 두면 항상 None."""
    if not config.get("holiday_theme", True):
        return None
    return holidays.get(moment.strftime("%Y-%m-%d"))


def now_text(moment, config):
    """현재 시간 토큰. digital 형식 문자열."""
    style = config.get("now_style", DEFAULT_NOW_STYLE)
    if style not in NOW_STYLES:
        style = DEFAULT_NOW_STYLE
    if style == "kor12":
        period = "오전" if moment.hour < 12 else "오후"
        return f"{period} {moment.hour % 12 or 12}:{moment.minute:02d}"
    if style == "full_kor":
        period = "오전" if moment.hour < 12 else "오후"
        return f"{moment:%Y-%m-%d} {period} {moment.hour % 12 or 12}시 {moment.minute}분"
    if style == "full_en":
        period = "AM" if moment.hour < 12 else "PM"
        return f"{moment:%Y-%m-%d} {period} {moment.hour % 12 or 12}:{moment.minute:02d}"
    return moment.strftime(NOW_STYLES[style])


def timer_default_seconds(config):
    value = config.get("default_timer_seconds", DEFAULT_TIMER_SECONDS)
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return DEFAULT_TIMER_SECONDS


HOST_LOG_MAX_BYTES = 1024 * 1024  # host.log 가 이 크기를 넘으면 host.log.1 로 옮기고 새로 쓴다 (host.log.1 은 덮어쓴다)


class State:
    """state dir 안의 작은 파일들. host 와 액션이 서로 다른 프로세스라 파일로 주고받는다."""

    def __init__(self, directory):
        self.directory = directory
        os.makedirs(directory, exist_ok=True)

    def path(self, name):
        return os.path.join(self.directory, name)

    def read(self, name):
        try:
            with open(self.path(name), encoding="utf-8") as file:
                return file.read().strip() or None
        except OSError:
            return None

    def write(self, name, value):
        # 임시 파일에 쓰고 바꿔 끼운다. 중간에 멈춰도 읽는 쪽은 예전 값이나 새 값 중 하나만 본다.
        target = self.path(name)
        temp = target + ".tmp"
        with open(temp, "w", encoding="utf-8") as file:
            file.write(value)
        os.replace(temp, target)

    def remove(self, name):
        try:
            os.remove(self.path(name))
        except OSError:
            pass

    def append_log(self, message):
        """host.log 에 한 줄 덧붙인다. 1MB 를 넘었으면 host.log.1 로 옮기고 새로 쓴다.
        쓰기 실패는 무시한다. 로그 때문에 시계 표시가 멈추면 안 된다."""
        path = self.path("host.log")
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}\n"
        try:
            if os.path.exists(path) and os.path.getsize(path) > HOST_LOG_MAX_BYTES:
                os.replace(path, path + ".1")
            with open(path, "a", encoding="utf-8") as file:
                file.write(line)
        except OSError:
            pass

    def touch_heartbeat(self):
        self.write("heartbeat", str(time.time()))

    def host_alive(self):
        beat = self.read("heartbeat")
        try:
            return beat is not None and time.time() - float(beat) < HEARTBEAT_STALE_SECONDS
        except ValueError:
            return False

    def read_counter_state(self):
        """카운터 상태. value 는 started_at 시점의 값이고, started_at 이 None 이면 멈춰 있다."""
        try:
            loaded = json.loads(self.read("counter.json") or "null")
        except json.JSONDecodeError:
            loaded = None
        if not isinstance(loaded, dict) or not isinstance(loaded.get("value"), (int, float)):
            return {"value": 0, "started_at": None}
        return loaded

    def write_counter_state(self, counter):
        self.write("counter.json", json.dumps(counter))

    def read_timer(self, default_seconds):
        """타이머 상태. status 는 idle, running, paused, done 중 하나다."""
        try:
            timer = json.loads(self.read("timer.json") or "null")
        except json.JSONDecodeError:
            timer = None
        valid = (
            isinstance(timer, dict)
            and timer.get("status") in ("idle", "running", "paused", "done")
            and isinstance(timer.get("remaining"), (int, float))
        )
        if not valid:
            return {"status": "idle", "remaining": default_seconds, "end_at": None, "total": default_seconds}
        return timer

    def write_timer(self, timer):
        self.write("timer.json", json.dumps(timer))


# ---------------------------------------------------------------- 표시 값


def format_seconds(seconds):
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def timer_text(timer, now):
    """사이드바에 보일 타이머 값. 실행 중이면 ▶, 멈춤이면 ||, 끝났으면 done 을 붙인다."""
    status = timer["status"]
    if status == "running":
        remaining = max(0.0, timer["end_at"] - now)
        return f"▶ {format_seconds(remaining)}"
    if status == "done":
        return "done"
    if status == "paused":
        return f"|| {format_seconds(timer['remaining'])}"
    return format_seconds(timer["remaining"])


def world_text(timezones):
    """설정된 시간대마다 약어와 현재 시각을 한 줄로 이어 붙인다. 잘못된 이름은 ?? 로 표시한다."""
    parts = []
    now = datetime.now()
    for name in timezones:
        try:
            local = now.astimezone(ZoneInfo(name))
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            parts.append("??")
            continue
        parts.append(f"{local.tzname()} {local.strftime('%H:%M')}")
    return " ".join(parts) if parts else "-"


def world_lines(zones, limit=4):
    """세계 시간을 패널 한 줄씩 나눈다. 도시 이름, 시각, 약어 순서이며 limit 을 넘는 시간대는 개수만 적는다."""
    if not zones:
        return ["-"]
    now = datetime.now()
    rows = []
    for name in zones[:limit]:
        try:
            local = now.astimezone(ZoneInfo(name))
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            rows.append(f"{name} ??")
            continue
        city = name.split("/")[-1].replace("_", " ")
        rows.append(f"{city:<14} {local:%H:%M} {local.tzname()}")
    if len(zones) > limit:
        rows.append(f"+{len(zones) - limit} more")
    return rows


def expire_timer(timer, now):
    """실행 중인 타이머가 끝 시각을 지났으면 done 으로 바꾼다. 바뀌었으면 True 를 돌려준다."""
    if timer["status"] == "running" and now >= timer["end_at"]:
        timer.update({"status": "done", "remaining": 0, "end_at": None})
        return True
    return False


def timer_start(timer, now, default_seconds):
    if timer["status"] == "running":
        return timer
    remaining = timer["remaining"] if timer["status"] in ("idle", "paused") else default_seconds
    total = timer.get("total", remaining) if timer["status"] in ("idle", "paused") else remaining
    return {"status": "running", "remaining": remaining, "end_at": now + remaining, "total": total}


def counter_value(counter, now):
    """카운터 값. 실행 중이면 시작한 뒤 지난 초만큼 올라간다."""
    if counter["started_at"] is None:
        return int(counter["value"])
    return int(counter["value"] + (now - counter["started_at"]))


def counter_toggle(counter, now):
    """카운터를 시작하거나 멈춘다. 멈출 때 지금까지 올라간 값을 저장한다."""
    if counter["started_at"] is None:
        return {"value": counter["value"], "started_at": now}
    return {"value": counter_value(counter, now), "started_at": None}


def timer_pause(timer, now):
    if timer["status"] != "running":
        return timer
    remaining = max(0.0, timer["end_at"] - now)
    return {"status": "paused", "remaining": remaining, "end_at": None, "total": timer.get("total", remaining)}


def timer_reset(default_seconds):
    return {"status": "idle", "remaining": default_seconds, "end_at": None, "total": default_seconds}


# ---------------------------------------------------------------- workspace / pane


def workspace_panes(workspace_id):
    panes = herdr_api.cli("pane", "list").get("panes", [])
    return [p for p in panes if p["workspace_id"] == workspace_id]


def is_sidebar(pane):
    return any(name.startswith(SIDEBAR_TOKEN_PREFIX) for name in (pane.get("tokens") or {}))


def ensure_intro(workspace_id, new_pane, cwd):
    """도크 블록이 3개이고 소개 칸이 없으면 빈 4번째 칸에 소개 문구를 띄운다. 이미 있으면 아무것도 하지 않는다."""
    agent_panes = {a["pane_id"] for a in herdr_api.cli("agent", "list").get("agents", [])}
    panes = [p for p in workspace_panes(workspace_id) if not is_sidebar(p)]
    if any(p.get("label") == INTRO_LABEL for p in panes):
        return
    blocks = [p for p in panes if p["pane_id"] in agent_panes or p["pane_id"] == new_pane]
    if len(blocks) != 3:
        return
    if any(not p.get("label") and not p.get("tokens") and p["pane_id"] not in agent_panes and p["pane_id"] != new_pane
           for p in panes):
        return  # 빈 칸이 이미 있으면 그 칸은 나중 블록이 쓴다
    pane_id = dock.grid_split(blocks[0]["pane_id"], cwd)
    herdr_api.cli("pane", "rename", pane_id, INTRO_LABEL)
    herdr_api.cli("pane", "run", pane_id, sys.executable, "-X", "utf8", INTRO_SCRIPT)


def ensure_workspace(state):
    """공용 dock workspace 와 그 안의 timekit pane 을 확보한다. 자리 배정과 정리는 herdr-dock-grid 공용 모듈이 한다."""
    workspace_id, pane_id = dock.ensure_dock_pane(PLUGIN_ID, state.directory)
    state.write("workspace.id", workspace_id)
    panes = workspace_panes(workspace_id)
    if any(p["pane_id"] == pane_id and p.get("label") == INTRO_LABEL for p in panes):
        herdr_api.cli("pane", "rename", pane_id, "--clear")  # 소개 칸을 블록이 쓰므로 이름을 지운다
    state.write("pane.id", pane_id)
    ensure_intro(workspace_id, pane_id, state.directory)
    return workspace_id, pane_id


def keep_at_bottom(workspace_id):
    workspaces = herdr_api.request("workspace.list", {}).get("workspaces", [])
    ids = [w["workspace_id"] for w in workspaces]
    if workspace_id not in ids:
        return False
    if ids[-1] != workspace_id:
        # insert_index 는 옮기기 전 목록 기준 "이 위치 앞에 넣기"다. 길이를 주면 맨 뒤로 간다.
        herdr_api.try_request("workspace.move", {"workspace_id": workspace_id, "insert_index": len(ids)})
    return True


# ---------------------------------------------------------------- ensure / stop


def host_command(state_dir, config_dir, pane_id):
    script = os.path.abspath(__file__)
    return [sys.executable, "-X", "utf8", script, "host", "--state", state_dir,
            "--config", config_dir, "--pane", pane_id]


def pane_alive(pane_id):
    """pane 이 아직 herdr 에 있는지. 닫힌 pane 의 heartbeat 가 몇 초 남아 있어도 블록은 다시 띄워야 한다."""
    if not pane_id:
        return False
    return herdr_api.cli("pane", "get", pane_id, check=False) is not None


def cmd_ensure(args):
    state = State(args.state)
    if state.host_alive() and pane_alive(state.read("pane.id")):
        return 0
    # workspace 를 만들면 workspace.created hook 이 곧바로 ensure 를 한 번 더 부른다.
    # host 가 첫 heartbeat 를 쓰기 전이라 두 번째 호출이 같은 pane 에 명령을 또 입력하지 않도록 막는다.
    starting = state.read("starting")
    try:
        if starting is not None and time.time() - float(starting) < HEARTBEAT_STALE_SECONDS:
            return 0
    except ValueError:
        pass
    state.write("starting", str(time.time()))
    _, pane_id = ensure_workspace(state)
    state.remove("stop")
    herdr_api.cli("pane", "run", pane_id, *host_command(args.state, args.config, pane_id))
    return 0


def cmd_stop(args):
    state = State(args.state)
    state.write("stop", str(time.time()))
    deadline = time.time() + 3
    while state.host_alive() and time.time() < deadline:
        time.sleep(0.2)
    workspace_id = state.read("workspace.id")
    pane_id = state.read("pane.id")
    if workspace_id:
        # dock 은 다른 플러그인과 같이 쓴다. 자기 pane 만 닫고, 남은 게 herdr-sidebar 뿐이면 workspace 도 닫는다.
        others = [p for p in workspace_panes(workspace_id) if p["pane_id"] != pane_id and not is_sidebar(p)]
        if others:
            if pane_id:
                herdr_api.cli("pane", "close", pane_id, check=False)
            ensure_intro(workspace_id, None, state.directory)  # 블록이 빠져 생긴 빈 칸에 소개를 띄운다
        else:
            herdr_api.cli("workspace", "close", workspace_id, check=False)
    for name in ("workspace.id", "pane.id", "heartbeat"):
        state.remove(name)
    dock.release_dock_pane(PLUGIN_ID)
    return 0


def cmd_counter(args):
    state = State(args.state)
    now = time.time()
    counter = state.read_counter_state()
    if args.action == "reset":
        counter = {"value": 0, "started_at": None}
    else:
        counter = counter_toggle(counter, now)
    state.write_counter_state(counter)
    return 0


def cmd_timer(args):
    state = State(args.state)
    default_seconds = timer_default_seconds(load_config_or_default(args.config))
    now = time.time()
    timer = state.read_timer(default_seconds)
    if args.action == "start":
        timer = timer_start(timer, now, default_seconds)
    elif args.action == "pause":
        timer = timer_pause(timer, now)
    else:
        timer = timer_reset(default_seconds)
    state.write_timer(timer)
    return 0


def load_config_or_default(config_dir):
    try:
        return load_config(config_dir)
    except ValueError as error:
        print(f"timekit: {error}", file=sys.stderr)
        return {}


# ---------------------------------------------------------------- host


class Host:
    def __init__(self, args):
        self.state = State(args.state)
        self.config_dir = args.config
        self.pane_id = args.pane
        self.workspace_id = self.state.read("workspace.id")
        self.sidebar_seen = {}  # 사이드바 pane id → 처음 본 시각
        self.sidebar_sent = {}  # 사이드바 pane id → 마지막으로 숨기기 키를 보낸 시각
        self.socket_failures = 0
        self.config_error = None
        self.holidays = load_holidays()  # 번들 파일을 먼저 쓰고, 연도가 바뀌면 백그라운드에서 받아 바꾼다
        self.holiday_key = None
        self.input_mode = None
        self.input_text = ""
        self.notice = ""
        self.quit_asked = False  # Ctrl+Q 를 눌러 종료를 묻는 중인지
        self.quit_requested = False  # 확인(y)을 받아 루프를 끝낼 때
        self.help_open = False  # Ctrl+H 도움말 창 (떠 있는 동안만, Esc 로 닫는다)
        self.timer_status = "idle"
        self.timer_label = ""
        self.registered_state = None
        self.mark = None
        self.counter_active = False
        self.counter_value_now = 0

    def settings(self):
        """매 틱 설정을 다시 읽는다. 고장난 파일이면 기본값을 쓰고 오류를 화면에 보여 준다."""
        try:
            config = load_config(self.config_dir)
            self.config_error = None
        except ValueError as error:
            config = {}
            self.config_error = str(error)
        return config

    def refresh_holidays(self, moment, config):
        """국가와 연도가 바뀌었을 때만 휴일을 다시 준비한다. 받는 동안에도 화면은 예전 목록으로 그린다."""
        country = config.get("holiday_country") or holiday_source.country_for_language(i18n.language())
        key = (country, moment.year)
        if key == self.holiday_key:
            return
        self.holiday_key = key
        bundled = load_holidays()

        def log(message):
            self.state.append_log(message)

        def work():
            self.holidays = holiday_source.holidays_for(self.state.directory, country, moment.year,
                                                        bundled=bundled, log=log)

        threading.Thread(target=work, daemon=True).start()

    def tokens(self, now, config):
        default_seconds = timer_default_seconds(config)
        timer = self.state.read_timer(default_seconds)
        if expire_timer(timer, now):
            self.state.write_timer(timer)
        self.timer_status = timer["status"]
        self.timer_label = timer_text(timer, now)
        self.timer_progress = timer_bar(timer, now, default_seconds)
        moment = datetime.fromtimestamp(now)
        self.refresh_holidays(moment, config)
        mark = holiday_mark(moment, config, self.holidays)
        self.mark = mark
        current = now_text(moment, config)
        if mark:
            current = f"{mark['emoji']} {current}"
        tokens = {
            "tk_now": current,
            "tk_world": world_text(config.get("timezones", [])),
            "tk_counter": self.counter_text(now),
            "tk_timer": timer_text(timer, now),
        }
        timer_label = self.timer_label if self.timer_status != "idle" else None
        if self.timer_status == "done":
            # 끝난 타이머는 1초마다 * 완료 * 와 완료 모양이 번갈아 나와 번쩍인다. 두 모양의 폭은 같다.
            word = t("status.done")
            timer_label = ("* " + word + " *") if int(now) % 2 == 0 else ("  " + word + "  ")
        counter = self.state.read_counter_state()
        self.counter_active = counter["started_at"] is not None
        self.counter_value_now = counter_value(counter, now)
        counter_label = f"# {self.counter_value_now}" if self.counter_active else None
        box = watch_lines(moment, mark, config.get("box_style", DEFAULT_BOX_STYLE), timer_label, counter_label)
        self.world_lines = world_lines(config.get("timezones", []))
        for index, line in enumerate(box, 1):
            tokens[f"tk_box{index}"] = line
        return tokens

    def display_name(self):
        """돌고 있는 타이머 또는 카운터 값을 에이전트 이름에 붙인다. 둘 다 멈춰 있으면 이름만 쓴다."""
        return DISPLAY_AGENT

    def agent_state(self):
        """타이머가 돌고 있으면 working, 아니면 idle 로 보고한다."""
        return "working" if (self.timer_status == "running" or self.counter_active) else "idle"

    def report(self, tokens):
        ok = herdr_api.try_request("pane.report_metadata", {
            "pane_id": self.pane_id,
            "source": SOURCE,
            "display_agent": self.display_name(),
            "tokens": tokens,
            "ttl_ms": TOKEN_TTL_MS,
        })
        self.socket_failures = 0 if ok else self.socket_failures + 1

    def register_agent(self):
        self.registered_state = self.agent_state()
        herdr_api.try_request("pane.report_agent", {
            "pane_id": self.pane_id,
            "source": SOURCE,
            "agent": AGENT_ID,
            "state": self.registered_state,
        })
        if self.workspace_id:
            try:
                keep_at_bottom(self.workspace_id)
            except (herdr_api.HerdrError, ValueError):
                pass

    def hide_foreign_sidebars(self, now):
        if not self.workspace_id:
            return
        try:
            panes = herdr_api.request("pane.list", {"workspace_id": self.workspace_id}).get("panes", [])
        except (herdr_api.HerdrError, ValueError):
            return
        sidebars = {p["pane_id"] for p in panes if p["pane_id"] != self.pane_id and is_sidebar(p)}
        for pane_id in list(self.sidebar_seen):
            if pane_id not in sidebars:
                self.sidebar_seen.pop(pane_id, None)
                self.sidebar_sent.pop(pane_id, None)
        for pane_id in sidebars:
            first_seen = self.sidebar_seen.setdefault(pane_id, now)
            if now - first_seen < SIDEBAR_HIDE_DELAY_SECONDS:
                continue
            if now - self.sidebar_sent.get(pane_id, 0) < SIDEBAR_HIDE_RETRY_SECONDS:
                continue
            herdr_api.try_request("pane.send_keys", {"pane_id": pane_id, "keys": [SIDEBAR_HIDE_KEY]})
            self.sidebar_sent[pane_id] = now

    def handle_input(self, key, config):
        """세계 시간 입력줄에서 누른 키를 처리한다. Enter 는 추가, Esc 는 취소, Backspace 는 한 글자 지움."""
        if key in (CR, LF):
            self.input_mode = None
            self.add_zone(self.input_text.strip())
            self.input_text = ""
        elif key == ESC:
            self.input_mode = None
            self.input_text = ""
        elif key in (BS, DEL):
            self.input_text = self.input_text[:-1]
        elif key.isprintable() and len(self.input_text) < 64:
            self.input_text += key

    def add_zone(self, zone):
        if not zone:
            self.notice = t("cli.error", message=t("cli.world_needs_zone", action="add"))
            return
        resolved = resolve_zone(zone)
        if resolved is None:
            self.notice = t("cli.error", message=t("cli.unknown_zone", zone=zone))
            return
        zone = resolved

        def add(config):
            zones = list(config.get("timezones", []))
            if zone in zones:
                return False
            config["timezones"] = zones + [zone]

        try:
            added = update_config(self.config_dir, add)
        except ValueError as error:
            self.notice = t("cli.error", message=str(error))
            return
        if not added:
            self.notice = t("cli.error", message=t("cli.already", zone=zone))
            return
        self.notice = t("world.added", zone=zone)

    def remove_last_zone(self):
        removed = []

        def drop_last(config):
            zones = list(config.get("timezones", []))
            if not zones:
                return False
            removed.append(zones.pop())
            config["timezones"] = zones

        try:
            dropped = update_config(self.config_dir, drop_last)
        except ValueError as error:
            self.notice = t("cli.error", message=str(error))
            return
        if not dropped:
            self.notice = t("world.empty")
            return
        self.notice = t("world.removed", zone=removed[0])

    def change_box_style(self):
        """시계 박스 디자인을 다음 것으로 바꾸고 config.json 에 저장한다."""
        names = list(BOX_STYLES)
        chosen = []

        def next_style(config):
            current = config.get("box_style", DEFAULT_BOX_STYLE)
            index = names.index(current) if current in names else names.index(DEFAULT_BOX_STYLE)
            config["box_style"] = names[(index + 1) % len(names)]
            chosen.append(config["box_style"])

        try:
            update_config(self.config_dir, next_style)
        except ValueError as error:
            self.notice = t("cli.error", message=str(error))
            return
        self.notice = t("box.changed", style=chosen[0])

    def counter_is_running(self):
        return self.state.read_counter_state()["started_at"] is not None

    def timer_is_running(self, now):
        timer = self.state.read_timer(DEFAULT_TIMER_SECONDS)
        return timer["status"] == "running" and now < timer["end_at"]

    def counter_text(self, now):
        """카운터 값. 실행 중이면 ▶, 멈춰 있으면 || 를 붙인다."""
        counter = self.state.read_counter_state()
        value = counter_value(counter, now)
        if counter["started_at"] is None:
            return f"|| {value}" if counter["value"] else str(value)
        return f"▶ {value}"

    def handle_key(self, key, config):
        """상세 화면에서 누른 키를 타이머(t, r)와 카운터(c, +, -, 0)에 반영한다."""
        if self.quit_asked:  # Ctrl+Q 뒤의 y 만 끝내고, 다른 키는 취소한다
            self.quit_asked = False
            self.notice = ""
            self.quit_requested = key.lower() in ("y", "ㅛ")
            return
        if self.help_open:  # 도움말은 Esc 로만 닫는다
            if key == ESC:
                self.help_open = False
            return
        if key == "\x11":  # Ctrl+Q
            self.quit_asked = True
            self.notice = t("quit.confirm")
            return
        now = time.time()
        default_seconds = timer_default_seconds(config)
        if self.input_mode:
            self.handle_input(key, config)
            return
        if key == BS:  # Ctrl+H 는 Backspace 와 같은 글자(\x08)다. 입력 줄에서는 지우기로 쓰고, 그 밖에서는 도움말을 연다
            self.help_open = True
            return
        if key in TIMER_PRESETS:
            if self.timer_is_running(now):
                self.notice = t("exclusive.timer_running")
                return
            self.state.write_timer(timer_reset(TIMER_PRESETS[key]))
        elif key in ("t", "T", "ㅅ"):
            timer = self.state.read_timer(default_seconds)
            if timer["status"] != "running" and self.counter_is_running():
                self.notice = t("exclusive.counter_running")
                return
            if timer["status"] == "running":
                timer = timer_pause(timer, now)
            else:
                timer = timer_start(timer, now, default_seconds)
            self.state.write_timer(timer)
        elif key in ("r", "R", "ㄱ"):
            self.state.write_timer(timer_reset(default_seconds))
        elif key in ("c", "C", "ㅊ"):
            counter = self.state.read_counter_state()
            if counter["started_at"] is None and self.timer_is_running(now):
                self.notice = t("exclusive.timer_running")
                return
            self.state.write_counter_state(counter_toggle(counter, now))
        elif key in ("w", "W", "ㅈ"):
            self.input_mode = "world"
            self.input_text = ""
            self.notice = ""
        elif key in ("x", "X"):
            self.remove_last_zone()
        elif key in ("b", "B", "ㅠ"):
            self.change_box_style()
        elif key == "0":
            self.state.write_counter_state({"value": 0, "started_at": None})

    def draw(self, tokens):
        inner = PANEL_INNER
        if self.help_open:
            help_rows = [panel_row("  " + dim_keys(line)) for line in t("help.body").split("\n")]
            self.paint(["╭" + "─" * inner + "╮", panel_row(center(t("help.title"), inner - 1)),
                        "├" + "─" * inner + "┤", *help_rows, "╰" + "─" * inner + "╯"])
            return
        world_rows = [panel_row("🌐 " + pad_to(t("row.world"), 9) + self.world_lines[0])]
        world_rows += [panel_row(" " * 12 + line) for line in self.world_lines[1:]]
        status = {"idle": "ready"}.get(self.timer_status, self.timer_status)
        timer_state = t("status." + status)
        counter_state = t("status.counting") if self.state.read_counter_state()["started_at"] is not None else t("status.stopped")
        lines = [
            "╭" + "─" * inner + "╮",
            panel_row(center("🐺  herdr-timekit  🌕", inner - 1)),
            "├" + "─" * inner + "┤",
            panel_row("🕒 " + t("section.time")),
            panel_row("  " + pad_to(t("row.now"), 10) + tokens["tk_now"]),
            *world_rows,
            "├" + "─" * inner + "┤",
            panel_row("⏳ " + t("section.timer")),
            panel_row("  " + pad_to(t("row.value"), 10) + pad_to(tokens["tk_timer"], 16) + timer_state),
            panel_row("  " + pad_to(t("row.progress"), 10) + self.timer_progress),
            "├" + "─" * inner + "┤",
            panel_row("🔢 " + t("section.counter")),
            panel_row("  " + pad_to(t("row.value"), 10) + pad_to(tokens["tk_counter"], 16) + counter_state),
            "├" + "─" * inner + "┤",
            panel_row("  " + dim_keys(t("keys.row1"))),
            panel_row("  " + dim_keys(t("keys.row2"))),
            panel_row("  " + dim_keys(t("keys.row3"))),
            panel_row("  " + dim_keys(t("keys.row4"))),
            "╰" + "─" * inner + "╯",
        ]
        if self.mark:
            name = self.mark["name"] if i18n.language() == "ko" else self.mark.get("name_en", self.mark["name"])
            lines.append(f"  {t('holiday.label')}  {self.mark['emoji']} {name}")
        if self.input_mode:
            lines.append(f"  {t('world.prompt', value=self.input_text)}_")
        if self.notice:
            lines.append(f"  {self.notice}")
        if self.config_error:
            lines += ["", f"  {t('config.error')}: {self.config_error}"]
        self.paint(lines)

    def paint(self, lines):
        # 같은 자리에 덮어쓴다. 화면을 지우면 터미널 스크롤백에 이전 프레임이 쌓인다.
        painted = "\n".join(line + "\x1b[K" for line in lines)
        sys.stdout.write("\x1b[H" + painted + "\x1b[J")
        sys.stdout.flush()

    def run(self):
        sys.stdout.write("\033[?25l")  # 커서 숨김
        self.state.remove("starting")
        restore_terminal = enter_key_mode()
        tick = 0
        try:
            while (self.state.read("stop") is None and self.socket_failures < MAX_SOCKET_FAILURES
                   and not self.quit_requested):
                self.state.touch_heartbeat()
                now = time.time()
                config = self.settings()
                tokens = self.tokens(now, config)
                if tick % LAYOUT_EVERY_TICKS == 0 or self.agent_state() != self.registered_state:
                    self.register_agent()
                self.hide_foreign_sidebars(now)
                self.report(tokens)
                self.draw(tokens)
                tick += 1
                deadline = now + TICK_SECONDS
                while time.time() < deadline:
                    key = read_key()
                    if key:
                        self.handle_key(key, config)
                        self.draw(self.tokens(time.time(), config))
                        if self.quit_requested:
                            break
                    else:
                        time.sleep(0.1)
        finally:
            restore_terminal()
            sys.stdout.write("\033[?25h")
            herdr_api.try_request("pane.release_agent", {"pane_id": self.pane_id, "source": SOURCE, "agent": AGENT_ID})
            self.state.remove("heartbeat")
            self.state.remove("stop")
        return 0


def enter_key_mode():
    """키를 한 글자씩 바로 받을 수 있게 터미널을 바꾸고, 원래대로 돌리는 함수를 돌려준다."""
    if herdr_api.IS_WINDOWS:
        return lambda: None
    try:
        import termios
        import tty
        fd = sys.stdin.fileno()
        saved = termios.tcgetattr(fd)
        tty.setcbreak(fd)
        attrs = termios.tcgetattr(fd)
        attrs[0] &= ~termios.IXON  # Ctrl+Q 가 터미널 흐름 제어(XON)로 먹히지 않게 끈다
        attrs[3] &= ~termios.ISIG  # Ctrl+C 는 종료 신호가 아니라 키(\x03)로 받아 무시한다. 종료는 Ctrl+Q 뿐
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
    except (OSError, ValueError, ImportError):
        return lambda: None
    return lambda: termios.tcsetattr(fd, termios.TCSADRAIN, saved)


def read_key():
    """기다리지 않고 눌린 키 한 글자를 돌려준다. 없으면 빈 문자열이다."""
    if herdr_api.IS_WINDOWS:
        import msvcrt
        return msvcrt.getwch() if msvcrt.kbhit() else ""
    try:
        ready, _, _ = select.select([sys.stdin], [], [], 0)
        return os.read(sys.stdin.fileno(), 1).decode("utf-8", "ignore") if ready else ""
    except (OSError, ValueError):
        return ""


_zone_index_cache = None  # (소문자 시간대 이름 → 이름, 도시 이름 → 이름). 처음 찾을 때 한 번만 만든다.


def _zone_index():
    """시간대 목록은 실행 중에 바뀌지 않으므로 정렬과 사전 만들기를 처음 한 번만 한다."""
    global _zone_index_cache
    if _zone_index_cache is None:
        zones = sorted(zoneinfo.available_timezones())
        by_name = {zone.lower(): zone for zone in zones}
        by_city = {}
        for zone in zones:  # 같은 도시 이름이 여럿이면 정렬 순서에서 먼저 나온 것 (기존과 같다)
            if "/" in zone:
                by_city.setdefault(zone.split("/")[-1].lower(), zone)
        _zone_index_cache = (by_name, by_city)
    return _zone_index_cache


def resolve_zone(name):
    """도시 이름(Seoul, new york)이나 시간대 이름(asia/seoul)을 IANA 시간대 이름으로 바꾼다. 대소문자는 구분하지 않는다. 찾지 못하면 None."""
    key = name.strip().replace(" ", "_").lower()
    if not key:
        return None
    by_name, by_city = _zone_index()
    if key in by_name:
        return by_name[key]
    return by_city.get(key)


def save_config(config_dir, config):
    """임시 파일에 쓰고 바꿔 끼운다. 쓰는 도중 멈춰도 config.json 은 예전 내용이 그대로 남는다."""
    os.makedirs(config_dir, exist_ok=True)
    target = os.path.join(config_dir, "config.json")
    temp = f"{target}.{os.getpid()}.tmp"  # 프로세스마다 다른 이름이라 두 명령이 임시 파일을 서로 덮지 않는다
    try:
        with open(temp, "w", encoding="utf-8") as file:
            json.dump(config, file, ensure_ascii=False, indent=2)
            file.write("\n")
        os.replace(temp, target)
    except BaseException:
        try:
            os.remove(temp)
        except OSError:
            pass
        raise


def update_config(config_dir, change):
    """저장 직전에 config.json 을 다시 읽고, change(config) 가 이번에 바꾸는 키만 고쳐서 저장한다.
    change 가 False 를 돌려주면 저장하지 않고 False 를 돌려준다. 저장했으면 True.
    다른 키는 다시 읽은 최신 값을 그대로 둔다 (오래된 복사본을 통째로 쓰지 않는다)."""
    config = load_config(config_dir)
    if change(config) is False:
        return False
    save_config(config_dir, config)
    return True


def cmd_world(args):
    """세계 시간 목록(config.json 의 timezones)을 추가, 삭제, 비우기, 보기를 한다."""
    try:
        config = load_config(args.config)
    except ValueError as error:
        print(f"timekit: {error}", file=sys.stderr)
        return 1
    if args.action == "list":
        zones = list(config.get("timezones", []))
        print("\n".join(zones) if zones else t("cli.none"))
        return 0
    if args.action != "clear" and not args.value:
        print(t("cli.error", message=t("cli.world_needs_zone", action=args.action)), file=sys.stderr)
        return 1
    if args.action == "add":
        resolved = resolve_zone(args.value)
        if resolved is None:
            print(t("cli.error", message=t("cli.unknown_zone", zone=args.value)), file=sys.stderr)
            return 1
        args.value = resolved

    outcome = {}

    def apply(current):
        # 저장 직전에 다시 읽은 목록을 고친다. 이 명령이 바꾸는 timezones 만 쓴다.
        zones = list(current.get("timezones", []))
        if args.action == "clear":
            zones = []
        elif args.action == "add":
            if args.value in zones:
                outcome["already"] = True
                return False
            zones.append(args.value)
        else:
            if args.value not in zones:
                outcome["missing"] = True
                return False
            zones.remove(args.value)
        current["timezones"] = zones
        outcome["zones"] = zones

    try:
        update_config(args.config, apply)
    except ValueError as error:
        print(f"timekit: {error}", file=sys.stderr)
        return 1
    if outcome.get("missing"):
        print(t("cli.error", message=t("cli.not_in_list", zone=args.value)), file=sys.stderr)
        return 1
    if outcome.get("already"):
        print(t("cli.error", message=t("cli.already", zone=args.value)))
        return 0
    zones = outcome["zones"]
    print("\n".join(zones) if zones else t("cli.none"))
    return 0


def cmd_world_times(args):
    """세계 시간마다 한 줄씩 낸다: 시간대 이름, 도시 이름, 현재 시각(HH:MM), 탭으로 나눈다. 잘못된 설정이면 실패한다."""
    try:
        config = load_config(args.config)
    except ValueError as error:
        print(f"timekit: {error}", file=sys.stderr)
        return 1
    now = datetime.now()
    for name in config.get("timezones", []):
        city = name.split("/")[-1].replace("_", " ")
        try:
            clock = now.astimezone(ZoneInfo(name)).strftime("%H:%M")
        except (ZoneInfoNotFoundError, ValueError, TypeError):
            clock = "??"
        print(f"{name}	{city}	{clock}")
    return 0


def cmd_host(args):
    return Host(args).run()


def cmd_help(args):
    """도움말 창 내용: 첫 줄은 제목, 다음 줄부터 본문. GUI 창이 이 출력을 읽어 같은 문구를 보여 준다."""
    print(t("help.title"))
    print(t("help.body"))
    return 0


# ---------------------------------------------------------------- main


def main(argv=None):
    parser = argparse.ArgumentParser(prog=PLUGIN_ID)
    parser.add_argument("command", choices=[
        "ensure", "stop", "host", "counter-toggle", "counter-reset",
        "timer-start", "timer-pause", "timer-reset",
        "world-add", "world-remove", "world-clear", "world-list", "world-times", "help",
    ])
    parser.add_argument("value", nargs="?", help="time zone name, e.g. Asia/Seoul (world-add, world-remove)")
    parser.add_argument("--state", default=default_state_dir())
    parser.add_argument("--config", default=default_config_dir())
    parser.add_argument("--pane", default=os.environ.get("HERDR_PANE_ID"))
    args = parser.parse_args(argv)
    os.environ.setdefault("HERDR_PLUGIN_CONFIG_DIR", args.config)
    i18n.set_language(i18n.detect())
    args.action = args.command.split("-", 1)[1] if "-" in args.command else None
    commands = {
        "ensure": cmd_ensure,
        "stop": cmd_stop,
        "host": cmd_host,
        "counter-toggle": cmd_counter,
        "counter-reset": cmd_counter,
        "timer-start": cmd_timer,
        "timer-pause": cmd_timer,
        "timer-reset": cmd_timer,
        "world-add": cmd_world,
        "world-remove": cmd_world,
        "world-clear": cmd_world,
        "world-list": cmd_world,
        "world-times": cmd_world_times,
        "help": cmd_help,
    }
    try:
        return commands[args.command](args)
    except herdr_api.HerdrError as error:
        print(f"timekit: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
