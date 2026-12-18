"""HobPilot – server web (ingress) care vorbește cu Home Assistant prin API-ul Supervisor."""
import asyncio
import contextvars
import csv
import json
import os
import re
import time
import uuid
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, web

import plita_format as prof

DATA = Path(os.environ.get("PLITA_DATA", "/data"))
STATIC = Path(__file__).parent / "static"
HA_URL = os.environ.get("HA_URL", "http://supervisor/core/api")
def _token():
    t = os.environ.get("SUPERVISOR_TOKEN") or os.environ.get("HASSIO_TOKEN")
    if t:
        return t
    for f in ("/run/s6/container_environment/SUPERVISOR_TOKEN",   # s6-overlay v3
              "/var/run/s6/container_environment/SUPERVISOR_TOKEN",
              "/run/s6/container_environment/HASSIO_TOKEN"):
        try:
            v = Path(f).read_text().strip()
            if v:
                return v
        except OSError:
            pass
    return ""


TOKEN = _token()
INFORMATION = "info_030801"

# Doar etichete de afișare pentru programele din fabrică (după id); nu conțin date ale producătorului.
OFFICIAL = {0: "Manual", 1: "Hot pot", 2: "Steam/Boil", 3: "Soup", 4: "Stir-fry", 5: "Pan-fry"}

# ---- limbă: textele stau în static/i18n/<cod>.json (cheia = textul în română) ----
# Interfața trimite limba aleasă în antetul X-Lang; mesajele serverului se traduc după el.
def _load_langs():
    tables, names = {}, {}
    for f in sorted((STATIC / "i18n").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            tables[f.stem], names[f.stem] = d.get("t", {}), d.get("name", f.stem)
        except Exception as e:   # un fișier stricat nu trebuie să oprească add-on-ul
            print("language file skipped:", f.name, e, flush=True)
    return tables, names


TABLES, LANG_NAMES = _load_langs()
LANGS = tuple(LANG_NAMES)
_lang = contextvars.ContextVar("lang", default="en")


def tr(text, **kw):
    t = TABLES.get(_lang.get(), {}).get(text) or text
    return t.format(**kw) if kw else t


def tr_err(e):
    """Traduce o ProgramError (șablon + câmpuri)."""
    return tr(e.template, **e.kw) if isinstance(e, prof.ProgramError) else str(e)


_detected = {}


def load_options():
    try:
        o = json.loads((DATA / "options.json").read_text())
    except Exception:
        o = {}
    o.setdefault("xiaomi_user_id", "")
    if not o.get("device_entity"):
        o["device_entity"] = _detected.get("device_entity", "")
    if not o.get("temperature_entity"):
        o["temperature_entity"] = _detected.get("temperature_entity", "")
    return o


async def detect_entities():
    """Caută plita printre entitățile integrării Xiaomi Miot (model chunmi.ihcooker.*)."""
    try:
        async with ha.session.get(f"{HA_URL}/states") as r:
            states = await r.json() if r.status < 400 else []
    except Exception as e:
        log(f"detection: cannot read entities ({e})")
        return
    sw = [s["entity_id"] for s in states if s["entity_id"].startswith("switch.")
          and ("ihcooker" in s["entity_id"] or "ihcooker" in str(s.get("attributes", {}).get("miot_type", ""))
               or (s["entity_id"].startswith("switch.chunmi_") and s["entity_id"].endswith("_switch_status")))]
    if sw:
        dev = sw[0]
        prefix = dev[len("switch."):].rsplit("_switch_status", 1)[0]
        temp = f"sensor.{prefix}_temperature"
        if any(s["entity_id"] == temp for s in states):
            _detected["temperature_entity"] = temp
        _detected["device_entity"] = dev
        log(f"auto-detected: {dev}, {_detected.get('temperature_entity', 'no temperature sensor')}")
    else:
        log("detection: hob not found. Set device_entity in the configuration.")


def jload(name, default):
    try:
        return json.loads((DATA / name).read_text())
    except Exception:
        return default


def jsave(name, obj):
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = DATA / (name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1))
    tmp.replace(DATA / name)


class HAError(Exception):
    pass


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


class HA:
    def __init__(self):
        self.session = None

    async def start(self):
        self.session = ClientSession(timeout=ClientTimeout(total=20),
                                     headers={"Authorization": f"Bearer {TOKEN}"})

    async def service(self, domain, svc, data, response=True):
        # response=False pentru serviciile care nu întorc nimic (ex. notify.send_message): fără încercarea cu eroare 400
        for suffix in (("?return_response", "") if response else ("",)):
            url = f"{HA_URL}/services/{domain}/{svc}{suffix}"
            async with self.session.post(url, json=data) as r:
                txt = await r.text()
                if r.status < 400:
                    j = json.loads(txt) if txt else {}
                    return j.get("service_response", j) if isinstance(j, dict) else {}
                log(f"{domain}.{svc}{suffix} -> HTTP {r.status}: {txt[:500]}")
                if r.status == 400 and "response" in txt.lower() and suffix:
                    continue   # serviciul nu întoarce răspuns: reîncearcă fără return_response
                raise HAError(tr("Home Assistant a răspuns {status} la {svc}: {txt}", status=r.status,
                                 svc=f"{domain}.{svc}", txt=txt[:300] or tr("fără detalii")))
        return {}

    async def state(self, entity):
        async with self.session.get(f"{HA_URL}/states/{entity}") as r:
            if r.status >= 400:
                log(f"states/{entity} -> HTTP {r.status}: {(await r.text())[:300]}")
                return None
            return await r.json()


ha = HA()
_cache = {"t": 0, "data": None}
HISTORY_SECONDS = 3 * 3600
_history = []   # rânduri [t, temp, țintă, putere reală, putere setată, pas, stare] înregistrate de bucla de fundal
_diag = {"last": None}   # ultimele valori brute nedocumentate (runstatus, cookingdatatab)


