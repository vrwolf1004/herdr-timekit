"""시간, 타이머, 카운터 계산의 순수 부분. 현재 시각은 인자로 받는다 (시스템 시계를 직접 읽지 않는다)."""

PROGRESS_WIDTH = 16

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


def timer_default_seconds(config):
    value = config.get("default_timer_seconds", DEFAULT_TIMER_SECONDS)
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return DEFAULT_TIMER_SECONDS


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


TIMER_STATUS_TEXT = {"idle": "ready", "running": "running", "paused": "paused", "done": "done"}
