# HobPilot

![HobPilot](https://raw.githubusercontent.com/Dorinutu/hobpilot/main/images/logo.png)

Multi-step cooking programs for the **Xiaomi Mijia Induction Cooker 2** (`chunmi.ihcooker.v2`),
written straight into the hob's own menu memory. Unofficial, not affiliated with Xiaomi.

[![Support HobPilot: donate by card, Apple Pay or Revolut](https://raw.githubusercontent.com/Dorinutu/hobpilot/main/images/donate.png)](https://revolut.me/dimitrie_h)

- Build programs with up to 12 steps: heat to a temperature, fixed power to a temperature, fixed power for a time, hold temperature.
- Write them into the hob's menu (positions 2–8) and start them from the hob's button.
- Live temperature and actual power charts (up to 3 h, CSV export), hob memory, pause/resume/next step/stop, safety stop.
- Cooking log per day: every use of the hob recorded as CSV in `/share/hobpilot` (readings and a summary of each session).
- Notifications (for example Telegram) on the next step and when the program ends.
- 44 languages, following your Home Assistant language automatically.
- Fully local interface; free for non-commercial use (PolyForm Noncommercial 1.0.0).

![Program editor](https://raw.githubusercontent.com/Dorinutu/hobpilot/main/images/editor.png)

![Hob now, while cooking](https://raw.githubusercontent.com/Dorinutu/hobpilot/main/images/hob-now.png)

Requires the **Xiaomi Miot** integration with the hob added. See the **Documentation** tab for the full setup guide.

HobPilot is free for non-commercial use. If it helps you, you can support it: **[revolut.me/dimitrie_h](https://revolut.me/dimitrie_h)**.