def history_add(props, temp):
    now = int(time.time())
    row = [now, temp, props.get("target_temp"), props.get("fire_gears"), props.get("heat"),
           props.get("phase"), props.get("status")]
    if _history and _history[-1][0] == now:
        _history[-1] = row
    else:
        _history.append(row)
    cutoff = now - HISTORY_SECONDS
    while _history and _history[0][0] < cutoff:
        _history.pop(0)


def history_save():
    try:
        jsave("history.json", _history)
    except Exception as e:
        log(f"cannot save the history: {e}")


def history_load():
    rows = jload("history.json", [])
    cutoff = time.time() - HISTORY_SECONDS
    _history.extend(r for r in rows if isinstance(r, list) and len(r) == 7 and r[0] >= cutoff)


# ---- jurnal de gătit, câte un fișier pe zi ----
# La fiecare folosire a plitei (o „sesiune” = de la intrarea în gătit până la ieșire) scriu:
#   <zi>.csv           – fiecare citire (1–3 s): temperatura, ținta, puterea setată și reală, pasul, timpii, evenimentele
#   <zi>-sessions.csv  – un rând de rezumat pentru fiecare sesiune
# în /share/hobpilot (vizibil în Samba; aplicația are `map: share` cu scriere), altfel în /data/logs.
def _logs_dir():
    if os.environ.get("HOBPILOT_LOGS"):
        return Path(os.environ["HOBPILOT_LOGS"])
    share = Path("/share")
    return share / "hobpilot" if share.is_dir() and os.access(share, os.W_OK) else DATA / "logs"


LOG_DIR = _logs_dir()
LOG_KEEP_DAYS = 365
SESSION_GAP = 600        # fără citiri reușite atâta timp în gătit = sesiunea se închide („plita nu a mai răspuns”)
READING_COLUMNS = ["time", "session", "program", "slot", "status", "phase", "step_time_s", "temperature_c",
                   "target_c", "set_power", "actual_power", "left_min", "working_min", "error_code", "event"]
SESSION_COLUMNS = ["session", "start", "end", "duration_min", "program", "slot", "steps", "temp_start_c",
                   "temp_min_c", "temp_max_c", "temp_avg_c", "actual_power_avg", "actual_power_max",
                   "set_power_max", "readings", "end_reason", "events"]
END_REASONS = {"hob": "ended on the hob", "hobpilot": "stopped by HobPilot", "no_answer": "hob stopped answering"}
_sess = {"cur": None}


def _day(t):
    return time.strftime("%Y-%m-%d", time.localtime(t))


def _clock(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))


def _csv_append(name, columns, row):
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        path = LOG_DIR / name
        new = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as f:
            if new:
                f.write("﻿")          # BOM: Excel deschide corect diacriticele și numele chinezești
                csv.writer(f).writerow(columns)
            csv.writer(f).writerow(["" if v is None else v for v in row])
    except Exception as e:
        log(f"cannot write the cooking log {name}: {e}")


def event_text(ev):
    k, a, b = ev.get("k"), ev.get("a"), ev.get("b")
    return {"start": f"start: {a}", "step": f"phase {a}", "power": f"set power {a} -> {b}",
            "program": f"program: {a}", "error": f"error {a}", "status": f"status {a} -> {b}",
            "cmd": f"HobPilot ({b}): {a}", "end": f"end: {END_REASONS.get(a, a)}"}.get(k, str(ev))


def session_event(k, a=None, b=None, t=None):
    """Eveniment în sesiunea curentă (de ex. o comandă trimisă de HobPilot). Fără sesiune, se ignoră."""
    s = _sess["cur"]
    if not s:
        return None
    ev = {"t": int(t or time.time()), "k": k, "a": a, "b": b}
    if len(s["events"]) < 300:
        s["events"].append(ev)
    if k == "cmd" and a == "stop":
        s["stopped_by"] = True
    return ev


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def session_track(props, temp, m):
    """Apelată la fiecare citire reușită a buclei de fundal."""
    now = time.time()
    status = props.get("status")
    s = _sess["cur"]
    if s and now - s["last"] > SESSION_GAP:
        session_end("no_answer", s["last"])
        s = None
    if status not in COOKING:
        if s:
            session_end("hobpilot" if s.get("stopped_by") else "hob", now)
        return
    name = (m and m.get("name")) or ""
    if m and m.get("menu_id") in OFFICIAL:
        name = OFFICIAL[m["menu_id"]]      # programele din fabrică au nume chinezești pe plită; în jurnal le scriu în engleză
    slot = m and m.get("slot")
    events = []
    if not s:
        s = _sess["cur"] = {"id": time.strftime("%H%M%S", time.localtime(now)), "day": _day(now), "start": int(now),
                            "program": name, "slot": slot, "events": [], "n": 0, "t_n": 0, "t_sum": 0.0,
                            "t_min": None, "t_max": None, "t_start": _num(temp), "f_n": 0, "f_sum": 0, "f_max": None,
                            "h_max": None, "phase_max": None, "prev": {}, "stopped_by": False, "last": now}
        events.append(session_event("start", name or "?", slot, now))
        log(f"cooking session started: '{name}' (position {slot})")
    p = s["prev"]
    phase, heat, err = props.get("phase"), props.get("heat"), props.get("error_code")
    if p:
        if phase != p.get("phase") and phase is not None:
            events.append(session_event("step", phase, None, now))
        if heat != p.get("heat") and heat is not None and p.get("heat") is not None:
            events.append(session_event("power", p.get("heat"), heat, now))
        if name and name != p.get("name"):
            events.append(session_event("program", name, slot, now))
            s["program"], s["slot"] = name, slot
        if status != p.get("status"):
            events.append(session_event("status", p.get("status"), status, now))
    if err and err != p.get("error_code"):
        events.append(session_event("error", err, None, now))
    s["prev"] = {"phase": phase, "heat": heat, "name": name or p.get("name"), "status": status, "error_code": err}
    s["last"] = now
    s["n"] += 1
    t = _num(temp)
    if t is not None:
        s["t_n"] += 1
        s["t_sum"] += t
        s["t_min"] = t if s["t_min"] is None else min(s["t_min"], t)
        s["t_max"] = t if s["t_max"] is None else max(s["t_max"], t)
        if s["t_start"] is None:
            s["t_start"] = t
    f, h = _num(props.get("fire_gears")), _num(heat)
    if f is not None:
        s["f_n"] += 1
        s["f_sum"] += f
        s["f_max"] = f if s["f_max"] is None else max(s["f_max"], f)
    if h is not None:
        s["h_max"] = h if s["h_max"] is None else max(s["h_max"], h)
    if isinstance(phase, int):
        s["phase_max"] = phase if s["phase_max"] is None else max(s["phase_max"], phase)
    s.update({"last_temp": t, "last_fire": f, "last_heat": h})
    pending = [e for e in s.pop("pending", []) if e]
    _csv_append(f"{s['day']}.csv", READING_COLUMNS, [
        _clock(now), s["id"], name or s["program"], slot, status, phase, props.get("step_time"),
        None if t is None else round(t, 1), props.get("target_temp"), heat, props.get("fire_gears"),
        props.get("left"), props.get("working"), err,
        "; ".join(event_text(e) for e in pending + [e for e in events if e])])


