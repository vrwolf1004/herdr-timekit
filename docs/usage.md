# Usage

[**English**](usage.md) | [한국어](usage.ko.md)

## 1. Install

```sh
herdr plugin install vrwolf1004/herdr-timekit
```

See the README for the requirements.

## 2. Sidebar setup

herdr only draws custom tokens that appear in your sidebar layout. Add the timekit rows to `[ui.sidebar.agents]` in herdr's `config.toml`, then run `herdr server reload-config`:

```toml
[ui.sidebar.agents]
rows = [
  # ...your other rows...
  [{ token = "$tk_box1", fg = "#8b949e" }],
  [{ token = "$tk_box2", fg = "#d2a8ff" }],
  [{ token = "$tk_box3", fg = "#e6edf3", bold = true }],
  [{ token = "$tk_box4", fg = "#7ee787" }],
  [{ token = "$tk_box5", fg = "#d2a8ff" }],
  [{ token = "$tk_box6", fg = "#8b949e" }],
]
```

herdr allows at most 16 sidebar rows in total, so keep the count within that limit.

## Detail panel keys

Click the timekit pane to focus it, then press:

| Key | Timer | Counter | World clocks |
|-----|-------|---------|--------------|
| `t` | start / pause | | |
| `1`–`6` | preset: 10s, 30s, 1m, 20m, 30m, 1h (stopped timer only) | | |
| `r` | reset timer | | |
| `c` | | start / pause (counts up once per second) | |
| `0` | | reset to 0 | |
| `w` | | | add a time zone (type the name, Enter to add, Esc to cancel) |
| `x` | | | remove the last time zone |
| `b` | | | change the clock design (cycles through the box styles, saved to `box_style`) |

`Ctrl+H` opens the key help and `Esc` closes it. `Ctrl+Q` asks to quit and `y` quits; `Ctrl+C` does nothing.

Korean keyboard input also works: `ㅅ` for `t`, `ㄱ` for `r`, `ㅈ` for `w`, `ㅊ` for `c`.

The counter display updates from the current tick: while running, its value advances once per second in both the sidebar token and the clock box. Pausing preserves the current value.

## World clocks

Add time zones from the panel with `w`, or from the command line:

```sh
# Windows
python -X utf8 src/extend/timekit.py world-add Seoul
# Linux / macOS
python3 -X utf8 src/extend/timekit.py world-add Seoul
# Windows
python -X utf8 src/extend/timekit.py world-remove Asia/Seoul
# Linux / macOS
python3 -X utf8 src/extend/timekit.py world-remove Asia/Seoul
# Windows
python -X utf8 src/extend/timekit.py world-list
# Linux / macOS
python3 -X utf8 src/extend/timekit.py world-list
# Windows
python -X utf8 src/extend/timekit.py world-clear
# Linux / macOS
python3 -X utf8 src/extend/timekit.py world-clear
```

Enter a city name such as `Seoul` or `New York`, or an IANA time zone name such as `America/New_York`. City names are matched against the IANA list. Letter case does not matter (`seoul`, `Seoul`, and `SEOUL` all work). On Windows, install `tzdata` for world clocks to work.

## Commands

Run from the plugin folder:

```sh
# Windows
python -X utf8 src/extend/timekit.py <command>
# Linux / macOS
python3 -X utf8 src/extend/timekit.py <command>
```

| Command | What it does |
|---------|--------------|
| `ensure` | Start the timekit block if it is not running |
| `stop` | Stop the block |
| `counter-reset` | Reset the counter to 0 |
| `timer-start` / `timer-pause` / `timer-reset` | Control the timer |
| `world-add <zone>` | Add a time zone |
| `world-remove <zone>` | Remove a time zone |
| `world-clear` | Remove all time zones |
| `world-list` | List the time zones |

`world-clear` and `world-list` are also herdr actions. Adding and removing need a name, so they are command-line only (and available in the panel with `w` and `x`).

## App window

The window is the `herdr-app` mod. Open it with option 2 of `scripts/open-plugin.bat`, or run `herdr-app do mod.open --name herdr-timekit`.

- `Ctrl+H` opens the key help. `Esc` closes the help and nothing else.
- `Ctrl+Q` asks "Close this window?". `Enter` closes the window and `Esc` keeps it open. The `✕` button in the header asks the same question.
- `Esc` closes only an open dialog or list. It never closes the window by itself.

## Platform differences

Commands follow `herdr-plugin.toml`: Windows uses `python`, Linux and macOS use `python3`. "Checked" means unit tests or a run on Windows; "code" means read from the source, not run; "not run" means not checked on that system.

| Item | Windows | Linux / macOS |
|---|---|---|
| Quit (`Ctrl+Q`, then `y`) | Checked by unit tests. | `enter_key_mode` turns off XON and ISIG in terminal mode, and `Ctrl+Q` works (code). Not run. |
| Ctrl+C | Read as `` and ignored (unit tests). | ISIG is off, so Ctrl+C arrives as `` and is ignored (code). Not run. |
| Ctrl+H (help) | Opens help when the input line is not active. The Backspace key also sends `` on Windows, so Backspace outside the input line also opens help (code, msvcrt behaviour). Not run. | Ctrl+H sends ``, while the Backspace key usually sends ``, so the two keys differ (code). Not verified. |
| Esc | Closes help, cancels the zone input, otherwise does nothing (unit tests). | Same key handling (code). Not run. |
| herdr window (GUI) | `Ctrl+H` opens help, `Esc` closes help, `Ctrl+Q` and ✕ ask before closing the window (code). | Ctrl stays Ctrl on macOS, because the platform modifier is `cmd` (gpui-kit, code). Not run on macOS. |

## Language

The panel, box labels, and messages follow the language setting. See [Configuration: Language](configuration.md#language).

## Documentation

- [Usage (한국어)](usage.ko.md)
- [Configuration](configuration.md): every `config.json` key
- [Troubleshooting](troubleshooting.md): common problems and checks
- [Development](development.md): project layout and how to add things
- [TODO](todo.md): improvement list (Korean)
