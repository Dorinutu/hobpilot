<p align="center">
  <img src="images/logo.png" alt="HobPilot" width="250">
</p>

<p align="center">
  Multi-step cooking programs for the <b>Xiaomi Mijia Induction Cooker 2</b>, written straight into the hob's own memory.<br>
  A Home Assistant app (formerly called "add-on"). Fully local, 44 languages.
</p>

<p align="center">
  <a href="https://revolut.me/dimitrie_h"><img src="images/donate.png" alt="Support HobPilot: donate by card, Apple Pay or Revolut" width="239"></a>
</p>

<p align="center">
  <img src="images/editor.png" alt="Program editor: heat to 100 °C, then level 40 for 9 minutes, written to hob position 5" width="900">
</p>

> **Unofficial project.** HobPilot is not made, endorsed or supported by Xiaomi.
> "Xiaomi" and "Mijia" are trademarks of their respective owners and are used here
> only to describe compatibility.

## What it does
- **Build programs visually**, with up to 12 steps:
  - **Heat to a temperature**: heats until the sensor reaches the target, then the next step starts.
    The hob may ignore the chosen power in this step.
  - **Power to temperature**: a fixed power level until the sensor reaches the target. HobPilot watches the
    temperature and sends "next step" to the hob; the maximum time is the fallback when HobPilot is not running.
  - **Fixed power**: a power level (1–99) for a set time.
  - **Hold temperature**: the hob regulates power to keep a temperature (last step only).
- **Write them into the hob's menu** (positions 2–8). You start them with the hob's physical button,
  because the hob does not allow remote start.
- **Watch the hob live**: temperature and actual power charts (up to 3 hours, with step changes, hover readout,
  table and CSV export), the program running, the hob's memory, and pause/resume/next step/stop.
- **Cooking log per day**: every use of the hob (Manual included) is recorded as CSV files in `/share/hobpilot`:
  every reading (temperature, set and actual power, step, times, events) and a summary of each session.
- **Notifications** (for example Telegram, through any Home Assistant `notify` entity) when the hob moves to
  the next step and when the program ends.
- **Safety check**: stops a program that should have ended after reaching its target temperature.
- **44 languages**: the interface follows your Home Assistant language automatically, and you can change it in the top bar.
- **Fully local**: the interface loads nothing from the internet, and there is no telemetry.

| Hob now, while cooking | Program library |
|---|---|
| <img src="images/hob-now.png" alt="Live view while cooking: 99 °C, step 2, 7 minutes left, temperature chart and hob memory" width="440"> | <img src="images/library.png" alt="Library of saved programs with their power curves" width="440"> |

<p align="center">
  <img src="images/mobile.png" alt="The editor on a phone" width="260"><br>
  <sub>Works on phones too, inside the Home Assistant app.</sub>
</p>

<sub>The screenshots use sample data.</sub>

## Requirements (short version)
1. **Home Assistant OS** or **Home Assistant Supervised**. Container and Core installations cannot run apps.
2. The **[Xiaomi Miot](https://github.com/al-one/hass-xiaomi-miot)** custom integration, installed from **Settings → Marketplace** (Home Assistant 2026.11+) or HACS (older versions), with the hob added.
3. Your numeric **Xiaomi account ID**.

The full step-by-step guide is in [hobpilot/DOCS.md](hobpilot/DOCS.md). It is also shown on the app's
**Documentation** tab in Home Assistant. A Romanian guide is available in [INSTALARE.md](INSTALARE.md).

## Quick install
[![Add repository to my Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FDorinutu%2Fhobpilot)

Or open **Settings → Apps → Install app → ⋮ → Repositories** (older versions: **Settings → Add-ons → Add-on Store**) and add
`https://github.com/Dorinutu/hobpilot`.

## Safety
HobPilot controls a cooking appliance. Never leave a running hob unattended. Test every new
program with water first, and keep the hob's own safety features enabled.
You use this software at your own risk.

## Support HobPilot
HobPilot is free for personal, non-commercial use. If it makes your cooking easier, you can support its development
with a donation.

<a href="https://revolut.me/dimitrie_h"><img src="images/donate.png" alt="Support HobPilot: donate by card, Apple Pay or Revolut" width="239"></a>

Or open **[revolut.me/dimitrie_h](https://revolut.me/dimitrie_h)**: pay by card, Apple Pay or Revolut,
in any amount and currency, with no account needed.

Thank you!

## How it works
The program format was determined for interoperability purposes only. HobPilot generates
programs from your own settings; it does not ship any program data from the manufacturer.

## License
HobPilot is licensed under the **[PolyForm Noncommercial License 1.0.0](LICENSE)**.
You may use, change and share it for any non-commercial purpose. Commercial use (for example selling it,
bundling it with a product or using it in a paid service) needs a separate license:
contact dimitrie.handragel@gmail.com.

Copyright (c) 2026 Handragel Dimitrie.

## Credits
- Font: [Archivo](https://github.com/Omnibus-Type/Archivo), SIL Open Font License 1.1 (`hobpilot/app/static/fonts/OFL-Archivo.txt`).
  The font keeps its own license.
- Hob communication goes through the [Xiaomi Miot](https://github.com/al-one/hass-xiaomi-miot) integration by al-one.