def session_note(k, a=None, b=None):
    """Eveniment din afara citirii (comandă trimisă): intră și în rândul următor din CSV."""
    ev = session_event(k, a, b)
    if ev:
        _sess["cur"].setdefault("pending", []).append(ev)


def _round(v, d=0):
    return None if v is None else (round(v) if d == 0 else round(v, d))


def session_summary(s, end=None, reason=None):
    end = end or s["last"]
    first_phase = PHASE_BASE
    return {"id": s["id"], "day": s["day"], "start": s["start"], "end": int(end),
            "duration_min": round((end - s["start"]) / 60, 1), "program": s["program"], "slot": s["slot"],
            "steps": (s["phase_max"] - first_phase + 1) if isinstance(s["phase_max"], int) and s["phase_max"] >= first_phase else None,
            "temp_start": _round(s["t_start"], 1), "temp_min": _round(s["t_min"], 1), "temp_max": _round(s["t_max"], 1),
            "temp_avg": _round(s["t_sum"] / s["t_n"], 1) if s["t_n"] else None,
            "actual_avg": _round(s["f_sum"] / s["f_n"]) if s["f_n"] else None, "actual_max": s["f_max"],
            "set_max": s["h_max"], "readings": s["n"], "end_reason": reason, "events": s["events"],
            "live": reason is None}


def session_end(reason, t=None):
    s = _sess["cur"]
    if not s:
        return
    t = t or time.time()
    session_event("end", reason, None, t)
    sm = session_summary(s, t, reason)
    _sess["cur"] = None
    pending = [e for e in s.pop("pending", []) if e]      # comenzi trimise după ultima citire
    _csv_append(f"{s['day']}.csv", READING_COLUMNS,
                [_clock(t), s["id"], s["program"]] + [""] * (len(READING_COLUMNS) - 4)
                + ["; ".join(event_text(e) for e in pending + [sm["events"][-1]])])
    _csv_append(f"{s['day']}-sessions.csv", SESSION_COLUMNS, [
        s["id"], _clock(sm["start"]), _clock(sm["end"]), sm["duration_min"], sm["program"], sm["slot"], sm["steps"],
        sm["temp_start"], sm["temp_min"], sm["temp_max"], sm["temp_avg"], sm["actual_avg"], sm["actual_max"],
        sm["set_max"], sm["readings"], END_REASONS.get(reason, reason),
        " | ".join(f"{time.strftime('%H:%M:%S', time.localtime(e['t']))} {event_text(e)}" for e in sm["events"])])
    sessions = (jload("sessions.json", []) + [sm])[-2000:]
    jsave("sessions.json", sessions)
    jsave("session_cur.json", None)
    log(f"cooking session ended: '{s['program']}', {sm['duration_min']} min, {END_REASONS.get(reason, reason)}")
    logs_cleanup()


def session_persist():
    """Salvez sesiunea în curs, ca o repornire a aplicației în timpul gătitului să n-o rupă în două."""
    try:
        jsave("session_cur.json", _sess["cur"])
    except Exception as e:
        log(f"cannot save the current session: {e}")


def session_restore():
    s = jload("session_cur.json", None)
    if isinstance(s, dict) and time.time() - s.get("last", 0) <= SESSION_GAP:
        _sess["cur"] = s
    elif isinstance(s, dict):
        _sess["cur"] = s
        session_end("no_answer", s.get("last"))


def logs_cleanup():
    cutoff = _day(time.time() - LOG_KEEP_DAYS * 86400)
    try:
        for f in LOG_DIR.glob("*.csv"):
            if re.match(r"\d{4}-\d{2}-\d{2}", f.name) and f.name[:10] < cutoff:
                f.unlink()
    except Exception as e:
        log(f"cannot clean old cooking logs: {e}")
    sessions = jload("sessions.json", [])
    kept = [x for x in sessions if x.get("day", "") >= cutoff]
    if len(kept) != len(sessions):
        jsave("sessions.json", kept)


