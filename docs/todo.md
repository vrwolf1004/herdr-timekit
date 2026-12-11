# 개선 사항 (TODO)

## 소스 분석

- [x] **카운터 토큰 계산 순서 수정** (카운터 상태를 박스를 그리기 전에 읽는다. `CounterOnBoxTest`)
  - `Host.tokens()`가 최신 카운터 상태를 반영하기 전에 표시 문자열을 만들면 값이 한 host tick 늦게 보일 수 있다. 상태를 먼저 갱신하고 경계값 테스트를 추가한다.
- [x] **상태 파일 원자적 기록** (임시 파일 후 교체. 실패해도 예전 값이 남는다. `StateWriteTest`. radio·simple-git 의 같은 함수도 같이 고침)
  - timer/counter JSON을 직접 덮어쓰므로 쓰기 도중 중단되면 손상될 수 있다. 임시 파일 교체 방식과 중단·동시 읽기 테스트를 추가한다.
- [x] **휴일 데이터 항목 검증** (날짜는 실제 있는 YYYY-MM-DD, emoji·name 은 문자열이어야 함. 잘못된 항목은 건너뛰고 stderr 에 이유를 남김. `HolidayTest`)
  - 날짜 및 표시 필드 형식이 잘못된 항목은 후속 렌더링에서 실패할 수 있다. 로딩 시 형식을 검증하고 잘못된 항목에 대한 경고 및 테스트를 추가한다.

## 결정 필요 (2026-12-11)

- [x] **holiday_country 고정 시 언어 동작**: 결정(2026-12-11): 현재 규칙을 유지한다. 표시 언어의 나라와 휴일 나라가 다르면 영어 이름을 쓴다 (`src/core/holidays.py` 의 `holiday_label`, `src/extend/timekit.py` 의 휴일 표시 줄). 근거: `tests/test_holiday_label.py` 의 `test_english_when_language_country_differs`, `test_missing_country_uses_english`.
  - 현재 근거: `tests/test_holiday_label.py` 의 `test_english_when_language_country_differs`, `test_missing_country_uses_english`.
  - 확인 방법: `config.json` 에 `holiday_country` 를 `US` 로 두고 `lang` 을 `ko` 로 바꾼 뒤 휴일 줄이 영어로 나오는지 본다.

## 동작 확인

- [ ] 상세 패널에서 실제 키 입력 확인: `t`, `r`, `c`, `+`, `-`, `0`, `w`, `x`
- [ ] 한글 입력 키 확인: `ㅅ`, `ㄱ`, `ㅈ`, `ㅊ`
- [ ] `w` 입력줄에서 Enter, Esc, Backspace가 기대대로 동작하는지 확인
- [ ] 사이드바 박스 모양 확인 (테두리 맞춤, 이모지 폭, 글꼴에 따른 차이)
- [ ] 상세 패널 줄 맞춤 확인 (특히 이모지가 들어간 줄)

## 사이드바

- [ ] 카운터를 사이드바 행으로 표시 (현재 14행, 제한 16행)
- [ ] 세계 시간을 사이드바에도 표시 (행 수 제한 확인 필요)
- [ ] 사이드바 줄 수 제한(16)을 넘지 않는지 검사하는 방법 정리

## 휴일

- [ ] 공개 API 는 추석 대체공휴일을 주지 않는다. 대체공휴일은 별도 확인 후 보충할지 정한다.
- [ ] 이모지는 이름 키워드 표(`EMOJI_RULES`)로 정한다. 키워드를 더 추가할지 정한다.
- [ ] 외부 접속 정책: 휴일 갱신에만 인터넷을 쓴다. `holiday_country` 설정을 docs 에 적는다 (Copilot).

- [x] 2027년 이후 휴일 추가 — 공개 API(Nager.Date)에서 5년치를 받고, 5년째에 다시 5년치를 받는다 (`src/holiday_source.py`, `tests/test_holiday_source.py`). 실패하면 예전 캐시를 쓴다.
- [ ] 추석 토요일(9/26) 대체공휴일 여부 공식 공지로 확인
- [ ] 근로자의 날(5/1), 제헌절(7/17), 지방선거일(6/3) 포함 여부 결정
- [ ] 설날 이모지 확정 (현재 🧧)
- [ ] 휴일 이름을 7개 언어로 번역 — 코드는 적용됨: 표시 언어의 나라(`COUNTRY_BY_LANGUAGE`)와 휴일 나라가 같으면 현지 이름, 아니면 영어 (`holiday_label`, `src/core/holidays.py`; 테스트 `tests/test_holiday_label.py` 7개). 현지 이름이 없으면 영어.
  - 남은 확인: 일본어·러시아어 화면에서 현지 이름이 줄에 맞게 나오는지 실제 화면으로 본다. 규칙 결정은 위 "결정 필요" 절.

