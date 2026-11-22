# PCLP_3_SLM_Parser — Parser de Telemetrie de Rețea bazat pe SLM și Decodare Constrânsă de Gramatică

Aplicație desktop locală pentru extragerea și structurarea datelor din ieșirile nestructurate ale comenzilor de diagnosticare de rețea (`traceroute`, `ping`, `ifconfig`, `ss`) în format JSON validat determinist, utilizând un model de limbaj de dimensiuni foarte reduse (`SmolLM-135M-Instruct`, cuantizat Q8_0 GGUF) rulat local prin `llama.cpp`.

---

## Progresul Curent

* **Infrastructură Locală de Inferență și Compilare (`setup.sh`):** Automatizarea descărcării modelului `smollm-135m-instruct-add-basics-q8_0.gguf` (~139 MB) și a compilării locale din surse pentru `llama-server` și `llama-cli` (`ggml-org/llama.cpp`) în directoarele izolate `models/` și `bin/` (excluse din Git).
* **Arhitectură Decuplată (`src/`):** Separarea strictă între stratul de prezentare (`src/gui.py`) și logica de control și validare a datelor (`src/controller.py`), folosind funcții, module și clase cu rol bine definit.
* **Interfață Grafică Desktop (`Tkinter` / `ttk`):** Implementarea ferestrei principale cu panouri divizate pentru încărcarea fișierelor `.txt`/`.log`, selectarea tipului de comandă, vizualizarea tabelară (`Treeview`) a rezultatelor, inspecția JSON-ului formatat, filtrarea istoricului și exportul datelor.
* **Igiena Depozitului Git:** Configurarea `.gitignore` și `requirements.txt` astfel încât mediul virtual `.venv`, binarele C++ compilate și fișierele GGUF să nu încarce istoricul Git și să poată fi recreate local pe orice stație de lucru.

---

## Scopul Curent (Conformitate PCLP 2026–2027)

Aplicația acoperă cerințele arhitecturale și funcționale impuse de catalogul proiectelor PCLP:

1. **Trei Operații Semnificative într-un Flux Utilizabil:**
   * **Ingestie și Validare:** Încărcarea dump-urilor brute din fișiere sau introducerea directă în interfață, cu respingerea explicită a intrărilor goale sau care depășesc limita de context.
   * **Extragere Constrânsă de Gramatică:** Transformarea textului nestructurat din terminal în obiecte JSON tipizate prin mascarea tokenilor la nivel de eșantionare (JSON Schema).
   * **Persistență, Filtrare și Export:** Salvarea sesiunilor procesate, căutarea în istoricul rulărilor după comandă sau conținut și exportul înregistrărilor în fișiere `.json`.
2. **Execuție 100% Locală:** Rularea complet offline pe CPU, fără dependență de API-uri cloud sau servicii externe plătite.

---

## Planuri Viitoare

1. **Integrarea Motorului `llama-server` (`src/engine.py`):**
   * Înlocuirea simulatorului determinist din controller cu un manager de subprocese (`subprocess`) care pornește și oprește automat `./bin/llama-server` pe `127.0.0.1:9931`.
   * Impunerea strictă a schemei JSON prin endpoint-ul `/v1/chat/completions` (`response_format: json_schema`) pentru a garanta sintaxa validă a ieșirii generate de `SmolLM-135M`.
2. **Strat de Persistență SQLite (`src/storage.py`):**
   * Migrarea istoricului din memorie într-o bază de date locală `data/telemetry.db` (`sqlite3`) care stochează marcajul temporal, tipul comenzii, textul brut, JSON-ul validat și latența inferenței (ms).
3. **Suită de Teste Automate (`tests/test_pipeline.py`):**
   * Implementarea a minimum 5 teste automate (`pytest`) pentru validarea intrărilor invalide/goale, conformitatea schemei JSON, operațiile de citire/scriere în SQLite, filtrarea istoricului și gestionarea erorilor de comunicare cu serverul.
4. **Documentație și Scenarii de Testare GUI:**
   * Redactarea fișierului `Documentatie_proiect.docx` și a listei de scenarii de acceptare pentru interfața grafică în vederea evaluării la laborator.

---

## Rulare Rapidă (Configurare Locală)

```bash
# 1. Clonarea depozitului
git clone git@github.com:Bogdan-Duda/PCLP_3_SLM_Parser.git
cd PCLP_3_SLM_Parser

# 2. Descărcarea modelului SmolLM-135M și compilarea locală a llama.cpp
chmod +x setup.sh && ./setup.sh

# 3. Crearea mediului virtual și instalarea dependențelor Python
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 4. Pornirea interfeței grafice
python main.py