async def api_logs(request):
    """Sesiunile pe zile (cea mai nouă prima), cu sesiunea în curs, și ce fișiere CSV există."""
    sessions = jload("sessions.json", [])
    if _sess["cur"]:
        sessions = sessions + [session_summary(_sess["cur"])]
    days = {}
    for x in sessions:
        days.setdefault(x["day"], []).append(x)
    files = {f.name for f in LOG_DIR.glob("*.csv")} if LOG_DIR.is_dir() else set()
    out = [{"day": d, "sessions": sorted(v, key=lambda x: x["start"], reverse=True),
            "readings": f"{d}.csv" in files, "summary": f"{d}-sessions.csv" in files}
           for d, v in sorted(days.items(), reverse=True)]
    shown = "/share/hobpilot" if str(LOG_DIR).replace("\\", "/") == "/share/hobpilot" else str(LOG_DIR)
    return web.json_response({"dir": shown, "share": shown.startswith("/share"), "days": out[:int(request.query.get("days", 60))]})


async def api_log_file(request):
    day, kind = request.match_info["day"], request.match_info["kind"]
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) or kind not in ("readings", "sessions"):
        raise web.HTTPNotFound()
    name = f"{day}.csv" if kind == "readings" else f"{day}-sessions.csv"
    path = LOG_DIR / name
    if not path.is_file():
        raise web.HTTPNotFound(text=tr("Fișierul nu există."))
    return web.FileResponse(path, headers={"Content-Type": "text/csv; charset=utf-8",
                                           "Content-Disposition": f'attachment; filename="hobpilot-{name}"'})


_empty_log = {"t": 0}


async def read_device():
    opt = load_options()
    dev = opt["device_entity"]
    if not dev:
        return {}, None, tr("Nu am găsit plita. Completează device_entity în configurația aplicației HobPilot.")
    mapping = {
        "status": {"siid": 2, "piid": 1}, "fault": {"siid": 2, "piid": 2}, "on": {"siid": 2, "piid": 3},
        "left": {"siid": 2, "piid": 5}, "working": {"siid": 2, "piid": 6}, "heat": {"siid": 2, "piid": 7},
        "menu": {"siid": 3, "piid": 1}, "phase": {"siid": 3, "piid": 2},
        "fire_gears": {"siid": 3, "piid": 9}, "custom_details": {"siid": 3, "piid": 12},
        "recipe_type": {"siid": 3, "piid": 14},
        "temp": {"siid": 3, "piid": 7}, "target_temp": {"siid": 3, "piid": 8},
        "step_time": {"siid": 3, "piid": 10}, "step_total": {"siid": 3, "piid": 39},
        "error_code": {"siid": 3, "piid": 13},
    }
    props, temp, err = {}, None, None
    try:
        props = await ha.service("xiaomi_miot", "get_properties",
                                 {"entity_id": dev, "mapping": mapping, "throw": False}) or {}
    except Exception as e:
        err = str(e) or repr(e)
    known = {k: v for k, v in props.items() if k in mapping and v is not None}
    if not err and not known:
        # Xiaomi Miot întoarce un răspuns gol (fără eroare) când nu ajunge la plită
        err = tr("Plita nu a răspuns. Verifică în Home Assistant dacă {entity} e disponibilă și dacă plita e în priză.",
                 entity=dev)
        if time.time() - _empty_log["t"] > 300:
            _empty_log["t"] = time.time()
            log(f"hob did not answer: get_properties returned {json.dumps(props)[:300]}")
    if isinstance(props.get("temp"), (int, float)):   # citit direct de la plită, fără întârziere
        return props, float(props["temp"]), err
    if not opt.get("temperature_entity"):
        return props, None, err
    try:
        st = await ha.state(opt["temperature_entity"])
    except Exception as e:
        st = None
        err = err or tr("Nu pot contacta Home Assistant: {e}", e=e)
    if st:
        try:
            temp = float(st["state"])
        except Exception:
            temp = None
    return props, temp, err


def next_menu_id():
    c = jload("counter.json", {"n": int(time.time()) & 0xFFFF})
    c["n"] = (c["n"] + 1) & 0xFFFFF
    jsave("counter.json", c)
    return 0x00E00000 + c["n"]


def shift_learned(slot, delta):
    """Plita inserează/șterge și mută celelalte programe; mutăm și numele învățate."""
    learned = jload("learned.json", {})
    out = {}
    for k, v in learned.items():
        i = int(k)
        if delta > 0 and i >= slot:
            i += 1
        elif delta < 0 and i == slot:
            continue
        elif delta < 0 and i > slot:
            i -= 1
        if 1 <= i <= 8:
            out[str(i)] = v
    jsave("learned.json", out)


def slot_names(ids):
    known = jload("slots.json", {})
    learned = jload("learned.json", {})
    lib = {p.get("menu_id"): p["name"] for p in jload("programs.json", []) if p.get("menu_id")}
    out = []
    for i, mid in enumerate(ids, start=1):
        seen = learned.get(str(i))
        if seen and seen.get("menu_id") == mid and seen.get("name") and not (mid == 0 and i > 1):
            kind = "ha" if str(mid) in known else ("xiaomi" if mid < 100 else "app")
            out.append({"slot": i, "menu_id": mid, "name": seen["name"], "kind": kind})
        elif mid == 0 and i > 1:
            out.append({"slot": i, "menu_id": 0, "name": None, "kind": "empty"})
        elif str(mid) in known:
            out.append({"slot": i, "menu_id": mid, "name": known[str(mid)], "kind": "ha"})
        elif mid in lib:
            out.append({"slot": i, "menu_id": mid, "name": lib[mid], "kind": "ha"})
        elif mid in OFFICIAL:
            out.append({"slot": i, "menu_id": mid, "name": OFFICIAL[mid], "kind": "xiaomi"})
        elif mid < 100:
            out.append({"slot": i, "menu_id": mid, "name": None, "kind": "xiaomi"})
        else:
            out.append({"slot": i, "menu_id": mid, "name": None, "kind": "app"})  # eticheta o pune interfața
    return out


