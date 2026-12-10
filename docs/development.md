# Development

## Layout

```
herdr-timekit/
├── README.md, README.ko.md     short overview (English, Korean)
├── herdr-plugin.toml           herdr manifest: startup, events, actions
├── holidays.json               public holidays (date, name, name_en, emoji)
├── docs/
│   ├── usage.md, usage.ko.md   keys, sidebar setup, commands
│   ├── configuration.md        every config.json key
│   ├── development.md          this file
│   └── todo.md                 improvement list
└── src/
    ├── core/                   pure logic, no screen, OS or herdr: clock, text layout, holidays, translation lookup
    ├── extend/                 screen, keys, system time, files, network, herdr: timekit.py (entry point), i18n.py,
    │                           holiday_source.py, grid_path.py, intro.py (this plugin's own dock intro)
    └── locales/<language>.json translated strings (en, ko, ru, fr, es, de, ja)
```

## Running locally

```sh
# Windows
python -X utf8 src/extend/timekit.py --help
# Linux / macOS
python3 -X utf8 src/extend/timekit.py --help
# Windows
python -X utf8 src/extend/timekit.py world-list
# Linux / macOS
python3 -X utf8 src/extend/timekit.py world-list
```

The host runs inside herdr's timekit pane. To restart it after a code change:

```sh
# Windows
python -X utf8 src/extend/timekit.py stop
# Linux / macOS
python3 -X utf8 src/extend/timekit.py stop
# Windows
python -X utf8 src/extend/timekit.py ensure
# Linux / macOS
python3 -X utf8 src/extend/timekit.py ensure
```

## Adding a command

1. Add the name to `choices` in `main()` in `src/extend/timekit.py`, and map it to a function in `commands`.
2. Implement the function. Use `t("key")` for every user-facing message.
3. If herdr should run it, add an action in `herdr-plugin.toml`, one entry for Windows (`python`, id ending in `-windows`) and one for Linux/macOS (`python3`). herdr requires unique action ids and cannot pass arguments to actions.
4. Document it in `docs/usage.md` and `docs/usage.ko.md`.

## Adding or changing a string

Every language file in `src/locales/` must have the same keys. Add the key to all seven files, then use it with `t("key")`. Keep panel labels short: the panel is 48 columns wide, and Japanese and Korean characters take two columns.

## Adding a clock box style

Add an entry to `BOX_STYLES` in `src/extend/timekit.py` with `corners` (top-left, top-right, bottom-left, bottom-right), `edge`, `side`, and `ornament`. Then document it in `docs/configuration.md`. The style is selectable from the panel with `b`.

## Holidays

Public holidays are fetched in five-year windows from Nager.Date and cached in the plugin state directory. The cache records the first year; it is refreshed if the country changes or the current year is four years after that start year (the fifth year represented in the cache). A failed fetch leaves the previous cache in place and is logged to `host.log` in the state directory. The bundled `holidays.json` supplements the fetched calendar for Korea; matching bundled dates take precedence. Edit bundled entries with `date` (`YYYY-MM-DD`), `name` (Korean), `name_en` (English), and `emoji`. See [Configuration](configuration.md#holiday-theme) for country selection and fallback behavior.

The host calculates the counter's displayed value from the current tick before rendering the sidebar tokens and clock box. When running, it advances once per second; the clock box shows that same tick's value.

## Conventions

- Use the Python standard library only, unless a dependency is clearly needed (currently `tzdata` on Windows).
- Run Python with `-X utf8` so output encoding is the same on every platform.
- Keep the panel within 48 columns, and check line widths with `display_width()` after changing layout.
- Report errors on stderr and return exit code 1 from commands.
