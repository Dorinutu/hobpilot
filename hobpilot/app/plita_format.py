"""Programe pentru plita Xiaomi Mijia Induction Cooker 2 (chunmi.ihcooker.v2).

Format determinat în scop de interoperabilitate și verificat pe programe create de utilizator:
  184 octeți = antet 28 + 16 pași x 9 + 10 octeți zero + CRC-16/XMODEM

Pas (9 octeți): [flag, 0x80|ore, minute, temp1, temp2, putere, 0x14, 0x14, 0x14]
  c0 0x80|h m  c8 b9 P   -> putere fixă P pentru timpul dat
  d8 0x80|h m  T  T  P   -> încălzește cu puterea P până atinge T °C (timpul = maxim), apoi trece mai departe
  48 ff    ff  e6 T  P   -> menține T °C până la final (ca în modul Temperature din aplicație)
  20 00    00  d2 b9 00  -> sfârșit

Pasul „boost” (putere fixă până la o temperatură, urmărit de HobPilot) se scrie pe plită ca un pas
cu putere fixă, cu timpul maxim drept durată; serverul trimite „pasul următor” când senzorul atinge
temperatura (plita ignoră puterea aleasă în pasul „heat”). Dacă serverul nu rulează, plita trece mai
departe la expirarea timpului.
"""
import unicodedata

TAIL = bytes([0x14, 0x14, 0x14])
END = bytes([0x20, 0x00, 0x00, 0xD2, 0xB9, 0x00]) + TAIL
MAX_STEPS = 12


def crc16(data: bytes) -> int:
    c = 0
    for x in data:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) if c & 0x8000 else (c << 1)
    return c & 0xFFFF


def _clamp(v, lo, hi):
    return max(lo, min(hi, int(v)))