async def api_state(request):
    now = time.time()
    if _cache["data"] is None or now - _cache["t"] > max(0.8, refresh_seconds() - 0.5):
        props, temp, err = await read_device()
        st = props.get("status")
        menu = prof.decode_menu(props.get("menu") or "") if props.get("menu") else None
        if menu and 1 <= menu["slot"] <= 8 and menu["name"]:
            learned = jload("learned.json", {})
            cur = {"menu_id": menu["menu_id"], "name": menu["name"]}
            if learned.get(str(menu["slot"])) != cur:
                learned[str(menu["slot"])] = cur
                jsave("learned.json", learned)
        _cache["data"] = {
            "temperature": temp,
            "status": st,
            "on": props.get("on"), "fault": props.get("fault"),
            "left": props.get("left"), "working": props.get("working"),
            "heat": props.get("heat"), "target_temp": props.get("target_temp"), "phase": props.get("phase"), "fire_gears": props.get("fire_gears"),
            "step_time": props.get("step_time"), "step_total": props.get("step_total"), "error_code": props.get("error_code"),
            "menu": menu,
            "slots": slot_names(prof.decode_slots(props.get("custom_details") or "")),
            "error": err,
        }
        _cache["t"] = now
    return web.json_response({**_cache["data"], "history_t": _history[-1][0] if _history else None})


async def api_history(request):
    """Istoricul înregistrat în fundal (până la 3 ore). `since` = doar rândurile mai noi decât acest moment."""
    try:
        since = float(request.query.get("since", 0))
    except ValueError:
        since = 0
    return web.json_response({"rows": [r for r in _history if r[0] > since],
                              "columns": ["t", "temp", "target", "fire", "heat", "phase", "status"]})


async def api_diag(request):
    """Valorile brute nedocumentate (runstatus, cookingdatatab), salvate la fiecare schimbare în timpul gătitului."""
    return web.json_response({"last": _diag["last"], "changes": jload("diag.json", [])})


async def api_programs(request):
    return web.json_response(jload("programs.json", []))


async def api_save_program(request):
    body = await request.json()
    try:
        steps = prof.normalize_steps(body.get("steps", []))
    except prof.ProgramError as e:
        raise web.HTTPBadRequest(text=tr_err(e))
    progs = jload("programs.json", [])
    pid = body.get("id") or uuid.uuid4().hex[:10]
    existing = next((p for p in progs if p["id"] == pid), None)
    menu_id = existing.get("menu_id") if existing else 0x00E00000 + (int(time.time()) & 0xFFFFF)
    item = {"id": pid, "name": (body.get("name") or "Program").strip()[:40], "steps": steps,
            "menu_id": menu_id, "updated": int(time.time())}
    progs = [p for p in progs if p["id"] != pid] + [item]
    jsave("programs.json", progs)
    return web.json_response(item)


async def api_delete_program(request):
    pid = request.match_info["pid"]
    jsave("programs.json", [p for p in jload("programs.json", []) if p["id"] != pid])
    return web.json_response({"ok": True})


async def api_preview(request):
    body = await request.json()
    try:
        hx = prof.build(body.get("steps", []), body.get("menu_id") or 0x00E00001, int(body.get("slot", 8)))
    except prof.ProgramError as e:
        raise web.HTTPBadRequest(text=tr_err(e))
    return web.json_response({"hex": hx, "name": prof.clean_name(body.get("name", ""))})


async def api_write(request):
    body = await request.json()
    opt = load_options()
    slot = int(body.get("slot", 8))
    if not 1 <= slot <= 8:
        raise web.HTTPBadRequest(text=tr("Poziția trebuie să fie între 1 și 8."))
    if not opt.get("xiaomi_user_id"):
        raise web.HTTPBadRequest(text=tr("Completează xiaomi_user_id în configurația aplicației HobPilot."))
    menu_id = next_menu_id()
    try:
        hx = prof.build(body.get("steps", []), menu_id, slot)
    except prof.ProgramError as e:
        raise web.HTTPBadRequest(text=tr_err(e))
    name = prof.clean_name(body.get("name", ""))
    res = await ha.service("xiaomi_miot", "call_action", {
        "entity_id": opt["device_entity"], "siid": 3, "aiid": 5,
        "params": [prof.gbk_name(name), hx, f"uid_{opt['xiaomi_user_id']}", 0], "throw": False})
    await asyncio.sleep(3)
    props = await ha.service("xiaomi_miot", "get_properties", {
        "entity_id": opt["device_entity"], "mapping": {"custom_details": {"siid": 3, "piid": 12}}, "throw": False})
    ids = prof.decode_slots((props or {}).get("custom_details") or "")
    ok = menu_id in ids
    if ok:
        known = jload("slots.json", {})
        known[str(menu_id)] = name
        jsave("slots.json", known)
        meta = jload("meta.json", {})
        meta[str(menu_id)] = prof.normalize_steps(body.get("steps", []))
        jsave("meta.json", meta)
        shift_learned(slot, +1)
        learned = jload("learned.json", {})
        learned[str(ids.index(menu_id) + 1)] = {"menu_id": menu_id, "name": name}
        jsave("learned.json", learned)
    _cache["data"] = None
    return web.json_response({"ok": ok, "name": name, "slot": slot, "menu_id": menu_id,
                              "response": res, "slots": slot_names(ids)})


