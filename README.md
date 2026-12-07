# PCLP_3_SLM_Parser

Parser local (100% offline) de telemetrie de rețea și consolă de diagnosticare dezvoltată în Python (`Tkinter`), alimentată de un model lingvistic ultra-mic (**SmolLM-135M-Instruct**, cuantizat Q8_0 GGUF) rulat prin `llama.cpp` (`llama-server`) cu **decodare constrânsă de gramatică (JSON Schema)**.

---

## Arhitectură și Flux de Lucru în 4 Etape

Aplicația respectă o arhitectură modulară, decuplată, care separă colectarea datelor din sistemul de operare, inferența SLM, interpretarea diagnostică, persistența SQLite și interfața grafică:

1. **Etapa 1 — Comanda Terminal (`src/collector.py`):** Execută exclusiv comenzi de diagnosticare de rețea permise (`ping`, `traceroute`, `ifconfig` / `ip addr`, `ss`) în mod sigur prin `subprocess.run` (fără `shell=True`, cu validarea adresei țintă prin expresie regulată) și afișează prompt-ul exact din shell, codul de ieșire și durata execuției.
2. **Etapa 2 — Ieșirea Brută (`stdout / stderr`):** Afișează textul neformatat capturat din terminal într-un panou editabil, permițând atât încărcarea de fișiere `.txt` / `.log`, cât și re-parsarea manuală a textului modificat.
3. **Etapa 3 — `llama-server` și Motorul SLM (`src/engine.py`, `src/schema.py`):** Gestionează automat procesul local `llama-server` (`127.0.0.1:9931`, `-c 4096`) și impune contractul `TELEMETRY_JSON_SCHEMA` (cu limite `maxLength` și `maxItems`) direct la nivelul eșantionării tokenilor — eliminând nevoia de antrenare suplimentară (*fine-tuning*) și garantând un răspuns JSON valid.
4. **Etapa 4 — Interpretare Diagnostică, Tabel și Persistență (`src/interpreter.py`, `src/storage.py`, `src/gui.py`):**
   * Generează determinist un rezumat diagnostic ușor de înțeles care explică starea conexiunii, numărul de hop-uri, interfețele active/inactive sau socket-urile deschise.
   * Afișează înregistrările extrase sub formă de tabel structurat și JSON formatat.
   * Salvează automat toate rulările într-o bază de date locală SQLite (`data/telemetry.db`) cu filtrare rapidă și export într-un singur click în format **JSON** sau **CSV**.

---

## Structura Depozitului

```text
PCLP_3_SLM_Parser/
├── main.py                      # Punctul de intrare și închiderea curată a subprocesului
├── setup.sh                     # Descarcă modelul SmolLM-135M GGUF și compilează llama-server
├── requirements.txt             # Dependențe Python (requests, pytest)
├── pyproject.toml               # Configurare pytest (pythonpath și testpaths)
├── src/
│   ├── collector.py             # Colector sigur pentru comenzi OS de rețea (allow-list)
│   ├── schema.py                # Contractul JSON Schema și validarea intrărilor
│   ├── engine.py                # Gestionarea subprocesului llama-server și client HTTP
│   ├── interpreter.py           # Generator determinist de rezumat diagnostic
│   ├── storage.py               # Strat de persistență și interogare SQLite3
│   ├── controller.py            # Orchestrarea fluxului între GUI, collector, SLM și DB
│   └── gui.py                   # Interfața grafică Tkinter în 4 etape (dark terminal)
├── tests/
│   └── test_pipeline.py         # Suite de teste automate pytest
├── docs/
│   ├── Documentatie_proiect.tex # Documentația tehnică completă (sursă LaTeX)
│   └── Documentatie_proiect.pdf # Documentația tehnică compilată (PDF)
└── data/
    └── sample_dumps/            # Exemple de capturi brute de telemetrie
```

---

## Instalare și Configurare

### 1. Compilarea `llama.cpp` și Descărcarea Modelului
Rulați scriptul de configurare automată pentru a compila `llama-server` în `bin/` și a descărca `smollm-135m-instruct-add-basics-q8_0.gguf` în `models/`:

```bash
chmod +x setup.sh
./setup.sh
```

*(Opțional)* Asigurați-vă că utilitarele standard de rețea sunt instalate pe sistem:
```bash
sudo apt update && sudo apt install -y iputils-ping traceroute net-tools iproute2
```

### 2. Configurarea Mediului Python
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## Utilizare și Verificare

### Rularea Testelor Automate
```bash
source .venv/bin/activate
pytest -v
```

### Pornirea Aplicației Desktop
```bash
source .venv/bin/activate
python main.py
```

1. Apăsați oricare dintre butoanele rapide (**`▶ PING HOST`**, **`▶ TRACEROUTE`**, **`▶ INTERFACES`**, **`▶ OPEN SOCKETS`**) sau **`📂 LOAD FILE & PARSE`**.
2. Urmăriți comanda executată, ieșirea brută din terminal, metricile de generare `SmolLM-135M`, rezumatul diagnostic, tabelul structurat și istoricul salvat în SQLite.
3. Exportați rezultatele oricând folosind **`💾 EXPORT JSON`** sau **`📋 EXPORT CSV`**.

---

## Documentație Tehnică

Documentația completă a proiectului (inclusiv diagrama de arhitectură, contractul JSON Schema, structura bazei de date SQLite și scenariile de acceptare GUI) este disponibilă în [`docs/Documentatie_proiect.pdf`](docs/Documentatie_proiect.pdf), alături de codul sursă LaTeX [`docs/Documentatie_proiect.tex`](docs/Documentatie_proiect.tex).