def fire_phase(power, minutes):
    return bytes([0xC0, 0x80 | (minutes // 60), minutes % 60, 0xC8, 0xB9, power]) + TAIL


def heat_phase(temp, power, max_minutes):
    return bytes([0xD8, 0x80 | (max_minutes // 60), max_minutes % 60, temp, temp, power]) + TAIL


def hold_phase(temp, power):
    return bytes([0x48, 0xFF, 0xFF, 0xE6, temp, power]) + TAIL


class ProgramError(ValueError):
    """Mesajul e un șablon în română; `kw` completează câmpurile (serverul îl traduce)."""
    def __init__(self, template, **kw):
        super().__init__(template.format(**kw))
        self.template, self.kw = template, kw


def normalize_steps(steps):
    """Validează pașii și întoarce lista curată."""
    if not steps:
        raise ProgramError("Programul nu are niciun pas.")
    if len(steps) > MAX_STEPS:
        raise ProgramError("Programul poate avea cel mult {n} pași.", n=MAX_STEPS)
    out = []
    for i, s in enumerate(steps):
        t = s.get("type")
        if t == "fire":
            out.append({"type": "fire", "power": _clamp(s.get("power", 50), 1, 99),
                        "minutes": _clamp(s.get("minutes", 10), 1, 480)})
        elif t == "heat":
            out.append({"type": "heat", "temp": _clamp(s.get("temp", 100), 40, 190),
                        "power": _clamp(s.get("power", 99), 1, 99),
                        "max_minutes": _clamp(s.get("max_minutes", 30), 1, 120)})
        elif t == "boost":
            out.append({"type": "boost", "temp": _clamp(s.get("temp", 100), 40, 190),
                        "power": _clamp(s.get("power", 99), 1, 99),
                        "max_minutes": _clamp(s.get("max_minutes", 30), 1, 120)})
        elif t == "hold":
            if i != len(steps) - 1:
                raise ProgramError("„Menține temperatura” poate fi doar ultimul pas.")
            out.append({"type": "hold", "temp": _clamp(s.get("temp", 95), 40, 190),
                        "power": _clamp(s.get("power", 45), 1, 99),
                        "minutes": _clamp(s.get("minutes", 30), 1, 480)})
        else:
            raise ProgramError("Tip de pas necunoscut: {t}", t=t)
    return out


def build(steps, menu_id, index=8):
    steps = normalize_steps(steps)
    phases = []
    timed = 0
    for s in steps:
        if s["type"] == "fire":
            phases.append(fire_phase(s["power"], s["minutes"]))
            timed += s["minutes"]
        elif s["type"] == "boost":
            phases.append(fire_phase(s["power"], s["max_minutes"]))
            timed += s["max_minutes"]
        elif s["type"] == "heat":
            phases.append(heat_phase(s["temp"], s["power"], s["max_minutes"]))
        else:
            phases.append(hold_phase(s["temp"], s["power"]))
            timed += s["minutes"]
    types = {"fire" if s["type"] == "boost" else s["type"] for s in steps}   # pe plită, „boost” e putere fixă
    if types <= {"fire"}:
        rtype = 1 if len(steps) == 1 else 2
    elif steps[-1]["type"] == "hold" and "fire" not in types:
        rtype = 3        # mod temperatură, ca în aplicație: încălzește, apoi menține
    else:
        rtype = 2        # program cu pași; se oprește după ultimul pas (inclusiv după o încălzire)
    timed = max(1, min(timed, 255 * 60))

    h = bytearray(28)
    h[0], h[1], h[2] = 0x03, 0x08, _clamp(index, 0, 9)
    h[3:7] = int(menu_id).to_bytes(4, "big")
    h[7] = 0xE1
    h[8], h[9] = timed // 60, timed % 60
    h[10], h[11] = 0x04, 0x00
    h[18] = rtype
    h[19] = 0x01
    h[20] = 0x01
    body = bytearray()
    for p in phases:
        body += p
    used = len(phases)
    if steps[-1]["type"] != "hold":   # pasul „menține” se termină singur, fără marcaj de sfârșit
        body += END
        used += 1
    for i in range(used, 14):
        body += bytes([0x00, 0x80, 0x00, 0xC8, 0xB9, 0x5A if i <= 4 else 0x46]) + TAIL
    body += bytes([0x40, 0xFF, 0xFF, 0xC8, 0xB9, 0x32]) + TAIL
    body += bytes(9)
    data = bytes(h) + bytes(body) + bytes(10)
    assert len(data) == 182
    return (data + crc16(data).to_bytes(2, "big")).hex()


# litere latine fără descompunere Unicode, transcrise manual
_LATIN = {"ı": "i", "İ": "I", "ß": "ss", "ẞ": "SS", "œ": "oe", "Œ": "OE", "æ": "ae", "Æ": "AE", "ø": "o", "Ø": "O",
          "đ": "d", "Đ": "D", "ł": "l", "Ł": "L", "þ": "th", "Þ": "Th", "ð": "d", "Ð": "D", "ħ": "h", "Ħ": "H",
          "ŋ": "ng", "Ŋ": "NG", "ŀ": "l", "Ŀ": "L"}


def clean_name(name, limit=10, fallback="Program"):
    """Numele pentru ecranul plitei: cel mult `limit` caractere, codate GBK (setul plitei).

    Literele latine sunt aduse la ASCII (ș -> s, ứ -> u, ß -> ss), ca până acum.
    Alte scrieri rămân neschimbate dacă GBK le conține (chineză, kana, chirilică, greacă);
    ce nu poate fi codat deloc (de ex. hangul, thailandeză) se omite. Dacă nu rămâne nimic: `fallback`.
    """
    def gbk_ok(t):
        try:
            t.encode("gbk")
            return True
        except UnicodeEncodeError:
            return False

    out = ""
    for c in unicodedata.normalize("NFC", name or ""):
        latin = "LATIN" in unicodedata.name(c, "")
        if c in _LATIN:
            c = _LATIN[c]
        elif (latin and ord(c) > 127) or not gbk_ok(c):
            c = "".join(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x))
            c = "".join(x for x in c if gbk_ok(x) and not ("LATIN" in unicodedata.name(x, "") and ord(x) > 127))
        for x in c:
            if len(out) >= limit or len((out + x).encode("gbk")) > limit * 2:
                break
            out += x
    out = " ".join(out.split())
    return out or fallback


def gbk_name(name):
    return clean_name(name).encode("gbk").hex() + "00"


def decode_menu(hexstr):
    """Proprietatea `menu` (siid 3, piid 1): poziție, id, nume GBK."""
    try:
        b = bytes.fromhex(hexstr)
        name = b[5:].split(b"\x00")[0].decode("gbk", errors="replace")
        return {"slot": b[0], "menu_id": int.from_bytes(b[1:5], "big"), "name": name}
    except Exception:
        return None


def decode_slots(hexstr):
    """custom_details (siid 3, piid 12): 8 poziții x 4 octeți cu id-ul programului."""
    try:
        b = bytes.fromhex(hexstr)
    except Exception:
        return []
    return [int.from_bytes(b[i:i + 4], "big") for i in range(0, min(len(b), 32), 4)]