async def api_delete_slot(request):
    body = await request.json()
    opt = load_options()
    slot = int(body.get("slot", 0))
    if not 1 <= slot <= 8:
        raise web.HTTPBadRequest(text=tr("Poziție invalidă."))
    res = await ha.service("xiaomi_miot", "call_action", {
        "entity_id": opt["device_entity"], "siid": 3, "aiid": 6,
        "params": [INFORMATION, f"uid_{opt['xiaomi_user_id']}", slot, 0], "throw": False})
    shift_learned(slot, -1)
    _cache["data"] = None
    return web.json_response({"ok": True, "response": res})


async def api_action(request):
    body = await request.json()
    opt = load_options()
    aiid = {"pause": 2, "resume": 3, "cancel": 4, "next": 8}.get(body.get("cmd"))
    if not aiid:
        raise web.HTTPBadRequest(text=tr("Comandă necunoscută."))
    res = await ha.service("xiaomi_miot", "call_action", {
        "entity_id": opt["device_entity"], "siid": 3, "aiid": aiid,
        "params": [INFORMATION, f"uid_{opt['xiaomi_user_id']}"], "throw": False})
    session_note("cmd", {"cancel": "stop", "next": "next step"}.get(body.get("cmd"), body.get("cmd")), "ui")
    _cache["data"] = None
    return web.json_response({"ok": True, "response": res})


SLEEP = float(os.environ.get("PLITA_STEP_DELAY", "2.5"))
COOKING = {2, 4, 9, 10, 12}


REFRESH_CHOICES = (1, 2, 3, 5, 10, 30)


def refresh_seconds():
    v = jload("settings.json", {}).get("refresh_seconds", 4)
    try:
        return max(1, min(60, int(v)))
    except Exception:
        return 4


async def api_settings(request):
    st = {"refresh_seconds": 4, **jload("settings.json", {})}
    if request.method == "POST":
        body = await request.json()
        if "refresh_seconds" in body:
            st["refresh_seconds"] = max(1, min(60, int(body["refresh_seconds"])))
        if "lang" in body:
            st["lang"] = body["lang"] if body["lang"] in LANGS else None   # None = automat, după Home Assistant
        if isinstance(body.get("notify"), dict):
            n = body["notify"]
            ent = str(n.get("entity") or "")
            st["notify"] = {"entity": ent if ent.startswith("notify.") else "",
                            "on_step": bool(n.get("on_step", True)), "on_end": bool(n.get("on_end", True))}
        jsave("settings.json", st)
    st.setdefault("notify", NOTIFY_DEFAULT)
    return web.json_response({**st, "refresh_choices": REFRESH_CHOICES,
                              "langs": [{"code": c, "name": n} for c, n in LANG_NAMES.items()]})


_ha_lang = {"t": 0, "v": None}

# ---- notificări (de ex. Telegram) prin entitățile notify.* din Home Assistant ----
NOTIFY_DEFAULT = {"entity": "", "on_step": True, "on_end": True}


def notify_settings():
    return {**NOTIFY_DEFAULT, **(jload("settings.json", {}).get("notify") or {})}


async def ha_language():
    if time.time() - _ha_lang["t"] > 600:
        _ha_lang["t"] = time.time()
        try:
            async with ha.session.get(f"{HA_URL}/config") as r:
                if r.status < 400:
                    _ha_lang["v"] = (await r.json()).get("language")
        except Exception as e:
            log(f"cannot read the Home Assistant language: {e}")
    return _ha_lang["v"]


async def notify_lang():
    """Limba mesajelor: cea aleasă în interfață, altfel limba Home Assistant, altfel engleza."""
    lang = jload("settings.json", {}).get("lang")
    if lang in LANGS:
        return lang
    ha_l = (await ha_language() or "").replace("_", "-")
    cands = [ha_l, ha_l.split("-")[0]]
    if ha_l.lower().startswith("zh"):
        cands.append("zh-Hant" if ha_l.lower() in ("zh-tw", "zh-hk", "zh-hant") else "zh-Hans")
    for cand in cands:
        if cand in LANGS:
            return cand
    return "en"


async def send_notification(message, entity=None):
    entity = entity or notify_settings()["entity"]
    if not entity:
        return False
    await ha.service("notify", "send_message", {"entity_id": entity, "title": "HobPilot", "message": message},
                     response=False)
    log(f"notification sent to {entity}")
    return True


def step_text(st):
    m = lambda v: f"{v // 60} h {v % 60} min" if v >= 60 else f"{v} min"
    t = st.get("type")
    if t == "heat":
        return tr("până la {t} °C", t=st["temp"])
    if t == "boost":
        return tr("treapta {p} până la {t} °C", p=st["power"], t=st["temp"])
    if t == "fire":
        return tr("treapta {p}, {m}", p=st["power"], m=m(st["minutes"]))
    return tr("ține {t} °C, {m}", t=st["temp"], m=m(st["minutes"]))


async def notify_event(kind, name, steps=None, phase=None, temp=None):
    """kind = "step" (a început pasul `phase`) sau "end" (programul s-a terminat)."""
    ns = notify_settings()
    if not ns["entity"] or not ns[{"step": "on_step", "end": "on_end"}[kind]]:
        return
    token = _lang.set(await notify_lang())
    try:
        name = name or tr("Program")
        t = f"{round(temp)} °C" if isinstance(temp, (int, float)) else "–"
        if kind == "end":
            msg = tr("„{name}” s-a terminat. Temperatura: {temp}.", name=name, temp=t)
        else:
            n = phase - PHASE_BASE + 1
            if steps and 1 <= n <= len(steps):
                msg = tr("„{name}”: a început pasul {n} din {total} ({step}). Temperatura: {temp}.",
                         name=name, n=n, total=len(steps), step=step_text(steps[n - 1]), temp=t)
            else:
                msg = tr("„{name}”: a început pasul {n}. Temperatura: {temp}.", name=name, n=n, temp=t)
        await send_notification(msg, ns["entity"])
    except Exception as e:
        log(f"notification failed: {e}")
    finally:
        _lang.reset(token)


