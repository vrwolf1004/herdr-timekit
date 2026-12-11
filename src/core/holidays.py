"""휴일 계산의 순수 부분: 휴일 항목 확인, 날짜 맞추기, 이모지 고르기, 캐시를 새로 받을지 판단. 받는 일은 extend/holiday_source.py 가 맡는다."""

from datetime import datetime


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


def holiday_mark(moment, config, holidays):
    """오늘이 휴일이면 그 항목을, 아니면 None 을 돌려준다. holiday_theme 을 false 로 두면 항상 None."""
    if not config.get("holiday_theme", True):
        return None
    return holidays.get(moment.strftime("%Y-%m-%d"))


COUNTRY_BY_LANGUAGE = {"ko": "KR", "ja": "JP", "ru": "RU", "fr": "FR", "de": "DE", "es": "ES", "en": "US"}


DEFAULT_COUNTRY = "US"


DEFAULT_EMOJI = "🎉"


# 이름에 이 낱말이 있으면 이모지를 쓴다. 번들 holidays.json 의 항목이 있으면 그쪽 이모지가 우선한다.
EMOJI_RULES = [
    ("Lunar New Year", "🧧"), ("설날", "🧧"),
    ("Chuseok", "🌕"), ("추석", "🌕"),
    ("Christmas", "🎄"), ("크리스마스", "🎄"),
]


WINDOW_YEARS = 5


REFRESH_AFTER_YEARS = 4  # 시작 연도 + 4 = 5년째에 다시 받는다


def country_for_language(language):
    return COUNTRY_BY_LANGUAGE.get(language, DEFAULT_COUNTRY)


def holiday_label(entry, language, country):
    """화면에 쓸 휴일 이름. 표시 언어의 나라 휴일이면 현지 이름, 아니면 영어 이름이다. 현지 이름이 없으면 영어로 대체한다."""
    local = entry.get("name") or ""
    if local and COUNTRY_BY_LANGUAGE.get(language) == country:
        return local
    return entry.get("name_en") or local


def emoji_for(name_en, name_local):
    for keyword, emoji in EMOJI_RULES:
        if keyword in name_en or keyword in name_local:
            return emoji
    return DEFAULT_EMOJI


def parse_year(payload):
    """API 응답(목록)을 날짜 → 항목 사전으로 바꾼다. 날짜가 없는 항목은 건너뛴다."""
    entries = {}
    for item in payload:
        if not isinstance(item, dict) or not isinstance(item.get("date"), str):
            continue
        name_en = item.get("name") or item.get("localName") or ""
        name_local = item.get("localName") or name_en  # 현지 이름이 없으면 영어 이름 (holiday_label 이 이 값을 쓴다)
        entries[item["date"]] = {
            "date": item["date"],
            "emoji": emoji_for(name_en, name_local),
            "name": name_local,
            "name_en": name_en,
        }
    return entries


def needs_refresh(cache, country, now_year):
    if not isinstance(cache, dict) or cache.get("country") != country:
        return True
    start = cache.get("start")
    if not isinstance(start, int):
        return True
    return now_year < start or now_year - start >= REFRESH_AFTER_YEARS


def refresh(country, now_year, fetch):
    """now_year 부터 WINDOW_YEARS 년치를 받는다. 한 해라도 못 받으면 None (예전 캐시를 유지하기 위해)."""
    entries = {}
    for year in range(now_year, now_year + WINDOW_YEARS):
        got = fetch(year, country)
        if got is None:
            return None
        entries.update(got)
    return {"country": country, "start": now_year, "entries": entries}