## 다국어

- [ ] 명령줄 오류 메시지 외에 빠진 문구가 있는지 점검
- [x] 번역 키와 자리표시(`{zone}` 등)가 언어마다 같은지 검사하는 테스트 추가 (`LocaleKeysTest`, `PlaceholderTest`)

## 테스트

- [x] `tests/` 폴더 추가 (`tests/test_timekit.py` 14개)
- [x] 타이머 계산(시작, 일시정지, 만료) 단위 테스트 (`TimerTest`)
- [x] 카운터 계산(시작, 증감, 초기화) 단위 테스트 (`CounterTest`)
- [x] 박스와 패널 줄 폭이 맞는지 테스트 (`BoxWidthTest`, 박스 줄 폭 확인. 상세 패널은 아직 미확인)

## 문서

- [ ] `docs/configuration.md`와 `docs/usage.md`의 `box_style`, `now_style`, 키 목록을 최신 코드와 맞춤
- [ ] `docs/configuration.md`의 한국어 버전 추가 (현재 영문)
- [ ] `docs/development.md`에 `holidays.json` 갱신 방법 추가
- [ ] `herdr-plugin.toml`의 Python 버전 주석과 실제 요구 사항(3.9 이상) 맞춤

## 정리

- [ ] herdr `config.toml` 백업 파일(`config.toml.bak-timekit-*`) 정리 여부 결정
- [x] `src/__pycache__`가 `.gitignore`로 제외되는지 확인 (`git check-ignore`로 확인)

## 실행 확인에서 찾은 개선점 (2026-10-21)

- [x] **ensure 가 heartbeat 만 보고 일찍 끝남** (pane 존재 확인 추가. `PaneAliveTest`) (`cmd_ensure`): radio 와 같은 문제다. pane 존재 확인을 추가한다.
- [x] **휴일 갱신 실패가 조용함** (실패하면 `host.log` 에 한 줄 남긴다. `FailureLogTest`): `holiday_source` 가 실패하면 예전 캐시만 쓰고 기록이 없다. host.log 에 한 줄 남긴다.
- [ ] **연도 전환 확인 필요**: 5년째 갱신은 가짜 시계 테스트만 했다. 실제 연도가 바뀔 때 동작하는지 확인한다.
- [ ] **2x2 배치 함수 중복 (현재 상태 정리, 동작 변경 없음)**
  - 중복 위치: `ensure_intro` (`src/extend/timekit.py:318`), `keep_at_bottom` (`timekit.py:347`), `is_sidebar` (`timekit.py:314`).
  - `grid_split` 은 복사본이 아니다. `dock.grid_split` 을 호출한다 (`timekit.py:330`, 원본 `herdr-dock-grid/src/dockgrid_core/dock_layout.py:420`). 로컬 복사본이 있는 것은 stockpulse 뿐이다 (`herdr-stockpulse/src/extend/stockpulse.py:113`).
  - 원본과 다른 점:
    - `ensure_intro` 는 sidebar 를 거르고 (`timekit.py:321`), 원본 `dock_layout` 과 같은 규칙이다.
    - `keep_at_bottom` 은 bool 을 반환하고 실패를 던진다 (`timekit.py:347-355`). simple-git 은 실패를 무시하고 (`herdr-simple-git/src/extend/dock.py:385`), radio 는 bool 이 없다 (`herdr-radio/src/extend/radio.py:555`).
    - sidebar 판별은 `SIDEBAR_TOKEN_PREFIX` 상수를 쓴다 (`timekit.py:70`). simple-git 은 문자열을 직접 쓴다 (`dock.py:343`).
  - 공용화 시 주의점:
    - `dock_layout.grid_split` 의 `--no-focus` 누락 (`dock_layout.py:439`). stockpulse 만 `--no-focus` 를 쓴다 (`stockpulse.py:133`). 공용화 전에 포커스 동작을 정한다.
    - `keep_at_bottom` 의 반환값과 예외 처리 방식을 맞추면 호출부(`timekit.py:571`)의 동작을 확인한다.
  - 근거 확인일: 2026-12-11. 실행 확인은 하지 않았다.