async def api_notify_targets(request):
    """Entitățile notify.* din Home Assistant (integrarea Telegram bot creează câte una pentru fiecare chat permis)."""
    async with ha.session.get(f"{HA_URL}/states") as r:
        states = await r.json() if r.status < 400 else []
    out = [{"entity_id": x["entity_id"], "name": x.get("attributes", {}).get("friendly_name") or x["entity_id"]}
           for x in states if x.get("entity_id", "").startswith("notify.")]
    return web.json_response(sorted(out, key=lambda x: x["name"].lower()))


async def api_notify_test(request):
    body = await request.json()
    entity = str(body.get("entity") or "")
    if not entity.startswith("notify."):
        raise web.HTTPBadRequest(text=tr("Alege unde trimit notificările."))
    await send_notification(tr("Notificare de test de la HobPilot. Așa vei afla când plita trece la pasul următor "
                               "și când se termină programul."), entity)
    return web.json_response({"ok": True})


async def api_ha_language(request):
    """Limba sistemului din Home Assistant (GET /api/config → "language"); rezervă pentru detectarea automată."""
    return web.json_response({"language": await ha_language()})


# proprietatea `phase` (siid 3, piid 2): după specificația MIoT a plitei, 0 = nu gătește, deci primul pas e 1.
# (1.0.2 presupunea 0; de confirmat pe plită.)
PHASE_BASE = 1
LOOP_MAPPING = {
    "menu": {"siid": 3, "piid": 1}, "status": {"siid": 2, "piid": 1}, "temp": {"siid": 3, "piid": 7},
    "phase": {"siid": 3, "piid": 2}, "target_temp": {"siid": 3, "piid": 8},
    "fire_gears": {"siid": 3, "piid": 9},     # treapta de foc folosită acum (0–99), după specificația MIoT
    "heat": {"siid": 2, "piid": 7},           # treapta setată (heat-level, 0–99)
    # pentru jurnalul de gătit
    "left": {"siid": 2, "piid": 5}, "working": {"siid": 2, "piid": 6},
    "step_time": {"siid": 3, "piid": 10}, "error_code": {"siid": 3, "piid": 13},
}
DIAG_MAPPING = {"runstatus": {"siid": 3, "piid": 32}, "cookingdatatab": {"siid": 3, "piid": 29}}


async def diag_capture(entity, props):
    """Salvează valorile nedocumentate runstatus / cookingdatatab când se schimbă, cu contextul citirii.
    Specificația nu descrie modul bobinelor; aceste date ne pot ajuta să-l aflăm."""
    try:
        raw = await ha.service("xiaomi_miot", "get_properties", {"entity_id": entity,
                               "mapping": DIAG_MAPPING, "throw": False}) or {}
    except Exception as e:
        log(f"raw data read failed: {e}")
        return
    vals = {k: raw.get(k) for k in DIAG_MAPPING}
    if _diag["last"] and _diag["last"]["values"] == vals:
        return
    entry = {"t": int(time.time()), "values": vals,
             **{k: props.get(k) for k in ("phase", "temp", "fire_gears", "heat", "target_temp")}}
    _diag["last"] = entry
    changes = (jload("diag.json", []) + [entry])[-300:]
    jsave("diag.json", changes)


