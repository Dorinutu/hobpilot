# HobPilot – ghid de instalare (română)

HobPilot este o aplicație pentru Home Assistant (numită „add-on” înainte de versiunea 2026.2). Cu ea creezi
programe de gătit cu mai mulți pași pentru plita **Xiaomi Mijia Induction Cooker 2** (`chunmi.ihcooker.v2`)
și le scrii direct în memoria plitei. Proiect neoficial, fără legătură cu Xiaomi.

<a href="https://revolut.me/dimitrie_h"><img src="images/donate.png" alt="Susține HobPilot: donează cu cardul, Apple Pay sau Revolut" width="239"></a>

## De ce ai nevoie

| Cerință | De ce |
|---|---|
| Home Assistant **OS** sau **Supervised** | Aplicațiile rulează doar unde există Supervisor. Instalările Container și Core nu pot rula aplicații. |
| Arhitectură `aarch64`, `amd64` sau `armv7` | Raspberry Pi 3/4/5, PC-uri x86-64, majoritatea mini-PC-urilor. |
| Plita `chunmi.ihcooker.v2` | Singurul model pentru care HobPilot a fost făcut și testat. |
| Plita adăugată în aplicația **Mi Home / Xiaomi Home** și conectată la Wi-Fi | Integrarea ia cheia plitei din contul tău Xiaomi. |
| **Marketplace** (Home Assistant 2026.11+) sau **HACS** (versiuni mai vechi) | Pentru instalarea integrării Xiaomi Miot. |
| Integrarea **Xiaomi Miot** ([al-one/hass-xiaomi-miot](https://github.com/al-one/hass-xiaomi-miot)) | HobPilot comunică cu plita prin acțiunile ei `xiaomi_miot.get_properties` și `xiaomi_miot.call_action`. |
| ID-ul numeric al contului Xiaomi | Plita îl cere la fiecare program scris. |
| Internet **la instalare** | Home Assistant construiește aplicația pe aparatul tău. Descarcă imaginea de bază oficială Home Assistant și două pachete Alpine Linux (`python3`, `py3-aiohttp`). |

## Pasul 1 – Plita în aplicația Mi Home
1. Instalează **Mi Home / Xiaomi Home** pe telefon și intră în contul Xiaomi.
2. Adaugă plita și conecteaz-o la aceeași rețea Wi-Fi ca Home Assistant.
3. Reține **regiunea serverului** (țara/regiunea) folosită de aplicație; o găsești în setările aplicației. Plitele vândute pentru China
   continentală sunt de obicei pe serverul **China**. Îți trebuie aceeași regiune la pasul următor.

## Pasul 2 – Integrarea Xiaomi Miot
1. Instalează integrarea:
   - **Home Assistant 2026.11 sau mai nou:** **Setări → Marketplace**, caută **Xiaomi Miot**.
     Dacă nu apare, folosește **Add from link** cu `al-one/hass-xiaomi-miot`.
   - **Versiuni mai vechi:** instalează HACS (<https://hacs.xyz>), apoi caută **Xiaomi Miot** în HACS.
2. Descarc-o și **repornește Home Assistant**.
3. **Setări → Dispozitive și servicii → Adaugă integrare → Xiaomi Miot**.
4. Alege adăugarea dispozitivelor **din contul Xiaomi**, autentifică-te și selectează **aceeași regiune** ca în Mi Home.
5. La modul de conectare alege **Local** (sau **Auto**). Plita trebuie să răspundă în rețeaua locală.
6. Verifică dacă plita apare ca dispozitiv și are entitățile `switch.*_switch_status` și `sensor.*_temperature`
   (de exemplu `switch.chunmi_v2_xxxx_switch_status`).

## Pasul 3 – ID-ul contului Xiaomi
În aplicația Mi Home deschide **Profil**. ID-ul contului apare de obicei sub numele tău
(de exemplu `1234567890`); denumirile meniurilor pot diferi puțin de la o versiune la alta. Introdu doar cifrele.

## Pasul 4 – Instalarea HobPilot
1. **Setări → Aplicații → Instalează aplicație**, apoi **⋮ (dreapta sus) → Depozite (Repositories)**.
   Înainte de versiunea 2026.2, calea era **Setări → Add-ons → Add-on Store**.
2. Adaugă adresa `https://github.com/Dorinutu/hobpilot` și închide fereastra.
3. Caută **HobPilot** în listă și apasă **Instalează**. Prima instalare construiește aplicația pe aparatul tău
   și poate dura câteva minute pe un Raspberry Pi.
4. În fila **Configurare**, completează `xiaomi_user_id`.
5. Înapoi în **Info**: apasă **Pornește** și activează **Arată în bara laterală**.
6. Deschide **HobPilot** din bara laterală. Plita este detectată automat. Dacă nu e detectată, verifică fila **Jurnal**.

## Setări

| Setare | Obligatorie | Exemplu | Ce face |
|---|---|---|---|
| `xiaomi_user_id` | da | `1234567890` | ID-ul numeric al contului Xiaomi. |
| `device_entity` | nu | `switch.chunmi_v2_xxxx_switch_status` | Comutatorul plitei din Xiaomi Miot. Gol = detectare automată. |
| `temperature_entity` | nu | `sensor.chunmi_v2_xxxx_temperature` | Senzorul de temperatură. Gol = detectare automată. Se folosește doar dacă temperatura nu se poate citi direct de la plită. |

## Utilizare
- **Program**: construiești pașii, dai un nume, alegi poziția (2–8) și apeși **Scrie pe plită**.
  - Plita **inserează** programul pe poziția aleasă, iar cele de dedesubt coboară o poziție.
  - Când memoria e plină, programul de pe poziția 8 iese din memorie. HobPilot cere confirmare înainte.
  - Pe ecran apar cel mult 10 caractere din nume. Literele pe care plita nu le poate afișa sunt simplificate (`ș` → `s`) sau omise.
- **Pornire**: rotești butonul plitei până la program și apeși butonul plitei. Plita nu acceptă pornire de la distanță.
- **Bibliotecă**: programele salvate.
- **Plita acum**: temperatura live, memoria plitei, pauză/reia/pasul următor/oprire și cât de des se citește plita (1–30 s).
- **Limba**: implicit, interfața folosește limba din profilul tău Home Assistant. Din meniul din dreapta sus
  poți alege oricare dintre cele 44 de limbi. **Automat** revine la limba din Home Assistant.

## Rețea, confidențialitate și ce instalează
- HobPilot vorbește **doar cu Home Assistant** (prin API-ul Supervisor). Cu plita vorbesc Home Assistant și integrarea Xiaomi Miot.
- Interfața nu încarcă nimic de pe internet. Fontul este inclus în aplicație.
- Nu există telemetrie și nu există conturi. Programele și setările stau în folderul `/data` al aplicației
  și intră în backup-urile Home Assistant.
- În container sunt doar imaginea de bază oficială Home Assistant, `python3` și `py3-aiohttp`.
- Permisiuni: `homeassistant_api` (pentru acțiunile Xiaomi Miot și citirea stărilor) și `ingress`
  (pentru interfața din Home Assistant). Nu folosește rețeaua gazdei și nici mod privilegiat.

## Probleme frecvente

| Simptom | Ce verifici |
|---|---|
| „Nu am găsit plita” | Xiaomi Miot e configurată și plita apare ca dispozitiv? Altfel completează manual `device_entity`. |
| „Completează xiaomi_user_id” | Pune ID-ul în **Configurare** și repornește aplicația. |
| „Home Assistant a răspuns 4xx/5xx …” | Vezi fila **Jurnal**. La eroarea `401`, repornește aplicația și verifică în jurnal că linia care începe cu `started` conține `token=yes`. Eroarea `500` de la `xiaomi_miot` înseamnă de obicei că plita e offline sau nu e în mod local. |
| Programul e scris, dar nu apare pe plită | Oprește și pornește plita o dată, apoi verifică memoria în **Plita acum**. Verifică și regiunea serverului din integrare. |
| Temperatura se actualizează greu | Scade intervalul de citire în **Plita acum** (2–5 s merge de obicei bine în mod local). |
| Interfața e în altă limbă | Alege **Automat** sau limba dorită din meniul din dreapta sus. |

## Limitări cunoscute
- Este suportat doar modelul `chunmi.ihcooker.v2`.
- Programele nu pot fi pornite de la distanță; plita pornește doar din butonul fizic.
- Puterea nu poate fi schimbată din exterior cât timp plita gătește.
- Poziția 1 este rezervată modului Manual al plitei.

## Dezinstalare
Oprește și dezinstalează aplicația din **Setări → Aplicații**. Programele deja scrise rămân în memoria plitei
până le ștergi (din HobPilot, înainte de dezinstalare, sau din aplicația Mi Home).

## Siguranță și licență
Nu lăsa plita nesupravegheată și testează fiecare program nou cu apă. Folosești software-ul pe propriul risc.

HobPilot este sub licența PolyForm Noncommercial 1.0.0: gratuit pentru orice uz necomercial.
Pentru uz comercial (vânzare, includere într-un produs sau într-un serviciu plătit) scrie la dimitrie.handragel@gmail.com.
Fontul Archivo își păstrează licența proprie (SIL OFL 1.1).

Dacă vrei să susții dezvoltarea, poți dona cu cardul, Apple Pay sau Revolut: **[revolut.me/dimitrie_h](https://revolut.me/dimitrie_h)**.
