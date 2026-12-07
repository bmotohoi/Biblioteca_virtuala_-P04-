from __future__ import annotations

import re
import threading
from datetime import date
from tkinter import filedialog, messagebox, ttk

import customtkinter as ctk

from backend import CatalogDB
from import_api import descarca_carti_openlibrary
from models import Carte, LibraryError
from services import ServiciuBiblioteca


class DialogCarte(ctk.CTkToplevel):
    """Fereastră modală pentru adăugarea sau editarea unei cărți."""

    def __init__(
        self,
        parent: BibliotecaApp,
        db: CatalogDB,
        carte: Carte | None = None,
        id_sugerat: str = "",
        on_success=None,
    ):
        super().__init__(parent)
        self.db = db
        self.carte_existenta = carte
        self.on_success = on_success

        este_editare = carte is not None
        self.title("Editează carte" if este_editare else "Adaugă carte nouă")
        self.geometry("430x380")
        self.resizable(False, False)
        self.transient(parent)

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=24, pady=20)
        container.grid_columnconfigure(1, weight=1)

        campuri = [
            ("ID carte:", carte.id_carte if este_editare else id_sugerat),
            ("Titlu:", carte.titlu if este_editare else ""),
            ("Autor:", carte.autor if este_editare else ""),
            ("Gen:", carte.gen if este_editare else "Roman"),
            ("An publicare:", str(carte.an_publicare) if este_editare else str(date.today().year)),
        ]

        self.entries: list[ctk.CTkEntry] = []
        for idx, (eticheta, valoare) in enumerate(campuri):
            ctk.CTkLabel(container, text=eticheta, anchor="w").grid(
                row=idx, column=0, sticky="w", pady=8, padx=(0, 12)
            )
            entry = ctk.CTkEntry(container, width=250)
            entry.insert(0, valoare)
            if idx == 0 and este_editare:
                entry.configure(state="disabled")
            entry.grid(row=idx, column=1, sticky="ew", pady=8)
            self.entries.append(entry)

        self.lbl_eroare = ctk.CTkLabel(container, text="", text_color="#ff6b6b", wraplength=360)
        self.lbl_eroare.grid(row=len(campuri), column=0, columnspan=2, pady=(8, 4))

        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.grid(row=len(campuri) + 1, column=0, columnspan=2, sticky="e", pady=(12, 0))

        ctk.CTkButton(
            btn_frame, text="Anulează", width=100, fg_color="gray40", hover_color="gray30", command=self.destroy
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(btn_frame, text="Salvează", width=120, command=self._salveaza).pack(side="left")

        self.bind("<Return>", lambda _e: self._salveaza())
        self.after(20, self._focus_modal)

    def _focus_modal(self) -> None:
        self.grab_set()
        self.entries[1].focus_set()

    def _salveaza(self) -> None:
        id_carte = self.entries[0].get().strip()
        titlu = self.entries[1].get().strip()
        autor = self.entries[2].get().strip()
        gen = self.entries[3].get().strip()
        an_str = self.entries[4].get().strip()

        try:
            an = int(an_str)
        except ValueError:
            self.lbl_eroare.configure(text="Anul publicării trebuie să fie un număr întreg.")
            return

        try:
            if self.carte_existenta is None:
                carte_noua = Carte(id_carte, titlu, autor, gen, an)
                self.db.adauga_carte(carte_noua)
            else:
                self.db.actualizeaza_carte(
                    self.carte_existenta.id_carte,
                    titlu=titlu,
                    autor=autor,
                    gen=gen,
                    an_publicare=an,
                )
        except LibraryError as exc:
            self.lbl_eroare.configure(text=str(exc))
            return

        if self.on_success:
            self.on_success()
        self.destroy()


class DialogZile(ctk.CTkToplevel):
    """Fereastră modală pentru introducerea numărului de zile (împrumut / prelungire)."""

    def __init__(self, parent: BibliotecaApp, titlu: str, mesaj: str, default_zile: int, on_confirm):
        super().__init__(parent)
        self.on_confirm = on_confirm
        self.title(titlu)
        self.geometry("360x200")
        self.resizable(False, False)
        self.transient(parent)

        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=24, pady=20)

        ctk.CTkLabel(container, text=mesaj, wraplength=310, justify="left").pack(anchor="w", pady=(0, 12))

        self.entry_zile = ctk.CTkEntry(container)
        self.entry_zile.insert(0, str(default_zile))
        self.entry_zile.pack(fill="x", pady=(0, 8))

        self.lbl_eroare = ctk.CTkLabel(container, text="", text_color="#ff6b6b")
        self.lbl_eroare.pack(anchor="w")

        btn_frame = ctk.CTkFrame(container, fg_color="transparent")
        btn_frame.pack(anchor="e", pady=(10, 0))

        ctk.CTkButton(
            btn_frame, text="Anulează", width=95, fg_color="gray40", hover_color="gray30", command=self.destroy
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(btn_frame, text="Confirmă", width=110, command=self._confirma).pack(side="left")

        self.bind("<Return>", lambda _e: self._confirma())
        self.after(20, self._focus_modal)

    def _focus_modal(self) -> None:
        self.grab_set()
        self.entry_zile.focus_set()
        self.entry_zile.select_range(0, "end")

    def _confirma(self) -> None:
        try:
            zile = int(self.entry_zile.get().strip())
            if zile <= 0:
                raise ValueError
        except ValueError:
            self.lbl_eroare.configure(text="Introduceți un număr pozitiv de zile.")
            return

        self.destroy()
        self.on_confirm(zile)


class BibliotecaApp(ctk.CTk):
    """Interfața grafică principală a aplicației Biblioteca Virtuală."""

    SORT_OPTIONS = {
        "Relevanță": "relevanta",
        "Titlu": "titlu",
        "Autor": "autor",
        "An": "an",
    }

    def __init__(self, db: CatalogDB, serviciu: ServiciuBiblioteca):
        super().__init__()
        self.db = db
        self.serviciu = serviciu
        self._search_after_id: str | None = None

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("Biblioteca Virtuală — P04")
        self.geometry("1220x740")
        self.minsize(1020, 620)

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.style = ttk.Style(self)
        self.style.theme_use("clam")

        self._nav_buttons: dict[str, ctk.CTkButton] = {}
        self._views: dict[str, ctk.CTkFrame] = {}

        self._construieste_sidebar()
        self._construieste_continut()
        self._aplica_stil_tabele()
        self._afiseaza_pagina("catalog")

    # ------------------------------------------------------------------
    # Layout principal și navigare
    # ------------------------------------------------------------------
    def _construieste_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_rowconfigure(6, weight=1)

        ctk.CTkLabel(
            sidebar,
            text="Biblioteca\nVirtuală",
            font=ctk.CTkFont(size=22, weight="bold"),
            justify="left",
        ).grid(row=0, column=0, padx=20, pady=(24, 4), sticky="w")

        ctk.CTkLabel(
            sidebar,
            text="Proiect PCLP3 • P04",
            font=ctk.CTkFont(size=12),
            text_color="gray60",
        ).grid(row=1, column=0, padx=20, pady=(0, 24), sticky="w")

        nav_items = [
            ("catalog", "Catalog & Căutare"),
            ("imprumuturi", "Împrumuturi & Alerte"),
            ("statistici", "Istoric & Statistici"),
            ("unelte", "API & Backup JSON"),
        ]
        for idx, (cheie, text) in enumerate(nav_items, start=2):
            btn = ctk.CTkButton(
                sidebar,
                text=text,
                height=40,
                anchor="w",
                fg_color="transparent",
                text_color=("gray15", "gray90"),
                hover_color=("gray80", "gray28"),
                command=lambda k=cheie: self._afiseaza_pagina(k),
            )
            btn.grid(row=idx, column=0, padx=14, pady=4, sticky="ew")
            self._nav_buttons[cheie] = btn

        self.switch_tema = ctk.CTkSwitch(sidebar, text="Mod întunecat", command=self._schimba_tema)
        self.switch_tema.select()
        self.switch_tema.grid(row=7, column=0, padx=20, pady=20, sticky="sw")

    def _construieste_continut(self) -> None:
        self.main_container = ctk.CTkFrame(self, fg_color="transparent")
        self.main_container.grid(row=0, column=1, sticky="nsew", padx=18, pady=16)
        self.main_container.grid_columnconfigure(0, weight=1)
        self.main_container.grid_rowconfigure(0, weight=1)

        self._views["catalog"] = self._creeaza_view_catalog()
        self._views["imprumuturi"] = self._creeaza_view_imprumuturi()
        self._views["statistici"] = self._creeaza_view_statistici()
        self._views["unelte"] = self._creeaza_view_unelte()

    def _afiseaza_pagina(self, cheie: str) -> None:
        for frame in self._views.values():
            frame.grid_forget()
        self._views[cheie].grid(row=0, column=0, sticky="nsew")

        for k, btn in self._nav_buttons.items():
            if k == cheie:
                btn.configure(fg_color=("#3b8ed0", "#1f6aa5"), text_color="white")
            else:
                btn.configure(fg_color="transparent", text_color=("gray15", "gray90"))

        if cheie == "catalog":
            self._actualizeaza_genuri()
            self._reincarca_catalog()
        elif cheie == "imprumuturi":
            self._reincarca_imprumuturi()
        elif cheie == "statistici":
            self._reincarca_statistici()

    def _schimba_tema(self) -> None:
        mod = "dark" if self.switch_tema.get() == 1 else "light"
        ctk.set_appearance_mode(mod)
        self._aplica_stil_tabele()

    def _aplica_stil_tabele(self) -> None:
        este_dark = ctk.get_appearance_mode().lower() == "dark"
        bg = "#242424" if este_dark else "#ffffff"
        fg = "#f0f0f0" if este_dark else "#1a1a1a"
        head_bg = "#1f538d" if este_dark else "#3b8ed0"
        sel_bg = "#1f6aa5" if este_dark else "#3b8ed0"

        self.style.configure(
            "Custom.Treeview",
            background=bg,
            foreground=fg,
            fieldbackground=bg,
            rowheight=28,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        self.style.configure(
            "Custom.Treeview.Heading",
            background=head_bg,
            foreground="#ffffff",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
        )
        self.style.map("Custom.Treeview", background=[("selected", sel_bg)], foreground=[("selected", "#ffffff")])
        self.style.map("Custom.Treeview.Heading", background=[("active", head_bg)])

        culoare_disp = "#7ae582" if este_dark else "#1b7a3d"
        culoare_impr = "#ffd166" if este_dark else "#b36b00"
        culoare_intarz = "#ff6b6b" if este_dark else "#c1121f"

        for tree in (self.tree_catalog, self.tree_imprumuturi, self.tree_alerte, self.tree_istoric):
            tree.tag_configure("disponibila", foreground=culoare_disp)
            tree.tag_configure("imprumutata", foreground=culoare_impr)
            tree.tag_configure("intarziata", foreground=culoare_intarz)

    # ------------------------------------------------------------------
    # 1. Pagina Catalog & Căutare
    # ------------------------------------------------------------------
    def _creeaza_view_catalog(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)

        # Bara de căutare
        search_bar = ctk.CTkFrame(frame)
        search_bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        search_bar.grid_columnconfigure(0, weight=1)

        self.entry_cautare = ctk.CTkEntry(
            search_bar,
            placeholder_text="Caută după ID, titlu, autor sau gen (fără diacritice, tolerant la greșeli)...",
            height=36,
        )
        self.entry_cautare.grid(row=0, column=0, sticky="ew", padx=(12, 8), pady=10)
        self.entry_cautare.bind("<KeyRelease>", self._on_cautare_taste)

        ctk.CTkButton(search_bar, text="Caută", width=90, height=36, command=self._reincarca_catalog).grid(
            row=0, column=1, padx=(0, 6), pady=10
        )
        ctk.CTkButton(
            search_bar,
            text="Resetează",
            width=95,
            height=36,
            fg_color="gray40",
            hover_color="gray30",
            command=self._reseteaza_filtre,
        ).grid(row=0, column=2, padx=(0, 12), pady=10)

        # Bara de filtre
        filter_bar = ctk.CTkFrame(frame)
        filter_bar.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        ctk.CTkLabel(filter_bar, text="Gen:").pack(side="left", padx=(12, 4), pady=8)
        self.opt_gen = ctk.CTkOptionMenu(
            filter_bar, values=["Toate"], width=130, command=lambda _: self._reincarca_catalog()
        )
        self.opt_gen.pack(side="left", padx=(0, 14), pady=8)

        ctk.CTkLabel(filter_bar, text="An:").pack(side="left", padx=(0, 4), pady=8)
        self.entry_an_min = ctk.CTkEntry(filter_bar, width=70, placeholder_text="Min")
        self.entry_an_min.pack(side="left", padx=(0, 4), pady=8)
        self.entry_an_min.bind("<Return>", lambda _e: self._reincarca_catalog())

        ctk.CTkLabel(filter_bar, text="–").pack(side="left", padx=2, pady=8)
        self.entry_an_max = ctk.CTkEntry(filter_bar, width=70, placeholder_text="Max")
        self.entry_an_max.pack(side="left", padx=(4, 14), pady=8)
        self.entry_an_max.bind("<Return>", lambda _e: self._reincarca_catalog())

        self.var_doar_disp = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            filter_bar,
            text="Doar disponibile",
            variable=self.var_doar_disp,
            command=self._reincarca_catalog,
        ).pack(side="left", padx=(0, 14), pady=8)

        ctk.CTkLabel(filter_bar, text="Sortare:").pack(side="left", padx=(0, 4), pady=8)
        self.opt_sort = ctk.CTkOptionMenu(
            filter_bar,
            values=list(self.SORT_OPTIONS.keys()),
            width=125,
            command=lambda _: self._reincarca_catalog(),
        )
        self.opt_sort.pack(side="left", padx=(0, 12), pady=8)

        # Tabel cărți
        table_container = ctk.CTkFrame(frame)
        table_container.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        table_container.grid_columnconfigure(0, weight=1)
        table_container.grid_rowconfigure(0, weight=1)

        coloane = ("id", "titlu", "autor", "gen", "an", "status", "termen")
        self.tree_catalog = ttk.Treeview(
            table_container, columns=coloane, show="headings", style="Custom.Treeview", selectmode="browse"
        )
        config_col = [
            ("id", "ID", 80, "center"),
            ("titlu", "Titlu", 310, "w"),
            ("autor", "Autor", 200, "w"),
            ("gen", "Gen", 110, "center"),
            ("an", "An", 70, "center"),
            ("status", "Status", 115, "center"),
            ("termen", "Termen returnare", 130, "center"),
        ]
        for col, titlu, latime, aliniere in config_col:
            self.tree_catalog.heading(col, text=titlu)
            self.tree_catalog.column(col, width=latime, anchor=aliniere)

        scroll_y = ttk.Scrollbar(table_container, orient="vertical", command=self.tree_catalog.yview)
        self.tree_catalog.configure(yscrollcommand=scroll_y.set)
        self.tree_catalog.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        scroll_y.grid(row=0, column=1, sticky="ns", pady=6, padx=(0, 4))
        self.tree_catalog.bind("<Double-1>", lambda _e: self._actiune_editeaza())
        self.tree_catalog.bind("<<TreeviewSelect>>", self._actualizeaza_stare_butoane)

        # Bara de acțiuni
        action_bar = ctk.CTkFrame(frame, fg_color="transparent")
        action_bar.grid(row=3, column=0, sticky="ew")

        ctk.CTkButton(action_bar, text="+ Adaugă carte", width=130, command=self._actiune_adauga).pack(
            side="left", padx=(0, 6)
        )
        ctk.CTkButton(action_bar, text="Editează", width=95, command=self._actiune_editeaza).pack(
            side="left", padx=(0, 6)
        )
        ctk.CTkButton(
            action_bar,
            text="Șterge",
            width=85,
            fg_color="#c1121f",
            hover_color="#9b0f19",
            command=self._actiune_sterge,
        ).pack(side="left", padx=(0, 18))

        self.btn_imprumuta = ctk.CTkButton(
            action_bar,
            text="Împrumută",
            width=110,
            fg_color="#2a9d8f",
            hover_color="#21867a",
            state="disabled",
            command=self._actiune_imprumuta,
        )
        self.btn_imprumuta.pack(side="left", padx=(0, 6))

        self.btn_returneaza = ctk.CTkButton(
            action_bar,
            text="Returnează",
            width=110,
            fg_color="#e76f51",
            hover_color="#cf5d40",
            state="disabled",
            command=lambda: self._actiune_returneaza(self.tree_catalog),
        )
        self.btn_returneaza.pack(side="left", padx=(0, 6))

        self.btn_prelungeste = ctk.CTkButton(
            action_bar,
            text="Prelungește",
            width=110,
            fg_color="#5e60ce",
            hover_color="#4c4eb5",
            state="disabled",
            command=lambda: self._actiune_prelungeste(self.tree_catalog),
        )
        self.btn_prelungeste.pack(side="left")

        self.lbl_status_catalog = ctk.CTkLabel(action_bar, text="", text_color="gray60")
        self.lbl_status_catalog.pack(side="right", padx=6)

        return frame

    # ------------------------------------------------------------------
    # 2. Pagina Împrumuturi & Alerte
    # ------------------------------------------------------------------
    def _creeaza_view_imprumuturi(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)
        frame.grid_rowconfigure(3, weight=2)

        ctk.CTkLabel(
            frame, text="Alerte termene (întârziate și scadente în ≤ 3 zile)", font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, sticky="w", pady=(0, 6))

        alerte_box = ctk.CTkFrame(frame)
        alerte_box.grid(row=1, column=0, sticky="nsew", pady=(0, 14))
        alerte_box.grid_columnconfigure(0, weight=1)
        alerte_box.grid_rowconfigure(0, weight=1)

        self.tree_alerte = ttk.Treeview(
            alerte_box,
            columns=("id", "titlu", "autor", "termen", "situatie"),
            show="headings",
            style="Custom.Treeview",
            selectmode="browse",
        )
        for col, txt, w, anc in [
            ("id", "ID", 80, "center"),
            ("titlu", "Titlu", 320, "w"),
            ("autor", "Autor", 200, "w"),
            ("termen", "Termen limită", 130, "center"),
            ("situatie", "Situație", 210, "center"),
        ]:
            self.tree_alerte.heading(col, text=txt)
            self.tree_alerte.column(col, width=w, anchor=anc)

        sc_a = ttk.Scrollbar(alerte_box, orient="vertical", command=self.tree_alerte.yview)
        self.tree_alerte.configure(yscrollcommand=sc_a.set)
        self.tree_alerte.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        sc_a.grid(row=0, column=1, sticky="ns", pady=6, padx=(0, 4))

        ctk.CTkLabel(
            frame, text="Toate cărțile împrumutate activ", font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=2, column=0, sticky="w", pady=(0, 6))

        impr_box = ctk.CTkFrame(frame)
        impr_box.grid(row=3, column=0, sticky="nsew", pady=(0, 10))
        impr_box.grid_columnconfigure(0, weight=1)
        impr_box.grid_rowconfigure(0, weight=1)

        self.tree_imprumuturi = ttk.Treeview(
            impr_box,
            columns=("id", "titlu", "autor", "gen", "termen"),
            show="headings",
            style="Custom.Treeview",
            selectmode="browse",
        )
        for col, txt, w, anc in [
            ("id", "ID", 80, "center"),
            ("titlu", "Titlu", 340, "w"),
            ("autor", "Autor", 220, "w"),
            ("gen", "Gen", 120, "center"),
            ("termen", "Termen returnare", 150, "center"),
        ]:
            self.tree_imprumuturi.heading(col, text=txt)
            self.tree_imprumuturi.column(col, width=w, anchor=anc)

        sc_i = ttk.Scrollbar(impr_box, orient="vertical", command=self.tree_imprumuturi.yview)
        self.tree_imprumuturi.configure(yscrollcommand=sc_i.set)
        self.tree_imprumuturi.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        sc_i.grid(row=0, column=1, sticky="ns", pady=6, padx=(0, 4))

        btn_bar = ctk.CTkFrame(frame, fg_color="transparent")
        btn_bar.grid(row=4, column=0, sticky="ew")

        ctk.CTkButton(
            btn_bar,
            text="Returnează cartea selectată",
            fg_color="#e76f51",
            hover_color="#cf5d40",
            command=lambda: self._actiune_returneaza(self.tree_imprumuturi),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            btn_bar,
            text="Prelungește termenul",
            fg_color="#5e60ce",
            hover_color="#4c4eb5",
            command=lambda: self._actiune_prelungeste(self.tree_imprumuturi),
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            btn_bar, text="Reîmprospătează", fg_color="gray40", hover_color="gray30", command=self._reincarca_imprumuturi
        ).pack(side="right")

        return frame

    # ------------------------------------------------------------------
    # 3. Pagina Istoric & Statistici
    # ------------------------------------------------------------------
    def _creeaza_view_statistici(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(2, weight=1)

        cards_frame = ctk.CTkFrame(frame, fg_color="transparent")
        cards_frame.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        for i in range(6):
            cards_frame.grid_columnconfigure(i, weight=1)

        self.stat_labels: dict[str, ctk.CTkLabel] = {}
        definitii_carduri = [
            ("total_carti", "Total cărți"),
            ("disponibile", "Disponibile"),
            ("imprumutate", "Împrumutate"),
            ("intarziate", "Întârziate"),
            ("total_returnari", "Returnări"),
            ("rata_returnari_la_timp", "La timp (%)"),
        ]
        for idx, (cheie, titlu) in enumerate(definitii_carduri):
            card = ctk.CTkFrame(cards_frame)
            card.grid(row=0, column=idx, sticky="ew", padx=4)
            ctk.CTkLabel(card, text=titlu, font=ctk.CTkFont(size=12), text_color="gray60").pack(pady=(10, 2))
            lbl_val = ctk.CTkLabel(card, text="0", font=ctk.CTkFont(size=22, weight="bold"))
            lbl_val.pack(pady=(0, 10))
            self.stat_labels[cheie] = lbl_val

        # Filtru istoric după ID
        filtru_ist = ctk.CTkFrame(frame, fg_color="transparent")
        filtru_ist.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(filtru_ist, text="Istoric operațiuni", font=ctk.CTkFont(size=16, weight="bold")).pack(side="left")

        ctk.CTkButton(
            filtru_ist, text="Toate", width=70, fg_color="gray40", hover_color="gray30", command=self._reseteaza_istoric
        ).pack(side="right")
        ctk.CTkButton(filtru_ist, text="Filtrează", width=85, command=self._reincarca_statistici).pack(
            side="right", padx=(0, 6)
        )
        self.entry_filtru_id_istoric = ctk.CTkEntry(filtru_ist, width=150, placeholder_text="Filtru ID carte...")
        self.entry_filtru_id_istoric.pack(side="right", padx=(0, 6))
        self.entry_filtru_id_istoric.bind("<Return>", lambda _e: self._reincarca_statistici())

        ist_box = ctk.CTkFrame(frame)
        ist_box.grid(row=2, column=0, sticky="nsew")
        ist_box.grid_columnconfigure(0, weight=1)
        ist_box.grid_rowconfigure(0, weight=1)

        self.tree_istoric = ttk.Treeview(
            ist_box,
            columns=("id", "id_carte", "actiune", "data", "termen", "la_timp"),
            show="headings",
            style="Custom.Treeview",
            selectmode="browse",
        )
        for col, txt, w, anc in [
            ("id", "#", 60, "center"),
            ("id_carte", "ID Carte", 100, "center"),
            ("actiune", "Acțiune", 140, "center"),
            ("data", "Data acțiunii", 140, "center"),
            ("termen", "Termen limită", 140, "center"),
            ("la_timp", "Returnată la timp", 150, "center"),
        ]:
            self.tree_istoric.heading(col, text=txt)
            self.tree_istoric.column(col, width=w, anchor=anc)

        sc_h = ttk.Scrollbar(ist_box, orient="vertical", command=self.tree_istoric.yview)
        self.tree_istoric.configure(yscrollcommand=sc_h.set)
        self.tree_istoric.grid(row=0, column=0, sticky="nsew", padx=(6, 0), pady=6)
        sc_h.grid(row=0, column=1, sticky="ns", pady=6, padx=(0, 4))

        return frame

    # ------------------------------------------------------------------
    # 4. Pagina API & Backup JSON
    # ------------------------------------------------------------------
    def _creeaza_view_unelte(self) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self.main_container, fg_color="transparent")
        frame.grid_columnconfigure(0, weight=1)

        # Card API Open Library
        card_api = ctk.CTkFrame(frame)
        card_api.grid(row=0, column=0, sticky="ew", pady=(0, 14))

        ctk.CTkLabel(
            card_api, text="Integrare API extern — Open Library", font=ctk.CTkFont(size=17, weight="bold")
        ).pack(anchor="w", padx=18, pady=(16, 4))
        ctk.CTkLabel(
            card_api,
            text="Descarcă automat cărți reale (SF, IT, Roman, Istorie, Fantasy) direct din API-ul Open Library și le salvează în SQLite.",
            text_color="gray65",
            wraplength=850,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 12))

        api_controls = ctk.CTkFrame(card_api, fg_color="transparent")
        api_controls.pack(fill="x", padx=18, pady=(0, 10))

        ctk.CTkLabel(api_controls, text="Număr de cărți:").pack(side="left", padx=(0, 8))
        self.entry_tinta_api = ctk.CTkEntry(api_controls, width=90)
        self.entry_tinta_api.insert(0, "200")
        self.entry_tinta_api.pack(side="left", padx=(0, 12))

        self.btn_import_api = ctk.CTkButton(
            api_controls, text="Descarcă din Open Library", command=self._actiune_import_api
        )
        self.btn_import_api.pack(side="left")

        self.lbl_status_api = ctk.CTkLabel(card_api, text="", text_color="gray65")
        self.lbl_status_api.pack(anchor="w", padx=18, pady=(0, 14))

        # Card Export / Import JSON
        card_json = ctk.CTkFrame(frame)
        card_json.grid(row=1, column=0, sticky="ew", pady=(0, 14))

        ctk.CTkLabel(
            card_json, text="Backup și restaurare JSON", font=ctk.CTkFont(size=17, weight="bold")
        ).pack(anchor="w", padx=18, pady=(16, 4))
        ctk.CTkLabel(
            card_json,
            text="Exportă întregul catalog într-un fișier JSON lizibil sau importă un backup existent (cărțile cu ID duplicat sunt sărite automat).",
            text_color="gray65",
            wraplength=850,
            justify="left",
        ).pack(anchor="w", padx=18, pady=(0, 12))

        json_btns = ctk.CTkFrame(card_json, fg_color="transparent")
        json_btns.pack(anchor="w", padx=18, pady=(0, 16))

        ctk.CTkButton(json_btns, text="Exportă catalogul (.json)", command=self._actiune_export_json).pack(
            side="left", padx=(0, 10)
        )
        ctk.CTkButton(
            json_btns,
            text="Importă din JSON",
            fg_color="#2a9d8f",
            hover_color="#21867a",
            command=self._actiune_import_json,
        ).pack(side="left")

        # Card Date Demo
        card_demo = ctk.CTkFrame(frame)
        card_demo.grid(row=2, column=0, sticky="ew")

        ctk.CTkLabel(
            card_demo, text="Date demonstrative", font=ctk.CTkFont(size=17, weight="bold")
        ).pack(anchor="w", padx=18, pady=(16, 4))
        ctk.CTkLabel(
            card_demo,
            text="Populează rapid baza de date cu cele 8 cărți de test dacă tabela este goală.",
            text_color="gray65",
        ).pack(anchor="w", padx=18, pady=(0, 12))

        ctk.CTkButton(
            card_demo,
            text="Populează date demo",
            fg_color="gray40",
            hover_color="gray30",
            command=self._actiune_populeaza_demo,
        ).pack(anchor="w", padx=18, pady=(0, 16))

        return frame

    # ------------------------------------------------------------------
    # Logica de reîncărcare date în tabele
    # ------------------------------------------------------------------
    def _on_cautare_taste(self, _event=None) -> None:
        if self._search_after_id is not None:
            self.after_cancel(self._search_after_id)
        self._search_after_id = self.after(180, self._reincarca_catalog)

    def _reseteaza_filtre(self) -> None:
        self.entry_cautare.delete(0, "end")
        self.entry_an_min.delete(0, "end")
        self.entry_an_max.delete(0, "end")
        self.opt_gen.set("Toate")
        self.opt_sort.set("Relevanță")
        self.var_doar_disp.set(False)
        self._reincarca_catalog()

    def _actualizeaza_genuri(self) -> None:
        genuri = sorted({c.gen for c in self.db.obtine_toate_cartile()}, key=str.lower)
        valori = ["Toate"] + genuri
        selectat = self.opt_gen.get()
        self.opt_gen.configure(values=valori)
        self.opt_gen.set(selectat if selectat in valori else "Toate")

    def _parse_int_optional(self, text: str) -> int | None:
        text = text.strip()
        if not text:
            return None
        try:
            return int(text)
        except ValueError:
            return None

    def _actualizeaza_stare_butoane(self, _event=None) -> None:
        selectie = self.tree_catalog.selection()
        if not selectie:
            self.btn_imprumuta.configure(state="disabled")
            self.btn_returneaza.configure(state="disabled")
            self.btn_prelungeste.configure(state="disabled")
            return

        este_disponibila = self.tree_catalog.set(selectie[0], "status") == "Disponibilă"
        self.btn_imprumuta.configure(state="normal" if este_disponibila else "disabled")
        self.btn_returneaza.configure(state="disabled" if este_disponibila else "normal")
        self.btn_prelungeste.configure(state="disabled" if este_disponibila else "normal")

    def _reincarca_catalog(self) -> None:
        self._search_after_id = None
        interogare = self.entry_cautare.get().strip()
        gen_sel = self.opt_gen.get()
        gen = None if gen_sel == "Toate" else gen_sel
        an_min = self._parse_int_optional(self.entry_an_min.get())
        an_max = self._parse_int_optional(self.entry_an_max.get())
        sort_by = self.SORT_OPTIONS.get(self.opt_sort.get(), "relevanta")

        carti = self.db.cauta_carti(
            interogare=interogare,
            gen=gen,
            doar_disponibile=self.var_doar_disp.get(),
            an_min=an_min,
            an_max=an_max,
            sort_by=sort_by,
        )

        self.tree_catalog.delete(*self.tree_catalog.get_children())
        azi_str = date.today().isoformat()

        for c in carti:
            if c.disponibila:
                status = "Disponibilă"
                tag = "disponibila"
            elif c.termen_returnare and c.termen_returnare < azi_str:
                status = "Întârziată"
                tag = "intarziata"
            else:
                status = "Împrumutată"
                tag = "imprumutata"

            self.tree_catalog.insert(
                "",
                "end",
                iid=c.id_carte,
                values=(c.id_carte, c.titlu, c.autor, c.gen, c.an_publicare, status, c.termen_returnare or "—"),
                tags=(tag,),
            )

        self.lbl_status_catalog.configure(text=f"Afișate: {len(carti)} cărți")
        self._actualizeaza_stare_butoane()

    def _reincarca_imprumuturi(self) -> None:
        self.tree_alerte.delete(*self.tree_alerte.get_children())
        for item in self.serviciu.obtine_carti_intarziate():
            c = item["carte"]
            zile = item["zile_intarziere"]
            self.tree_alerte.insert(
                "",
                "end",
                iid=f"intarz_{c.id_carte}",
                values=(c.id_carte, c.titlu, c.autor, c.termen_returnare, f"Întârziată cu {zile} zile"),
                tags=("intarziata",),
            )

        for item in self.serviciu.obtine_carti_aproape_de_termen(zile_prag=3):
            c = item["carte"]
            zile = item["zile_ramase"]
            mesaj = "Scadentă azi" if zile == 0 else f"Mai sunt {zile} zile"
            self.tree_alerte.insert(
                "",
                "end",
                iid=f"aproape_{c.id_carte}",
                values=(c.id_carte, c.titlu, c.autor, c.termen_returnare, mesaj),
                tags=("imprumutata",),
            )

        self.tree_imprumuturi.delete(*self.tree_imprumuturi.get_children())
        azi_str = date.today().isoformat()
        for c in self.serviciu.obtine_carti_imprumutate():
            tag = "intarziata" if (c.termen_returnare and c.termen_returnare < azi_str) else "imprumutata"
            self.tree_imprumuturi.insert(
                "",
                "end",
                iid=c.id_carte,
                values=(c.id_carte, c.titlu, c.autor, c.gen, c.termen_returnare or "—"),
                tags=(tag,),
            )

    def _reseteaza_istoric(self) -> None:
        self.entry_filtru_id_istoric.delete(0, "end")
        self._reincarca_statistici()

    def _reincarca_statistici(self) -> None:
        stats = self.serviciu.statistici()
        for cheie, lbl in self.stat_labels.items():
            val = stats[cheie]
            lbl.configure(text=f"{val}%" if cheie == "rata_returnari_la_timp" else str(val))

        filtru_id = self.entry_filtru_id_istoric.get().strip() or None
        try:
            istoric = self.serviciu.obtine_istoric(filtru_id)
        except LibraryError as exc:
            messagebox.showwarning("ID inexistent", str(exc))
            return

        self.tree_istoric.delete(*self.tree_istoric.get_children())
        for row in istoric:
            if row["la_timp"] is None:
                la_timp_txt = "—"
                tag = ()
            elif row["la_timp"] == 1:
                la_timp_txt = "Da"
                tag = ("disponibila",)
            else:
                la_timp_txt = "Nu (întârziat)"
                tag = ("intarziata",)

            self.tree_istoric.insert(
                "",
                "end",
                iid=str(row["id"]),
                values=(
                    row["id"],
                    row["id_carte"],
                    row["actiune"],
                    row["data_actiune"],
                    row["termen_limita"] or "—",
                    la_timp_txt,
                ),
                tags=tag,
            )

    # ------------------------------------------------------------------
    # Acțiuni CRUD și Împrumuturi
    # ------------------------------------------------------------------
    def _obtine_id_selectat(self, tree: ttk.Treeview) -> str | None:
        selectie = tree.selection()
        if not selectie:
            messagebox.showinfo("Nicio selecție", "Selectează mai întâi o carte din tabel.")
            return None
        return selectie[0]

    def _sugereaza_id_nou(self) -> str:
        carti = self.db.obtine_toate_cartile()
        numere = []
        latime = 2
        for c in carti:
            m = re.fullmatch(r"B(\d+)", c.id_carte)
            if m:
                numere.append(int(m.group(1)))
                latime = max(latime, len(m.group(1)))
        urmator = max(numere, default=0) + 1
        return f"B{urmator:0{latime}d}"

    def _refresh_dupa_modificare(self) -> None:
        self._actualizeaza_genuri()
        self._reincarca_catalog()
        self._reincarca_imprumuturi()

    def _actiune_adauga(self) -> None:
        DialogCarte(
            self,
            self.db,
            carte=None,
            id_sugerat=self._sugereaza_id_nou(),
            on_success=self._refresh_dupa_modificare,
        )

    def _actiune_editeaza(self) -> None:
        id_carte = self._obtine_id_selectat(self.tree_catalog)
        if not id_carte:
            return
        try:
            carte = self.db.obtine_carte(id_carte)
        except LibraryError as exc:
            messagebox.showerror("Eroare", str(exc))
            return
        DialogCarte(self, self.db, carte=carte, on_success=self._refresh_dupa_modificare)

    def _actiune_sterge(self) -> None:
        id_carte = self._obtine_id_selectat(self.tree_catalog)
        if not id_carte:
            return
        if not messagebox.askyesno("Confirmare ștergere", f"Sigur vrei să ștergi cartea '{id_carte}'?"):
            return
        try:
            self.db.sterge_carte(id_carte)
        except LibraryError as exc:
            messagebox.showerror("Eroare", str(exc))
            return
        self._refresh_dupa_modificare()

    def _actiune_imprumuta(self) -> None:
        id_carte = self._obtine_id_selectat(self.tree_catalog)
        if not id_carte:
            return

        def executa(zile: int) -> None:
            try:
                carte = self.serviciu.imprumuta_carte(id_carte, zile_imprumut=zile)
                messagebox.showinfo(
                    "Împrumut înregistrat",
                    f"Cartea '{carte.titlu}' a fost împrumutată.\nTermen returnare: {carte.termen_returnare}",
                )
                self._refresh_dupa_modificare()
            except LibraryError as exc:
                messagebox.showwarning("Nu se poate împrumuta", str(exc))

        DialogZile(
            self,
            titlu="Împrumută carte",
            mesaj=f"Pentru câte zile împrumuți cartea '{id_carte}'?",
            default_zile=14,
            on_confirm=executa,
        )

    def _actiune_returneaza(self, tree: ttk.Treeview) -> None:
        id_carte = self._obtine_id_selectat(tree)
        if not id_carte:
            return
        try:
            rez = self.serviciu.returneaza_carte(id_carte)
        except LibraryError as exc:
            messagebox.showwarning("Nu se poate returna", str(exc))
            return

        if rez["la_timp"]:
            mesaj = f"Cartea '{rez['carte'].titlu}' a fost returnată la timp."
        else:
            mesaj = (
                f"Cartea '{rez['carte'].titlu}' a fost returnată cu "
                f"{rez['zile_intarziere']} zile întârziere."
            )
        messagebox.showinfo("Returnare înregistrată", mesaj)
        self._refresh_dupa_modificare()

    def _actiune_prelungeste(self, tree: ttk.Treeview) -> None:
        id_carte = self._obtine_id_selectat(tree)
        if not id_carte:
            return

        def executa(zile: int) -> None:
            try:
                carte = self.serviciu.prelungeste_termen(id_carte, zile_extra=zile)
                messagebox.showinfo(
                    "Termen prelungit",
                    f"Noul termen pentru '{carte.titlu}' este {carte.termen_returnare}.",
                )
                self._refresh_dupa_modificare()
            except LibraryError as exc:
                messagebox.showwarning("Nu se poate prelungi", str(exc))

        DialogZile(
            self,
            titlu="Prelungește termenul",
            mesaj=f"Cu câte zile prelungești termenul pentru cartea '{id_carte}'?",
            default_zile=7,
            on_confirm=executa,
        )

    # ------------------------------------------------------------------
    # Acțiuni API & JSON
    # ------------------------------------------------------------------
    def _actiune_import_api(self) -> None:
        try:
            tinta = int(self.entry_tinta_api.get().strip())
            if not (1 <= tinta <= 2000):
                raise ValueError
        except ValueError:
            messagebox.showwarning("Valoare invalidă", "Introdu un număr între 1 și 2000.")
            return

        self.btn_import_api.configure(state="disabled")
        self.lbl_status_api.configure(text=f"Se descarcă până la {tinta} cărți de pe Open Library...")

        def worker() -> None:
            try:
                carti = descarca_carti_openlibrary(tinta)
                adaugate = self.db.adauga_carti_bulk(carti)
                self.after(0, lambda: self._finalizare_import_api(adaugate, len(carti), None))
            except Exception as exc:
                self.after(0, lambda: self._finalizare_import_api(0, 0, str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _finalizare_import_api(self, adaugate: int, descarcate: int, eroare: str | None) -> None:
        self.btn_import_api.configure(state="normal")
        if eroare:
            self.lbl_status_api.configure(text=f"Eroare la conectarea cu Open Library: {eroare}")
            messagebox.showerror("Eroare API", f"Nu s-a putut descărca de pe Open Library:\n{eroare}")
            return

        self.lbl_status_api.configure(
            text=f"Gata! Descărcate {descarcate} cărți, adăugate {adaugate} cărți noi în baza de date."
        )
        self._actualizeaza_genuri()
        self._reincarca_catalog()

    def _actiune_export_json(self) -> None:
        cale = filedialog.asksaveasfilename(
            title="Exportă catalogul ca JSON",
            defaultextension=".json",
            initialfile="catalog_backup.json",
            filetypes=[("Fișiere JSON", "*.json")],
        )
        if not cale:
            return
        try:
            self.db.exporta_json(cale)
            messagebox.showinfo("Export reușit", f"Catalogul a fost salvat în:\n{cale}")
        except OSError as exc:
            messagebox.showerror("Eroare la export", str(exc))

    def _actiune_import_json(self) -> None:
        cale = filedialog.askopenfilename(
            title="Importă catalog din JSON",
            filetypes=[("Fișiere JSON", "*.json")],
        )
        if not cale:
            return
        try:
            adaugate = self.db.importa_json(cale)
            messagebox.showinfo("Import reușit", f"Au fost adăugate {adaugate} cărți noi din JSON.")
            self._refresh_dupa_modificare()
        except Exception as exc:
            messagebox.showerror("Eroare la import", f"Fișierul JSON nu a putut fi importat:\n{exc}")

    def _actiune_populeaza_demo(self) -> None:
        adaugate = self.db.populeaza_date_demo()
        if adaugate == 0:
            messagebox.showinfo("Date demo", "Baza de date conține deja cărți.")
        else:
            messagebox.showinfo("Date demo", f"Au fost adăugate {adaugate} cărți demonstrative.")
            self._refresh_dupa_modificare()