async def finish_guard_loop(app):
    """Citește plita în fundal (și cu interfața închisă).

    1. Pasul „boost” (putere fixă până la o temperatură): când senzorul atinge temperatura, trimit
       „pasul următor”; dacă e ultimul pas, opresc gătitul. Plita are timpul maxim ca rezervă.
    2. Siguranță: un program care se termină cu „până la temperatură” trebuie să se oprească când
       temperatura e atinsă. Dacă plita continuă să încălzească, trimit oprirea gătitului.
    3. Notificări: la trecerea la pasul următor și la terminarea programului (oricare program, și cele din fabrică).
    Fiecare comandă cere două citiri consecutive, ca să nu reacționez la o valoare izolată.
    """
    hits, key, done = 0, None, set()
    prev = None      # (status, phase, menu) la citirea anterioară reușită
    saved_at = diag_at = 0
    while True:
        cooking_now = prev is not None and prev[0] in COOKING
        await asyncio.sleep(max(1, min(refresh_seconds(), 3)) if cooking_now else 5)
        try:
            meta = jload("meta.json", {})
            opt = load_options()
            if not opt.get("device_entity"):
                prev = None
                continue
            props = await ha.service("xiaomi_miot", "get_properties", {"entity_id": opt["device_entity"],
                "mapping": LOOP_MAPPING, "throw": False}) or {}
            status = props.get("status")
            if not isinstance(status, int):
                cur = _sess["cur"]
                if cur and time.time() - cur["last"] > SESSION_GAP:
                    session_end("no_answer", cur["last"])
                continue          # plita n-a răspuns: păstrez starea anterioară, nu trimit nimic
            t_now = props.get("temp")
            history_add(props, float(t_now) if isinstance(t_now, (int, float)) else None)
            try:
                session_track(props, float(t_now) if isinstance(t_now, (int, float)) else None,
                              prof.decode_menu(props.get("menu") or ""))
            except Exception as e:
                log(f"cooking log failed: {e}")
            if time.time() - saved_at > 60:
                saved_at = time.time()
                history_save()
                session_persist()
            if status in COOKING and time.time() - diag_at > 15:
                diag_at = time.time()
                await diag_capture(opt["device_entity"], props)
            m = prof.decode_menu(props.get("menu") or "")
            steps = meta.get(str(m["menu_id"])) if m else None
            temp, phase = props.get("temp"), props.get("phase")

            # --- notificări ---
            if prev is not None:
                was, now = prev[0] in COOKING, status in COOKING
                if was and now and isinstance(phase, int) and isinstance(prev[1], int) and phase > prev[1]:
                    await notify_event("step", m and m["name"], steps, phase, temp)
                elif was and not now:
                    await notify_event("end", (m and m["name"]) or prev[2], steps, None, temp)
            prev = (status, phase, m and m["name"])

            # --- comenzi către plită ---
            if status != 2 or not steps or not isinstance(temp, (int, float)):
                hits, key = 0, None
                if status != 2:
                    done.clear()       # programul s-a terminat sau e în pauză: o nouă pornire începe curat
                continue
            # Un program cu un singur pas (ex. doar „putere până la temperatură” = tip 1 pe plită) are mereu pasul 0,
            # oricum ar raporta plita `phase` (la tipul 1 nu știm sigur dacă raportează 1 sau 0).
            if len(steps) == 1:
                idx = 0
            else:
                idx = phase - PHASE_BASE if isinstance(phase, int) else None
            cur = steps[idx] if idx is not None and 0 <= idx < len(steps) else None
            action, why = None, ""
            if cur and cur["type"] == "boost" and temp >= cur["temp"]:
                last = idx == len(steps) - 1
                action = "cancel" if last else "next"
                why = f"step {idx + 1} '{m['name']}' reached {temp} °C (target {cur['temp']} °C)"
            elif steps[-1]["type"] == "heat" and temp >= steps[-1]["temp"]:
                only_heat = all(x["type"] == "heat" for x in steps)
                if only_heat or (idx is not None and idx >= len(steps) - 1):
                    action = "cancel"
                    why = f"safety stop: '{m['name']}' reached {temp} °C (target {steps[-1]['temp']} °C, phase {phase})"
            k = (m["menu_id"], phase, action)
            if not action or k in done:
                hits, key = 0, None
                continue
            hits = hits + 1 if key == k else 1
            key = k
            if hits >= 2:      # confirmat la două citiri consecutive
                log(why + (" -> next step" if action == "next" else " -> stop"))
                session_note("cmd", "next step" if action == "next" else "stop", "auto")
                await ha.service("xiaomi_miot", "call_action", {"entity_id": opt["device_entity"], "siid": 3,
                    "aiid": 8 if action == "next" else 4,
                    "params": [INFORMATION, f"uid_{opt['xiaomi_user_id']}"], "throw": False})
                done.add(k)    # aceeași comandă nu se repetă pentru același pas
                hits, key = 0, None
                _cache["data"] = None
                await asyncio.sleep(2)
        except Exception as e:
            log(f"end-of-program check failed: {e}")


async def api_config(request):
    o = load_options()
    return web.json_response({"device_entity": o.get("device_entity"),
                              "temperature_entity": o.get("temperature_entity"),
                              "has_user_id": bool(o.get("xiaomi_user_id")), "max_steps": prof.MAX_STEPS,
                              "phase_base": PHASE_BASE})


async def index(request):
    return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})


@web.middleware
async def errors(request, handler):
    lang = request.headers.get("X-Lang") or jload("settings.json", {}).get("lang") or "en"
    _lang.set(lang if lang in LANGS else "en")
    try:
        return await handler(request)
    except web.HTTPException as e:
        if e.status >= 400:
            return web.json_response({"error": e.text}, status=e.status)
        raise
    except HAError as e:
        return web.json_response({"error": str(e)}, status=502)
    except Exception as e:
        log(f"internal error: {e!r}")
        return web.json_response({"error": tr("Eroare internă: {e}", e=e)}, status=500)


async def on_startup(app):
    await ha.start()
    await detect_entities()
    history_load()
    session_restore()
    app["guard_task"] = asyncio.create_task(finish_guard_loop(app))
    o = load_options()
    log(f"started: HA_URL={HA_URL}, token={'yes' if TOKEN else 'MISSING'}, hob={o.get('device_entity') or '-'}, "
        f"temperature={o.get('temperature_entity') or '-'}, user_id={'yes' if o.get('xiaomi_user_id') else 'MISSING'}, "
        f"languages={len(LANGS)}, cooking log={LOG_DIR}")


async def on_cleanup(app):
    app["guard_task"].cancel()
    history_save()
    session_persist()
    if ha.session:
        await ha.session.close()


def make_app():
    app = web.Application(middlewares=[errors])
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    app.router.add_get("/", index)
    app.router.add_get("/api/config", api_config)
    app.router.add_get("/api/state", api_state)
    app.router.add_get("/api/programs", api_programs)
    app.router.add_post("/api/programs", api_save_program)
    app.router.add_delete("/api/programs/{pid}", api_delete_program)
    app.router.add_post("/api/preview", api_preview)
    app.router.add_post("/api/write", api_write)
    app.router.add_post("/api/delete_slot", api_delete_slot)
    app.router.add_post("/api/action", api_action)
    app.router.add_get("/api/settings", api_settings)
    app.router.add_post("/api/settings", api_settings)
    app.router.add_get("/api/ha_language", api_ha_language)
    app.router.add_get("/api/notify_targets", api_notify_targets)
    app.router.add_get("/api/history", api_history)
    app.router.add_get("/api/diag", api_diag)
    app.router.add_get("/api/logs", api_logs)
    app.router.add_get("/api/logs/{day}/{kind}.csv", api_log_file)
    app.router.add_post("/api/notify_test", api_notify_test)
    app.router.add_static("/i18n", STATIC / "i18n")
    app.router.add_static("/fonts", STATIC / "fonts")
    return app


if __name__ == "__main__":
    web.run_app(make_app(), host="0.0.0.0", port=int(os.environ.get("PORT", 8099)))
