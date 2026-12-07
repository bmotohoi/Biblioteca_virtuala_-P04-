# Biblioteca Virtuală (P04) — Proiect PCLP3

Aplicație desktop dezvoltată în Python pentru administrarea unei biblioteci virtuale. Oferă gestiunea completă a catalogului de cărți cu persistență în SQLite, căutare avansată tolerantă la greșeli de tastare, urmărirea împrumuturilor și a termenelor de returnare, statistici în timp real, backup/restaurare JSON și integrare cu API-ul extern **Open Library**.

---

## Arhitectura și structura proiectului

Aplicația este structurată modular, pe principii OOP, cu separare clară între modelul de date, stratul de persistență, logica de business și interfața grafică:

```text
Biblioteca_virtuala_-P04-/
├── main.py              # Punctul de intrare: inițializează baza de date și pornește GUI-ul
├── gui.py               # Interfața grafică OOP (CustomTkinter + ttk.Treeview)
├── models.py            # Clasa Carte, validări stricte și ierarhia de excepții custom
├── backend.py           # Clasa CatalogDB: SQLite, CRUD, căutare fuzzy/fără diacritice, JSON
├── services.py          # Clasa ServiciuBiblioteca: împrumuturi, returnări, prelungiri, alerte, statistici
├── import_api.py        # Integrare API extern Open Library (descărcare și import bulk)
├── test_backend.py      # 8 teste unitare pentru baza de date, validări, căutare și JSON
├── test_services.py     # 9 teste unitare pentru împrumuturi, întârzieri și statistici
├── requirements.txt     # Dependențele externe ale proiectului
├── .gitignore           # Excluderi pentru fișiere locale (.venv, *.db, __pycache__)
└── README.md            # Documentația proiectului
```

---

## Funcționalități implementate

### 1. Catalog și operații CRUD
- Adăugare cărți noi (cu generare/sugerare automată a următorului ID disponibil), editare selectivă, ștergere cu confirmare și vizualizare completă.
- Validare strictă a datelor la creare și actualizare (`models.py`: câmpuri obligatorii, an publicare între `1450` și `2100`) și excepții dedicate (`LibraryError`, `InvalidBookDataError`, `DuplicateBookError`, `BookNotFoundError`, `BookUnavailableError`).

### 2. Persistența datelor (SQLite + JSON)
- Salvare automată în baza de date relațională **`biblioteca.db`** cu două tabele (`carti` și `istoric`), legate prin cheie străină (`FOREIGN KEY`).
- Interogări SQL parametrizate (`?`) împotriva atacurilor de tip SQL Injection și gestionare sigură a tranzacțiilor printr-un context manager cu `commit()` / `rollback()` automat.
- Export complet al catalogului în format JSON (UTF-8, cu păstrarea diacriticelor) și reimport fără duplicarea cărților deja existente.

### 3. Motor de căutare inteligent și filtrare
- **Normalizare Unicode (`NFKD`):** ignoră diacriticele și diferențele dintre litere mari și mici (ex.: `calinescu` găsește `George Călinescu`).
- **Fuzzy matching (`difflib.SequenceMatcher`):** tolerează greșelile de tastare (ex.: `Rebranu` găsește `Liviu Rebreanu`), cu scoruri plafonate sub potrivirile exacte/parțiale pentru o ordonare corectă.
- Căutare după ID, titlu, autor, gen sau combinații de cuvinte, alături de filtre combinate (gen, doar cărți disponibile, interval de ani `an_min`–`an_max`) și sortare după relevanță, titlu, autor sau an.

### 4. Gestiunea împrumuturilor, alerte și statistici
- Împrumutarea cărților pe durată configurabilă (implicit 14 zile), returnare cu calcul automat al zilelor de întârziere și prelungirea termenului limită.
- Evidențierea separată a cărților **întârziate** și a celor **scadente în ≤ 3 zile**.
- Jurnal cronologic complet al operațiunilor (`IMPRUMUTAT`, `PRELUNGIT`, `RETURNAT`), filtrabil după ID-ul cărții, și panou de statistici live (total cărți, disponibile, împrumutate, întârziate, total returnări și rata returnărilor la timp).

### 5. Integrare API extern (Open Library)
- Descărcare automată de cărți reale pe categorii (SF, IT, Roman, Istorie, Fantasy) din API-ul public **Open Library** (`https://openlibrary.org/subjects/{gen}.json`) și inserare rapidă în SQLite (`adauga_carti_bulk`).
- În interfața grafică, descărcarea rulează asincron pe un fir de execuție separat (`threading`), astfel încât aplicația rămâne responsivă.

### 6. Interfață grafică (GUI)
- Implementată pe clase în `gui.py` (`BibliotecaApp`, `DialogCarte`, `DialogZile`), separată complet de stratul de date și logica de business.
- Navigare pe 4 ecrane (**Catalog & Căutare**, **Împrumuturi & Alerte**, **Istoric & Statistici**, **API & Backup JSON**), mod **Dark / Light** și evidențiere vizuală prin culori a statusului cărților.

---

## Cerințe preliminare

- **Python 3.10+** (cu modulul `tkinter` inclus — disponibil implicit pe Windows și macOS; pe sisteme Ubuntu/Debian se poate instala cu `sudo apt install python3-tk`).

---

## Instalare și rulare

1. **Clonează repository-ul:**
   ```bash
   git clone [https://github.com/bmotohoi/Biblioteca_virtuala_-P04-.git](https://github.com/bmotohoi/Biblioteca_virtuala_-P04-.git)
   cd Biblioteca_virtuala_-P04-
   ```

2. **Creează și activează mediul virtual:**
   - **Windows (PowerShell):**
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```
   - **Linux / macOS:**
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

3. **Instalează dependențele:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Pornește aplicația:**
   ```bash
   python main.py
   ```
   La prima pornire, aplicația creează automat fișierul `biblioteca.db` și îl populează cu 8 cărți demonstrative. Pentru a popula catalogul cu sute de cărți reale, folosește secțiunea **API & Backup JSON** din interfață sau rulează direct:
   ```bash
   python import_api.py
   ```

---

## Rularea testelor automate

Proiectul include 17 teste unitare (`unittest`) care verifică persistența, validările, motorul de căutare, împrumuturile, întârzierile, statisticile și backup-ul JSON, folosind baze de date temporare izolate:

```bash
python -m unittest discover -v
```