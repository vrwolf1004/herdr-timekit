"""공휴일을 Nager.Date 공개 API 에서 받아 캐시한다.

- 받는 방식: 시작 연도부터 5년치를 받는다. 시작 연도로부터 5년째(인덱스 4)가 되면 현재 연도부터 다시 5년치를 받는다.
- 캐시: 상태 폴더의 holidays-cache.json (국가, 시작 연도, 날짜별 항목).
- 실패하면 예전 캐시를 그대로 쓴다. 캐시도 없으면 번들 holidays.json 만 쓴다.
- 이름: localName 은 name 으로, 영어 name 은 name_en 으로 저장한다 (timekit 의 표시 규칙과 같다).
"""

import json
import os
import urllib.request

from core import holidays as core_holidays
from core.holidays import (  # noqa: F401  (hs.<이름> 으로 쓰는 것을 다시 내보낸다)
    COUNTRY_BY_LANGUAGE,
    DEFAULT_COUNTRY,
    DEFAULT_EMOJI,
    EMOJI_RULES,
    WINDOW_YEARS,
    REFRESH_AFTER_YEARS,
    country_for_language,
    emoji_for,
    parse_year,
    needs_refresh,
)

API = "https://date.nager.at/api/v3/PublicHolidays/{year}/{country}"
TIMEOUT_SECONDS = 10
CACHE_FILE = "holidays-cache.json"


def fetch_year(year, country, opener=urllib.request.urlopen):
    """한 해의 휴일. 받지 못하면 None."""
    try:
        with opener(API.format(year=year, country=country), timeout=TIMEOUT_SECONDS) as response:
            payload = json.load(response)
        return parse_year(payload) if isinstance(payload, list) else None
    except (OSError, ValueError):
        return None


def refresh(country, now_year, fetch=fetch_year):
    return core_holidays.refresh(country, now_year, fetch)


def load_cache(path):
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def save_cache(path, data):
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False)
    os.replace(temp, path)


def holidays_for(state_dir, country, now_year, bundled=None, fetch=fetch_year, log=None):
    """화면에 쓸 휴일 사전. 필요하면 캐시를 새로 받고, 번들 항목(KR 만)을 우선해 합친다.
    받지 못하면 log(메시지) 를 부른다 (예전 캐시나 번들 목록을 대신 쓴다)."""
    path = os.path.join(state_dir, CACHE_FILE)
    cache = load_cache(path)
    if needs_refresh(cache, country, now_year):
        fresh = refresh(country, now_year, fetch)
        if fresh is None and log is not None:
            log(f"holidays: {country} {now_year} refresh failed; using the previous list")
        if fresh is not None:
            try:
                save_cache(path, fresh)
            except OSError:
                pass  # 저장하지 못해도 이번 실행에서는 받은 값을 쓴다
            cache = fresh
    entries = dict(cache.get("entries", {})) if isinstance(cache, dict) else {}
    if bundled and country == "KR":
        entries.update(bundled)
    return entries
