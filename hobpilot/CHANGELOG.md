# Changelog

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
