# Changelog

## 1.0.8
- Cooking log per day: every time the hob cooks (any program, Manual included), HobPilot records a session, also
  with the page closed. Two CSV files per day in `/share/hobpilot` (Samba: share → hobpilot): every reading (temperature,
  target, set and actual power, step, times, error code, events) and a summary of each session (duration, temperature
  minimum/maximum/average, average and maximum actual power, maximum set power, steps, how it ended). Listed by day in
  "Hob now" with download buttons. Kept for 365 days. The app now has write access to the `share` folder.
- Events in the log include commands sent by HobPilot (automatic or from the interface), to tell them apart from
  what the hob does by itself.
- Log: notifications no longer write a harmless "HTTP 400 … return_response" line before each message.

## 1.0.7
- Fix: the step type buttons no longer get cut off ("Fixed power" and "Hold temperature" were hidden and the
  move/delete buttons dropped to a new line). They now show as a 2×2 grid, or in one row when there is room.

## 1.0.6
- Fix: library. After saving a program, changing it and saving it under a new name replaced the program saved before.
  A different name now saves a new program; the same name updates the open one.

## 1.0.5
- Fix: a program with a single "Power until temperature" step now always stops when the temperature is reached,
  whatever step number the hob reports for single-step programs. Before, it could keep heating until the maximum time.

## 1.0.4
- "Hob now" charts: temperature and power on a shared time axis, 10 min / 30 min / 1 h / 3 h, step changes marked,
  hover or arrow-key readout of every value, statistics (minimum, maximum, current rate in °C/min, average actual power),
  a table view and CSV export. The history (up to 3 hours) is recorded in the background, also with the page closed,
  and kept across restarts.
- New readings: actual power (the hob's `fire-gears`, the level it really applies), set power, target temperature,
  time in the current step, and the "no pan on the hob" error.
- Raw data: while cooking, HobPilot saves two undocumented values (`runstatus`, `cookingdatatab`) whenever they change,
  to find out more about the coil mode, which the hob's specification does not describe. Downloadable from "Hob now".
- Fix: step numbers. The hob's specification says the `phase` property is 0 when not cooking, so the first step is 1.
  1.0.2 counted from 0, which made "Power to temperature" watch the wrong step.

## 1.0.3
- Notifications: a message (for example on Telegram) when the hob moves to the next step and/or when the program
  ends, sent through a Home Assistant notify entity (`notify.send_message`). Set it up in "Hob now", with a test button.
  Works for every program, including the factory ones, while HobPilot is running.
- The app folder no longer contains Python cache files.

## 1.0.2
- New step "Power to temperature": cooks at the chosen power until the sensor reaches the target temperature.
  It is written to the hob as a fixed-power step; HobPilot watches the temperature and sends "next step"
  (or stops the hob if it is the last step). If HobPilot is not running, the hob moves on after the maximum time.
- "Heat to a temperature": the description now says the hob may ignore the chosen power.
- The end-of-program check reads the hob every 1–3 s.
- When the hob does not answer (Xiaomi Miot returns nothing), the "Hob now" tab says so and the log shows the raw reply,
  instead of showing empty values without an explanation.
- The connection to Home Assistant is closed cleanly when the app stops (no more "Unclosed client session" in the log).

## 1.0.1
- "Support HobPilot" button in the top bar (opens revolut.me/dimitrie_h), translated into all 44 languages.
- Screenshots and a donation button on the app page and in the documentation.

## 1.0.0
- First public release.
- Program editor (heat to temperature, fixed power, hold temperature; up to 12 steps), library,
  writing programs into the hob's menu memory, live temperature and chart,
  pause/resume/next step/stop, configurable reading interval, safety stop, automatic hob detection.
- Interface in 44 languages; follows the Home Assistant language automatically, can be changed in the top bar.
- Program names for the hob screen: Latin letters simplified to ASCII; Chinese, Japanese kana, Cyrillic and Greek kept when the hob's character set allows.
- Fully local interface: the font is bundled, nothing is loaded from the internet.
