# herdr-timekit (herdr-app mod)

![herdr-timekit](preview.png)

Open the palette and run `herdr-timekit: open` to open the Timekit window: the local clock and date, plus the counter, timer and world-clock controls. The buttons run `src/extend/timekit.py`, the same commands the plugin's actions use.

## What you see

A draggable window, 360 px wide and 420 px high.

- **Header**: a blue logo tile with the mod icon, the title "Timekit", a green status dot, and a ✕ button.
- **Tabs**: four icon tabs in a row, `clock`, `timer`, `counter`, `world`. The selected tab has a blue fill.
- **Clock**: the local time (`hh:mm:ss`) and the date, refreshed every second.
- **Timer**: the timer value and a Start button.
- **Counter**: the counter value and a Start/Stop button.
- **World**: the saved city list, a × to remove a city, an "Auto refresh" checkbox, and a line to add a city.
- **Status line**: the last command's result, at the bottom of the window.
- **Help panel**: opened with `Ctrl+H`, over the window.

## How it behaves

- **Clock**: runs in the mod; no command is run for it.
- **Counter and timer**: read `counter.json` and `timer.json` from the plugin state folder, `%LOCALAPPDATA%\herdr\plugins\herdr-timekit\`, and worked out from their timestamps. A missing or broken file keeps the default value.
- **Buttons**: each runs `python -X utf8 src/extend/timekit.py <command>`. The status line shows `<label>…`, then `<label> done`, or `error: <first line>`.
- **World tab**: selecting it runs `world-times`. Adding, removing or clearing a city runs the command and then reads the list again.
- **Auto refresh**: when checked and the World tab is open, the list is read again every 30 seconds.
- **Help**: `Ctrl+H` runs `timekit.py help` and shows its first line as the title and the rest as the lines. The same text is shown by the TUI.

## Keys

- **Ctrl+H**: opens the help panel.
- **Esc**: closes the help panel only. It does not close the window.
- **Ctrl+Q** or **✕**: asks `Close this window?`. Enter closes the window.

## Built from

- **mod.json**: `place: "none"`, `overlay: { kind: "window", key: "herdr-timekit", width: 360, height: 420 }`, one palette entry: title `herdr-timekit: open`, command `mod.open`, args `{ "name": "herdr-timekit" }`.
- **main.js** imports `View`, `div`, `svg` from `gpui-kit`; `v_flex`, `h_flex`, `Input`, `InputState` from `gpui-base`; `exec`, `readTextFile`, `theme`, `props`, `openOverlay`, `closeOverlay` from `herdr`; and `core.js`.
- **core.js**: pure text helpers (`clockText`, `dateText`, `counterText`, `timerText`, `parseWorldTimes`, `fmtSeconds`, `flagOf`). No herdr calls and no drawing.
- **Script path**: `const TK = "C:/work/app/herdr-timekit/src/extend/timekit.py"` in `main.js`. Change it if the plugin repo is cloned somewhere else.
- **Icons**: the four tab icons come from herdr-app's shared folder (`icons/lucide/clock.svg`, `timer.svg`, `hash.svg`, `globe.svg`). The header icon is `mods/herdr-timekit/icon.svg`. The `tab-*.svg` files in this folder are not used by `main.js`.
- **Shipped mods used**: `confirm` (the ✕ and Ctrl+Q close dialog).

## Install

herdr-app reads mods from `%USERPROFILE%\.config\herdr-app\mods\<name>\`. The installed folder must be a junction to this repo's `mods/herdr-timekit`, so edits land in the repo:

```powershell
New-Item -ItemType Junction -Path "$env:USERPROFILE\.config\herdr-app\mods\herdr-timekit" -Target "C:\work\app\herdr-timekit\mods\herdr-timekit"
```

If the folder already exists as a junction to an old path, remove the link with `[System.IO.Directory]::Delete($link, $false)`. This removes only the link. Do not use `Remove-Item -Recurse` on it.

## Watch out

- **The mod runs a program outside its folder**: `python` on `src/extend/timekit.py` in this repo. It writes the counter, timer and world list through that script, into the plugin state folder.
- **Windows paths**: the state folder lookup and the script path are Windows paths. Other systems are not checked (unverified).
- **Script path is fixed in `main.js`**: see Built from.

## Check

- `herdr-app check mods/herdr-timekit` (from the repo root) must print `check passed`.

## Done when

- `herdr-app check mods/herdr-timekit` passes.
- The palette item opens the window, the four tabs switch, and the clock changes every second.
- `Ctrl+H` opens the help panel, and `Esc` closes only that panel.
- `Ctrl+Q` and the ✕ button both ask `Close this window?`, and Enter closes the window.
