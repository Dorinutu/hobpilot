# HobPilot

Multi-step cooking programs for the Xiaomi Mijia Induction Cooker 2 (`chunmi.ihcooker.v2`), written
directly into the hob's menu memory. Unofficial project, not affiliated with Xiaomi.

[![Support HobPilot: donate by card, Apple Pay or Revolut](https://raw.githubusercontent.com/Dorinutu/hobpilot/main/images/donate.png)](https://revolut.me/dimitrie_h)

## Contents
1. What you need
2. Step 1 – Add the hob to the Mi Home app
3. Step 2 – Install the Xiaomi Miot integration
4. Step 3 – Find your Xiaomi account ID
5. Step 4 – Install HobPilot
6. Configuration options
7. Using HobPilot
8. Network, privacy and what HobPilot installs
9. Troubleshooting
10. Known limitations
11. Uninstalling
12. Support and license

## 1. What you need

| Requirement | Why |
|---|---|
| Home Assistant **OS** or **Supervised** | Apps (formerly "add-ons") only run where the Supervisor is present. Container and Core installations cannot run apps. |
| Architecture `aarch64`, `amd64` or `armv7` | The app is built for these. Raspberry Pi 3/4/5, x86-64 PCs and most mini PCs are covered. |
| Xiaomi Mijia Induction Cooker 2, model `chunmi.ihcooker.v2` | It is the only model HobPilot has been built and tested for. |
| Hob paired in the **Mi Home (Xiaomi Home)** app and connected to Wi-Fi | The integration gets the hob's token from your Xiaomi account. |
| **Marketplace** (Home Assistant 2026.11 and later) or **HACS** (older versions) | It installs the Xiaomi Miot custom integration. |
| **Xiaomi Miot** integration ([al-one/hass-xiaomi-miot](https://github.com/al-one/hass-xiaomi-miot)) | HobPilot talks to the hob through this integration's `xiaomi_miot.get_properties` and `xiaomi_miot.call_action` actions. |
| Your numeric Xiaomi account ID | The hob requires it in every program-writing command. |
| Internet access **while installing** | Home Assistant builds the app on your machine. It downloads the official Home Assistant base image and two Alpine Linux packages (`python3`, `py3-aiohttp`). |

## 2. Step 1 – Add the hob to the Mi Home app
1. Install **Mi Home / Xiaomi Home** on your phone and sign in with your Xiaomi account.
2. Add the hob and connect it to the same Wi-Fi network that Home Assistant uses.
3. Note which **server region** (country/region) the app uses; you can see it in the app's settings. Hobs sold for mainland China
   are usually registered on the **China** server. You will need the same region in the next step.

## 3. Step 2 – Install the Xiaomi Miot integration
1. Install the integration:
   - **Home Assistant 2026.11 and later:** open **Settings → Marketplace** and search for **Xiaomi Miot**.
     If it is not listed, use **Add from link** with `al-one/hass-xiaomi-miot`.
   - **Older versions:** install HACS (<https://hacs.xyz>), then search for **Xiaomi Miot** in HACS.
2. Download it and **restart Home Assistant**.
3. Go to **Settings → Devices & services → Add integration → Xiaomi Miot**.
4. Choose to add devices **from your Xiaomi account**, sign in, and select the **same server region** as in the Mi Home app.
5. When asked for the connection mode, choose **Local** (or **Auto**). HobPilot needs the hob to answer
   on your local network, and it works best in local mode.
6. Make sure the hob appears as a device, with a `switch.*_switch_status` entity and a
   `sensor.*_temperature` entity, for example `switch.chunmi_v2_xxxx_switch_status`.

## 4. Step 3 – Find your Xiaomi account ID
Open the Mi Home app and go to **Profile**. The account ID is usually shown under your name
(for example `1234567890`); menu names can differ slightly between app versions. Enter only the digits.

## 5. Step 4 – Install HobPilot
1. Go to **Settings → Apps → Install app**, then **⋮ (top right) → Repositories**.
   Before Home Assistant 2026.2 this was **Settings → Add-ons → Add-on Store**.
2. Add the repository URL `https://github.com/Dorinutu/hobpilot` and close the dialog.
3. Find **HobPilot** in the list and press **Install**. The first install builds the app on your machine,
   which can take a few minutes on a Raspberry Pi.
4. Open the **Configuration** tab and fill in `xiaomi_user_id`.
5. Go back to **Info**, press **Start**, and turn on **Show in sidebar**.
6. Open **HobPilot** from the sidebar. The hob is detected automatically. Check the **Log** tab if it is not.

## 6. Configuration options

| Option | Required | Example | Description |
|---|---|---|---|
| `xiaomi_user_id` | yes | `1234567890` | Your numeric Xiaomi account ID. |
| `device_entity` | no | `switch.chunmi_v2_xxxx_switch_status` | The hob's main switch entity from Xiaomi Miot. Leave empty for automatic detection. |
| `temperature_entity` | no | `sensor.chunmi_v2_xxxx_temperature` | The hob's temperature sensor. Leave empty for automatic detection. HobPilot reads the temperature straight from the hob when it can, and uses this sensor only as a fallback. |

Example:
```yaml
xiaomi_user_id: "1234567890"
device_entity: ""
temperature_entity: ""
```

## 7. Using HobPilot

![Program editor](https://raw.githubusercontent.com/Dorinutu/hobpilot/main/images/editor.png)

- **Program**: build the steps, name the program and choose a position (2–8). Then press **Write to hob**.
  - The hob **inserts** the program at that position, and the programs below move down one place.
  - When the memory is full, the program in position 8 drops out. HobPilot asks before doing this.
  - The hob shows up to 10 characters of the name. Letters it cannot display are simplified (for example `ș` becomes `s`) or left out.
- **Start**: turn the hob's knob to the program and press the hob's button. The hob does not accept a remote start.
- **Library**: programs saved for later.

  ![Library](https://raw.githubusercontent.com/Dorinutu/hobpilot/main/images/library.png)

- **Hob now**: live temperature, the hob's memory, pause/resume/next step/stop, and how often the hob is read (1–30 s).
  - **Actual power** is the level the hob really applies (0–99, the `fire-gears` property); **Set power** is the level asked for.
    The hob does not report power in watts.
  - **Charts**: temperature and power over the last 10 min to 3 h, with step changes marked. Hover (or use the arrow keys)
    to read every value at a moment; **Table of values** and **Export CSV** give the same data as numbers.
  - **Raw data from the hob**: undocumented values saved while cooking, for analysis (for example of the coil mode).
  - **Cooking log**: every time the hob cooks (any program, Manual included), HobPilot records a session, also with
    the page closed. Per day you get two CSV files, listed in **Hob now** with download buttons:
    - `YYYY-MM-DD.csv`: every reading (every 1–3 s): time, program, status, step (`phase`), time in step,
      temperature, target, set power, actual power, time left, time cooked, error code, and events (session start,
      step change, set power change, "no pan", commands sent by HobPilot, end).
    - `YYYY-MM-DD-sessions.csv`: one line per session: start, end, duration, program, steps, temperature at start,
      minimum, maximum and average, average and maximum actual power, maximum set power, how it ended, and the events.
    The files are in the Home Assistant `share` folder, under `hobpilot` (`/share/hobpilot`; in Samba: share → hobpilot),
    and are kept for 365 days.

  ![Hob now, while cooking](https://raw.githubusercontent.com/Dorinutu/hobpilot/main/images/hob-now.png)

- **Notifications** (in **Hob now**): a message when the hob moves to the next step and/or when the program ends.
  HobPilot sends it with the Home Assistant action `notify.send_message` to the notify entity you choose.
  - For Telegram: add the **Telegram bot** integration in Home Assistant and an allowed chat. The integration
    creates a `notify.*` entity for each allowed chat; pick it in the list and press **Send a test**.
  - Any other notify entity works the same way.
  - Messages are sent only while HobPilot is running. They use the interface language, or the Home Assistant
    language when the interface is on **Automatic**.

- **Language**: by default the interface follows your Home Assistant profile language.
  Pick another language in the top-right menu; **Automatic** goes back to the Home Assistant language.

## 8. Network, privacy and what HobPilot installs
- HobPilot talks **only to Home Assistant** (through the Supervisor API). Home Assistant and the
  Xiaomi Miot integration talk to the hob.
- The interface loads nothing from the internet. The font is bundled with the app.
  (Only this documentation page loads its screenshots from GitHub.)
- No telemetry and no accounts. Your programs and settings are stored in the app's own `/data` folder
  and included in Home Assistant backups. The cooking log is written to `/share/hobpilot`.
- Inside the app container: the official Home Assistant base image, plus `python3` and `py3-aiohttp`
  from Alpine Linux. Nothing else is downloaded at runtime.
- Permissions: `homeassistant_api` (to call the Xiaomi Miot actions and read states), `ingress`
  (to show the interface inside Home Assistant) and write access to the `share` folder (for the cooking log). No host network, no privileged mode.

## 9. Troubleshooting

| Symptom | What to check |
|---|---|
| "Hob not found" | Is Xiaomi Miot set up, with the hob visible as a device? Otherwise set `device_entity` by hand. |
| "Fill in xiaomi_user_id" | Add your account ID in **Configuration** and restart the app. |
| "Home Assistant answered 4xx/5xx …" | Open the app's **Log** tab. For a `401` error, restart the app and check that the log line starting with `started` shows `token=yes`. A `500` error from `xiaomi_miot` usually means the hob is offline or not in local mode. |
| The program is written but does not appear on the hob | Turn the hob on and off once, then check the **Hob now** memory list. Make sure the integration uses the right server region. |
| Temperature updates slowly | Lower the reading interval in **Hob now**. In local mode, 2–5 s is usually fine. |
| The interface is in the wrong language | Choose **Automatic** or a language in the top-right menu. Automatic follows your Home Assistant profile language. |

## 10. Known limitations
- Only `chunmi.ihcooker.v2` is supported.
- Programs cannot be started remotely. The hob only starts from its physical button.
- The hob cannot be switched to another power level from outside while it is running.
- Position 1 is reserved for the hob's Manual mode.

## 11. Uninstalling
Stop and uninstall the app from **Settings → Apps**. Programs already written stay in the hob's memory
until you delete them (from HobPilot before uninstalling, or from the Mi Home app).

## 12. Support and license
Report problems on the repository's GitHub issues page: <https://github.com/Dorinutu/hobpilot/issues>.

HobPilot is licensed under the PolyForm Noncommercial License 1.0.0: free for any non-commercial use.
For commercial use, contact dimitrie.handragel@gmail.com. The bundled Archivo font keeps its own license (SIL OFL 1.1).
Use at your own risk; never leave a running hob unattended.

If you want to support development, you can donate by card, Apple Pay or Revolut:
**[revolut.me/dimitrie_h](https://revolut.me/dimitrie_h)**.

[![Support HobPilot](https://raw.githubusercontent.com/Dorinutu/hobpilot/main/images/donate.png)](https://revolut.me/dimitrie_h)
