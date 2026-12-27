#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ache meu Save - interface gráfica para o savefinder.py.

Dê dois cliques neste arquivo (.pyw) para abrir, sem terminal.
Mantenha savefinder.py na MESMA pasta deste arquivo.

- Digite o nome do jogo: aparecem sugestões (base online da Steam + manifesto do Ludusavi).
  Ao escolher uma sugestão, o AppID é preenchido e a busca começa sozinha.
- "Verificar todos os jogos do PC": busca preliminar, como no Ludusavi, com um clique.
- "Fazer backup" copia o save completo do jogo para a pasta "Meus Saves" (ao lado do programa).
- "Modo de restauração": devolve um backup ao lugar certo, mesmo que o jogo tenha sido reinstalado
  em outra pasta ou disco, ou que o save use mais de um local.
- "Jogos personalizados": cadastre à mão jogos que o manifesto não conhece (pastas, arquivos, registro).
- "Configurações": pasta dos backups, limite de tamanho, conferência da cópia, backup automático.
- Antes de cada backup: avisa se o save parece igual ao último e se o backup passa do limite de tamanho.
- Bandeja do Windows, iniciar com o Windows, backup ao fechar e backup periódico (opções independentes).
- Restauração com conferência: integridade do backup, comparação arquivo por arquivo, troca de conta
  Steam/Ubisoft, avisos de jogo/launcher aberto e suporte a caminhos longos.
- Configurações > Diagnóstico e Autoteste: verificam se tudo funciona neste PC.

Componentes extras (o programa oferece instalar sozinho): customtkinter, pyyaml e, para a bandeja, pystray e pillow.
Para gerar um .exe (instale antes: pip install pyinstaller customtkinter pyyaml pystray pillow):
  pyinstaller --onefile --windowed --collect-all customtkinter --hidden-import pystray._win32 savefinder_gui.pyw
"""
import importlib
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import traceback
from tkinter import filedialog, messagebox, ttk

import savefinder
from savefinder import T, APP_NAME

# origens de resultado em que se confia (o resto é palpite da varredura)
CONFIRMADOS = ("Manifesto", "Personalizado", savefinder.ORIGEM_SALVO, savefinder.ORIGEM_VIGIADO)

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _pip_install(pkg):
    r = subprocess.run(
        [sys.executable, "-m", "pip", "install", pkg],
        capture_output=True, text=True, creationflags=NO_WINDOW,
    )
    importlib.invalidate_caches()
    return r.returncode == 0


def _import_ctk():
    """Importa o customtkinter; se faltar, oferece instalar automaticamente."""
    try:
        import customtkinter
        return customtkinter
    except ImportError:
        if getattr(sys, "frozen", False):
            raise
    root = tk.Tk()
    root.withdraw()
    if not messagebox.askyesno(
        T("Componente necessário"),
        T("Para o visual do programa é preciso instalar o componente 'customtkinter'.\n\n"
        "Instalar agora automaticamente? (precisa de internet)"),
    ):
        sys.exit(0)
    aviso = tk.Toplevel(root)
    aviso.title(T("Instalando..."))
    tk.Label(aviso, text=T("Instalando customtkinter, aguarde..."), padx=30, pady=20).pack()
    aviso.update()
    ok = _pip_install("customtkinter")
    aviso.destroy()
    if ok:
        try:
            import customtkinter
            root.destroy()
            return customtkinter
        except ImportError:
            pass
    messagebox.showerror(APP_NAME, T("Não consegui instalar o customtkinter.\nInstale manualmente: pip install customtkinter"))
    sys.exit(1)


ctk = _import_ctk()

# ------------------------------------------------------------------ tema
BG = "#162231"            # fundo da janela
PANEL = "#0c1526"         # tabela / listas
ENTRY_BG = "#0d1427"      # campos de texto
COMBO_BG = "#111c2e"
BORDER = "#26354d"
FOCUS = "#4ea1ff"         # borda do campo em foco
BTN = "#254864"
BTN_HOVER = "#2f5d80"
BTN_BORDER = "#3a6585"
BTN2 = "#2d3e52"          # botões da parte de baixo
BTN2_HOVER = "#3a5068"
TEXT = "#e6edf7"
MUTED = "#8a97ab"
HEADER_BG = "#1b2232"
TABLE_BORDER = "#232e40"
GREEN = "#29cd4a"
GREEN_TRACK = "#17391e"
STATUS_BG = "#1f262e"
CHECK_BORDER = "#81aecd"
SELECT = "#1f4f8f"

MODOS = {
    T("Automático (recomendado)"): "auto",
    T("Só manifesto do Ludusavi"): "manifesto",
    T("Só varredura por AppID/nome"): "varredura",
    T("Só PowerShell (precisa do AppID)"): "powershell",
}


class App(ctk.CTk):
    def __init__(self):
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=BG)
        self.title(f"{APP_NAME} {savefinder.APP_VERSION}")
        _aplicar_icone(self)
        try:
            savefinder.sincronizar_versao_instalada()  # depois de atualizar pelo botão: versão certa em Aplicativos instalados
        except Exception:  # noqa: BLE001
            pass
        self.geometry("1040x700")
        self.minsize(900, 620)
        self.f_normal = ctk.CTkFont(family="Segoe UI", size=14)
        self.f_small = ctk.CTkFont(family="Segoe UI", size=12)
        self.f_bold = ctk.CTkFont(family="Segoe UI", size=14, weight="bold")

        self.q = queue.Queue()
        self.busy = False
        self.sugg_items = []      # [(nome, appid)] exibidos na lista de sugestões
        self.sugg_cache = {}      # termo -> sugestões online
        self.sugg_job = None      # id do after() de debounce
        self.suppress = False     # evita disparar sugestões ao preencher o campo por código
        self.row_paths = {}       # id da linha da tabela -> caminho completo
        self.row_info = {}        # id da linha da tabela -> (jogo, appid)
        self.row_mtime = {}       # id da linha da tabela -> data de modificação (timestamp)
        self.row_origin = {}      # id da linha da tabela -> Manifesto / Varredura / PowerShell
        self.rest_runs = {}       # id da linha (tabela de backups) -> backup
        self.rest_run = None      # backup selecionado na restauração
        self.rest_plan = []       # itens do backup com o destino calculado
        self.rest_manual = {}     # destinos escolhidos à mão: índice do item -> caminho
        self.rest_busy = False
        self.sort_desc = {}       # coluna -> última ordenação (True = decrescente)
        self.row_size = {}        # id da linha da tabela -> tamanho em bytes
        self.row_backup = {}      # id da linha da tabela -> data (timestamp) do último backup desse caminho (0 = nunca)
        self.grupos = {}          # id da linha-mãe (jogo com vários caminhos) -> ids das linhas de cada caminho
        self.cancel_event = threading.Event()
        self.backup_busy = False
        self.fila_auto = []       # backups automáticos que chegaram durante outro backup: (jogo, tipo), em ordem
        self._limpando = False      # limpeza do limite de backups em andamento
        self._acao_pendente = None  # fechar/atualizar/reiniciar pedido durante uma tarefa: roda quando ela terminar
        self._saindo = False
        self._aviso_pendente = None  # aviso de versão nova guardado até a janela aparecer (iniciado na bandeja)
        self._update_confirmado = False
        self.cfg = savefinder.load_settings()
        self.vigia = None
        self.custom_paths = []    # caminhos do jogo personalizado em edição
        self.tray = None          # ícone da bandeja (pystray)
        self.tray_avisou = False
        self.conta_map = {}       # texto da lista de contas -> "steam:ID"
        savefinder.log = lambda msg: self.q.put(("status", msg))

        self._build()
        self._apply_settings()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind_all("<Button-1>", self._global_click, add="+")
        self.after(100, self._poll)
        self.after(300, self._startup)

    # ------------------------------------------------------------ helpers UI
    def _entry(self, parent, var, **kw):
        e = ctk.CTkEntry(
            parent, textvariable=var, height=38, corner_radius=8, border_width=1,
            fg_color=ENTRY_BG, border_color=BORDER, text_color=TEXT, font=self.f_normal, **kw,
        )
        e.bind("<FocusIn>", lambda ev, w=e: w.configure(border_color=FOCUS), add="+")
        e.bind("<FocusOut>", lambda ev, w=e: w.configure(border_color=BORDER), add="+")
        return e

    def _button(self, parent, text, command, kind=1, **kw):
        fg, hov, brd = (BTN, BTN_HOVER, BTN_BORDER) if kind == 1 else (BTN2, BTN2_HOVER, "#42566e")
        return ctk.CTkButton(
            parent, text=text, command=command, height=38, corner_radius=8,
            fg_color=fg, hover_color=hov, border_width=1, border_color=brd,
            text_color=TEXT, text_color_disabled="#6f7f93", font=self.f_normal, **kw,
        )

    def _icone_git(self):
        """Ícone simples de ramificação (desenhado na hora); sem Pillow o botão fica só com o texto."""
        try:
            from PIL import Image, ImageDraw
            n = 64
            im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            cor = (240, 80, 51, 255)
            d.polygon([(32, 2), (62, 32), (32, 62), (2, 32)], fill=cor)
            br = (255, 255, 255, 255)
            d.line([(24, 20), (24, 44)], fill=br, width=5)
            d.line([(24, 32), (40, 24)], fill=br, width=5)
            for p in ((24, 20), (24, 44), (40, 24)):
                d.ellipse([p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6], fill=br)
            return ctk.CTkImage(light_image=im, dark_image=im, size=(18, 18))
        except Exception:
            return None

    def _abrir_git(self):
        url = savefinder.url_projeto()
        if not url:
            messagebox.showinfo(APP_NAME, T("O endereço do projeto no GitHub ainda não foi configurado (GITHUB_REPO no savefinder.py)."))
            return
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception as e:
            messagebox.showerror(APP_NAME, T("Não consegui abrir o navegador: {0}", e))

    def _label(self, parent, text, **kw):
        return ctk.CTkLabel(parent, text=text, text_color=TEXT, font=self.f_normal, anchor="w", **kw)

    # ------------------------------------------------------------------ UI
    def _build(self):
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tabs = ctk.CTkSegmentedButton(
            self, values=[T("Modo de backup"), T("Modo de restauração"), T("Jogos personalizados"), T("Configurações")],
            command=self._switch_tab,
            fg_color=COMBO_BG, selected_color="#2f7be0", selected_hover_color="#3d8bf0",
            unselected_color=BTN2, unselected_hover_color=BTN2_HOVER, text_color=TEXT,
            corner_radius=8, height=36, font=self.f_normal,
        )
        self.tabs.set(T("Modo de backup"))
        self.tabs.grid(row=0, column=0, pady=(14, 0))
        self.btn_git = ctk.CTkButton(
            self, text=T("Ver no Git"), image=self._icone_git(), compound="left", command=self._abrir_git,
            width=112, height=32, corner_radius=8, fg_color=BTN2, hover_color=BTN2_HOVER,
            border_width=1, border_color="#42566e", text_color=TEXT, font=self.f_normal,
        )
        self.btn_git.grid(row=0, column=0, sticky="ne", padx=14, pady=(14, 0))

        main = ctk.CTkFrame(self, fg_color="transparent")
        self.main = main
        main.grid(row=1, column=0, sticky="nsew", padx=22, pady=(10, 12))
        main.grid_columnconfigure(0, minsize=205)
        main.grid_columnconfigure(1, weight=1)
        main.grid_columnconfigure(2, minsize=70)
        main.grid_columnconfigure(3, minsize=235)
        main.grid_rowconfigure(6, weight=1)
        gp = {"pady": 6}

        # linha 0: nome + AppID
        self._label(main, T("Nome do jogo:")).grid(row=0, column=0, sticky="w", **gp)
        self.var_nome = tk.StringVar()
        self.ent_nome = self._entry(main, self.var_nome)
        self.ent_nome.grid(row=0, column=1, sticky="ew", padx=(0, 12), **gp)
        self.ent_nome.bind("<Return>", lambda e: self._search())
        self.ent_nome.bind("<Down>", self._focus_sugg)
        self.ent_nome.bind("<Escape>", lambda e: self._hide_sugg())
        self.var_nome.trace_add("write", self._on_name_change)

        self._label(main, "AppID:").grid(row=0, column=2, sticky="w", **gp)
        self.var_appid = tk.StringVar()
        ent_id = self._entry(main, self.var_appid)
        ent_id.grid(row=0, column=3, sticky="ew", **gp)
        ent_id.bind("<Return>", lambda e: self._search())

        # linha 1: pasta do jogo
        self._label(main, T("Pasta do jogo (opcional):")).grid(row=1, column=0, sticky="w", **gp)
        self.var_pasta = tk.StringVar()
        self._entry(main, self.var_pasta).grid(row=1, column=1, columnspan=2, sticky="ew", padx=(0, 12), **gp)
        self._button(main, T("Procurar..."), self._pick_folder, width=130).grid(row=1, column=3, sticky="e", **gp)

        # linha 2: dica
        ctk.CTkLabel(
            main, text=T("AppID preenchido sozinho ao escolher uma sugestão"),
            text_color=MUTED, font=self.f_small, anchor="w",
        ).grid(row=2, column=1, columnspan=3, sticky="w", pady=(0, 4))

        # linha 3: método
        self._label(main, T("Método:")).grid(row=3, column=0, sticky="w", **gp)
        self.var_modo = tk.StringVar(value=list(MODOS)[0])
        ctk.CTkComboBox(
            main, values=list(MODOS), variable=self.var_modo, state="readonly",
            height=38, corner_radius=8, border_width=1, fg_color=COMBO_BG, border_color=BORDER,
            button_color=COMBO_BG, button_hover_color=BTN_HOVER, text_color=TEXT, font=self.f_normal,
            dropdown_fg_color=COMBO_BG, dropdown_hover_color=BTN_HOVER, dropdown_text_color=TEXT,
            dropdown_font=self.f_normal,
        ).grid(row=3, column=1, columnspan=3, sticky="ew", **gp)

        # linha 4: opções
        opts = ctk.CTkFrame(main, fg_color="transparent")
        opts.grid(row=4, column=0, columnspan=4, sticky="w", pady=(8, 6))
        self.var_deep = tk.BooleanVar()
        ctk.CTkCheckBox(
            opts, text=T("Busca profunda (PowerShell em todos os discos)"), variable=self.var_deep,
            checkbox_width=22, checkbox_height=22, corner_radius=6, border_width=2,
            border_color=CHECK_BORDER, fg_color="#2f7be0", hover_color="#3d8bf0",
            text_color=TEXT, font=self.f_normal,
        ).grid(row=0, column=0, padx=(0, 28))
        self.var_filter = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            opts, text=T("Ocultar resultados improváveis (inclui pastas vazias)"), variable=self.var_filter,
            checkbox_width=22, checkbox_height=22, corner_radius=6, border_width=2,
            border_color=CHECK_BORDER, fg_color="#2f7be0", hover_color="#3d8bf0",
            text_color=TEXT, font=self.f_normal,
        ).grid(row=0, column=1, padx=(0, 28))
        self.btn_update = self._button(opts, T("Atualizar manifesto"), self._update_manifest)
        self.btn_update.grid(row=0, column=2)

        # linha 5: botões + progresso
        bar = ctk.CTkFrame(main, fg_color="transparent")
        bar.grid(row=5, column=0, columnspan=4, sticky="ew", pady=(6, 10))
        bar.grid_columnconfigure(2, weight=1)
        self.btn_search = self._button(bar, T("Procurar este jogo"), self._search)
        self.btn_search.grid(row=0, column=0)
        self.btn_all = self._button(bar, T("Verificar todos os jogos do PC"), self._scan_all)
        self.btn_all.grid(row=0, column=1, padx=12)
        self.progress = ctk.CTkProgressBar(
            bar, height=30, corner_radius=8, fg_color=GREEN_TRACK, progress_color=GREEN,
            border_width=1, border_color="#1f4a2a",
        )
        self.progress.grid(row=0, column=2, sticky="ew")
        self.progress.set(0)
        self.btn_cancel = self._button(bar, T("Cancelar"), self._cancel, kind=2, width=100)
        self.btn_cancel.grid(row=0, column=3, padx=(12, 0))
        self.btn_cancel.grid_remove()  # só aparece durante uma varredura

        # linha 6: tabela
        tbl = ctk.CTkFrame(main, fg_color=PANEL, border_width=1, border_color=TABLE_BORDER, corner_radius=10)
        tbl.grid(row=6, column=0, columnspan=4, sticky="nsew")
        tbl.grid_rowconfigure(0, weight=1)
        tbl.grid_columnconfigure(0, weight=1)

        style = ttk.Style(self)
        style.theme_use("clam")
        style.layout("Saves.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure("Saves.Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT,
                        borderwidth=0, rowheight=28, font=("Segoe UI", 11), indent=26)
        style.map("Saves.Treeview", background=[("selected", SELECT)], foreground=[("selected", "#ffffff")])
        style.configure("Saves.Treeview.Heading", background=HEADER_BG, foreground=TEXT, relief="flat",
                        borderwidth=1, bordercolor=TABLE_BORDER, lightcolor=HEADER_BG, darkcolor=HEADER_BG,
                        font=("Segoe UI", 11, "bold"), padding=(8, 7))
        style.map("Saves.Treeview.Heading", background=[("active", "#243049")])

        cols = ("appid", "loja", "origem", "modificado", "backup", "tamanho", "caminho")
        # A coluna #0 ("Jogo") mostra a setinha dos blocos, a caixinha de marcar e o nome; os caminhos de um bloco
        # aparecem abaixo dele com recuo (indent).
        self.tree = ttk.Treeview(tbl, columns=cols, show="tree headings", selectmode="extended", style="Saves.Treeview")
        self._img_chk = self._imagens_caixinha()
        self.marcados = set()     # linhas de caminho marcadas na caixinha (vão no backup)
        self.headers = {"jogo": T("Jogo"), "appid": "AppID", "loja": T("Loja"), "origem": T("Origem"),
                        "modificado": T("Modificado"), "backup": T("Último backup"), "tamanho": T("Tamanho"),
                        "caminho": T("Caminho")}
        widths = {"jogo": 260, "appid": 70, "loja": 115, "origem": 90, "modificado": 160, "backup": 145, "tamanho": 95,
                  "caminho": 380}
        self.tree.heading("#0", text=self.headers["jogo"], anchor="w", command=lambda: self._sort_by("jogo"))
        self.tree.column("#0", width=widths["jogo"], minwidth=120, anchor="w", stretch=False)
        for c in cols:
            self.tree.heading(c, text=self.headers[c], anchor="w", command=lambda c=c: self._sort_by(c))
            self.tree.column(c, width=widths[c], anchor="w", stretch=(c == "caminho"))
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=(2, 0))
        sb = dict(fg_color="transparent", button_color="#2a3b55", button_hover_color="#3a5075")
        vsb = ctk.CTkScrollbar(tbl, orientation="vertical", command=self.tree.yview, **sb)
        vsb.grid(row=0, column=1, sticky="ns", pady=4)
        hsb = ctk.CTkScrollbar(tbl, orientation="horizontal", command=self.tree.xview, **sb)
        hsb.grid(row=1, column=0, sticky="ew", padx=4)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.bind("<Double-Button-1>", self._on_double)
        self.tree.bind("<Button-1>", self._on_click, add="+")
        self.tree.bind("<Control-a>", self._select_all)
        self.tree.tag_configure("palpite", foreground="#e0b050")  # resultado não confirmado pelo manifesto

        # linha 7: ações
        actions = ctk.CTkFrame(main, fg_color="transparent")
        actions.grid(row=7, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        actions.grid_columnconfigure(4, weight=1)
        self._button(actions, T("Abrir pasta"), self._open, kind=2).grid(row=0, column=0)
        self._button(actions, T("Copiar caminho"), self._copy_selected, kind=2).grid(row=0, column=1, padx=10)
        self.btn_backup = self._button(actions, T("Fazer backup"), self._backup, kind=2)
        self.btn_backup.grid(row=0, column=2)
        self.btn_watch = self._button(actions, T("Vigiar jogo"), self._watch_game, kind=2)
        self.btn_watch.grid(row=0, column=3, padx=(10, 0))
        legenda = ctk.CTkFrame(actions, fg_color="transparent")
        legenda.grid(row=0, column=4, sticky="e")
        ctk.CTkLabel(legenda, text=T("● Confirmado (manifesto/personalizado)"), text_color=TEXT, font=self.f_small).grid(row=0, column=0, padx=(0, 14))
        ctk.CTkLabel(legenda, text=T("● Palpite (varredura)"), text_color="#e0b050", font=self.f_small).grid(row=0, column=1)

        # barra de status
        status = ctk.CTkFrame(self, height=30, corner_radius=0, fg_color=STATUS_BG)
        status.grid(row=2, column=0, sticky="ew")
        self.var_status = tk.StringVar(value=T("Digite o nome do jogo (ou o AppID) ou clique em \"Verificar todos os jogos do PC\"."))
        ctk.CTkLabel(status, textvariable=self.var_status, text_color="#b8c4d4", font=self.f_small, anchor="w").pack(
            side="left", padx=14, pady=4
        )
        autor = savefinder.autor_projeto()
        info = T("Versão: {0}", savefinder.APP_VERSION) + (("   ·   " + T("Feito por: {0}", autor)) if autor else "")
        ctk.CTkLabel(status, text=info, text_color="#b8c4d4", font=self.f_small, anchor="e").pack(side="right", padx=14, pady=4)

        # lista flutuante de sugestões (fica sobre o campo de nome)
        self.sugg = tk.Listbox(
            self, height=7, activestyle="none", exportselection=False, bg="#0f1b30", fg=TEXT,
            selectbackground="#2f7be0", selectforeground="#ffffff", relief="flat", borderwidth=0,
            highlightthickness=1, highlightbackground=BTN_BORDER, highlightcolor=BTN_BORDER,
            font=("Segoe UI", 11),
        )
        self.sugg.bind("<ButtonRelease-1>", self._pick_sugg)
        self.sugg.bind("<Return>", self._pick_sugg)
        self.sugg.bind("<Escape>", lambda e: self._hide_sugg())

        self._build_restore()
        self._build_custom()
        self._build_settings()

    # ------------------------------------------------------ inicialização
    def _startup(self):
        """Prepara o manifesto (nomes para sugestões e verificação geral)."""
        self._avisar_problemas_leitura()
        self.after(500, self._mostrar_meus_jogos)
        install = self._ask_install_yaml()
        threading.Thread(target=self._load_manifest, args=(install,), daemon=True).start()
        self.after(4000, self._verificar_versao_ao_abrir)

    def _mostrar_meus_jogos(self):
        """Ao abrir: mostra na tabela os jogos com backup salvo e os vigiados, sem precisar verificar o PC."""
        vigiados = [dict(g) for g in self.cfg.get("vigiados", [])]

        def trabalho():
            try:
                val = savefinder.meus_jogos(vigiados)
            except Exception:  # noqa: BLE001
                savefinder.log_error("não consegui montar a lista de jogos salvos", exc=True)
                return
            self.q.put(("callback", lambda: self._preencher_meus_jogos(val)))
        threading.Thread(target=trabalho, daemon=True).start()

    def _preencher_meus_jogos(self, val):
        if not val or self.busy or self.tree.get_children():
            return  # o usuário já começou uma busca: não mexe na tabela
        self._preencher_resultados(val)
        self._atualizar_coluna_backup()
        jogos = len({(r[0], r[1]) for r in val})
        self.var_status.set(T('Seus jogos: {0} com backup salvo ou vigiados. Para procurar outros, use "Verificar todos os jogos do PC".', jogos))

    def _avisar_problemas_leitura(self):
        """Avisa (uma vez) se configurações ou jogos personalizados não puderam ser lidos ao abrir."""
        for arquivo, tipo, copia in list(savefinder.PROBLEMAS_LEITURA):
            nome = os.path.basename(arquivo)
            if tipo == "bloqueado":
                messagebox.showwarning(APP_NAME, T('Não consegui ler o arquivo {0}: ele está bloqueado por outro programa (antivírus, OneDrive...).\n\nPara não apagar o que está nele, nada será salvo por cima dele até você fechar e abrir o programa de novo.', nome))
            else:
                messagebox.showwarning(APP_NAME, T('O arquivo {0} estava danificado e não pôde ser lido. O programa usará os valores padrão.\n\nUma cópia do arquivo antigo foi guardada em:\n{1}', nome, copia or T("(não consegui guardar a cópia)")))
        savefinder.PROBLEMAS_LEITURA.clear()

    # ------------------------------------------------ aviso de versão nova ao abrir
    def _verificar_versao_ao_abrir(self):
        if not savefinder.GITHUB_REPO:
            return
        simular = ""
        if "--simular-versao" in sys.argv and sys.argv.index("--simular-versao") + 1 < len(sys.argv):
            simular = sys.argv[sys.argv.index("--simular-versao") + 1]

        def trabalho():
            if simular:
                info = {"estado": "nova", "versao": simular, "atual": savefinder.APP_VERSION,
                        "pagina": savefinder.url_projeto() + "/releases", "simulado": True}
            else:
                try:
                    info = savefinder.check_update()
                except Exception:  # noqa: BLE001
                    savefinder.log_error("verificação de versão ao abrir falhou", exc=True)
                    return
            self.q.put(("callback", lambda: self._talvez_avisar_versao(info)))
        threading.Thread(target=trabalho, daemon=True).start()

    def _deve_avisar(self, info):
        """True se há versão mais nova que esta e o usuário não pediu para ignorar essa (ou uma mais nova)."""
        versao = str(info.get("versao") or "")
        if not versao or savefinder._version_tuple(versao) <= savefinder._version_tuple(savefinder.APP_VERSION):
            return False
        # no .exe só avisa quando dá para instalar; pelo código-fonte, "Atualizar agora" abre a página da versão
        if info.get("estado") != "nova" and getattr(sys, "frozen", False):
            return False
        ignorada = str(self.cfg.get("ignorar_versao") or "")
        return not (ignorada and savefinder._version_tuple(versao) <= savefinder._version_tuple(ignorada))

    def _talvez_avisar_versao(self, info):
        if not self._deve_avisar(info):
            return
        if self.state() == "withdrawn":  # iniciado escondido na bandeja: avisa e mostra quando a janela abrir
            self._aviso_pendente = info
            self._notify(T("Nova versão disponível"), T("A versão {0} está disponível. Abra o programa para atualizar.", info["versao"]))
            return
        self._janela_versao(info)

    def _janela_versao(self, info):
        versao = info["versao"]
        win = ctk.CTkToplevel(self)
        _icone_secundaria(win)
        win.title(T("Nova versão disponível"))
        win.configure(fg_color=BG)
        win.resizable(False, False)
        win.transient(self)
        ignorar = tk.BooleanVar(value=False)
        corpo = ctk.CTkFrame(win, fg_color="transparent")
        corpo.pack(fill="both", expand=True, padx=24, pady=(20, 8))
        ctk.CTkLabel(corpo, text=T("A versão {0} do {1} está disponível.", versao, APP_NAME), text_color=TEXT,
                     font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w", justify="left").pack(fill="x")
        ctk.CTkLabel(corpo, text=T("Você usa a versão {0}.", savefinder.APP_VERSION), text_color=MUTED,
                     font=self.f_normal, anchor="w").pack(fill="x", pady=(4, 0))
        if info.get("pagina"):
            ctk.CTkButton(corpo, text=T("Ver as novidades"), fg_color="transparent", hover_color=BG,
                          text_color="#4ea1ff", font=self.f_normal, anchor="w", width=10, height=26,
                          command=lambda: self._abrir_url(info["pagina"])).pack(anchor="w", pady=(6, 0))
        ctk.CTkCheckBox(corpo, text=T("Não avisar de novo sobre a versão {0}", versao), variable=ignorar,
                        checkbox_width=22, checkbox_height=22, corner_radius=6, border_width=2, border_color=CHECK_BORDER,
                        fg_color="#2f7be0", hover_color="#3d8bf0", text_color=TEXT, font=self.f_normal).pack(anchor="w", pady=(14, 0))
        barra = ctk.CTkFrame(win, fg_color="transparent")
        barra.pack(fill="x", padx=24, pady=(10, 20))

        def manter():
            if ignorar.get():
                self.cfg["ignorar_versao"] = versao
                savefinder.save_settings(self.cfg)
                self.var_status.set(T("Certo: você só será avisado quando sair uma versão mais nova que a {0}.", versao))
            win.destroy()

        def atualizar():
            win.destroy()
            if info.get("simulado"):
                messagebox.showinfo(APP_NAME, T("Simulação: aqui o programa baixaria e instalaria a versão {0}.", versao))
                return
            if not getattr(sys, "frozen", False):  # pelo código-fonte não há instalador: abre a página da versão
                self._abrir_url(info.get("pagina") or savefinder.url_projeto())
                return
            self._atualizar_quando_livre()

        self._button(barra, T("Atualizar agora"), atualizar).pack(side="right")
        self._button(barra, T("Manter versão atual"), manter, kind=2).pack(side="right", padx=(0, 10))
        win.protocol("WM_DELETE_WINDOW", manter)  # fechar no X = manter (respeitando a caixinha)
        win.after(50, lambda: (win.lift(), win.focus_force()))
        self._janela_aviso = win
        return win

    def _atualizar_quando_livre(self):
        """Começa a atualização assim que o programa terminar o que está fazendo (busca, verificação...)."""
        if self.busy:
            self.var_status.set(T("A atualização começa assim que a tarefa atual terminar..."))
            self.after(1000, self._atualizar_quando_livre)
            return
        self._update_confirmado = True
        self._check_program_update()

    def _abrir_url(self, url):
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(APP_NAME, T("Não consegui abrir o navegador: {0}", e))

    def _ask_install_yaml(self):
        if getattr(sys, "frozen", False):
            return False
        try:
            import yaml  # noqa: F401
            return False
        except ImportError:
            return messagebox.askyesno(
                T("Componente necessário"),
                T("Para usar o manifesto do Ludusavi é preciso instalar o componente 'pyyaml'.\n\n"
                "Instalar agora automaticamente?\n(Se disser Não, o manifesto será ignorado.)"),
            )

    def _load_manifest(self, install):
        try:
            if install:
                self.q.put(("status", T("Instalando pyyaml...")))
                if not _pip_install("pyyaml"):
                    self.q.put(("status", T("Não consegui instalar o pyyaml; o manifesto será ignorado.")))
            if savefinder.manifest_source()["fonte"] == "nenhum":
                self.q.put(("status", T("Baixando a base do Ludusavi (só na primeira vez)...")))
            savefinder.load_index()
            src = savefinder.manifest_source()
            n = len(src["jogos"])
            self.q.put(("status", T('Base carregada: {0} jogos conhecidos ({1}).', n, src['texto']) if n else
                        T("Manifesto indisponível; as sugestões virão só da Steam.")))
        except Exception as e:  # noqa: BLE001
            self.q.put(("status", T('Erro ao carregar o manifesto: {0}', e)))

    # --------------------------------------------------------- sugestões
    def _on_name_change(self, *_):
        if self.suppress:
            return
        if self.sugg_job:
            self.after_cancel(self.sugg_job)
            self.sugg_job = None
        term = self.var_nome.get().strip()
        if len(term) < 2:
            self._hide_sugg()
            return
        self.sugg_job = self.after(350, lambda: self._suggest(term))

    def _suggest(self, term):
        self.sugg_job = None
        local = savefinder.local_suggest(savefinder.cached_index(), term)  # instantâneo, offline
        self._show_sugg(self._merge(local, self.sugg_cache.get(term.lower(), [])))
        if term.lower() not in self.sugg_cache:
            threading.Thread(target=self._online_suggest, args=(term,), daemon=True).start()

    def _online_suggest(self, term):
        try:
            self.q.put(("sugg", (term, savefinder.steam_suggest(term))))
        except Exception:  # sem internet: ficam só as sugestões locais
            self.q.put(("sugg", (term, [])))

    @staticmethod
    def _merge(*lists):
        seen, out = set(), []
        for lst in lists:
            for name, appid in lst:
                key = appid or name.lower()
                if key not in seen:
                    seen.add(key)
                    out.append((name, appid))
        return out[:12]

    def _show_sugg(self, items):
        self.sugg_items = items
        if not items:
            self._hide_sugg()
            return
        self.sugg.delete(0, "end")
        for name, appid in items:
            self.sugg.insert("end", T('  {0}   —   AppID {1}', name, appid) if appid else T('  {0}   —   sem AppID Steam', name))
        self.sugg.configure(height=min(len(items), 7))
        self.sugg.place(in_=self.ent_nome, relx=0, rely=1.0, relwidth=1.0)
        self.sugg.lift()

    def _hide_sugg(self):
        self.sugg.place_forget()

    def _focus_sugg(self, _event=None):
        if self.sugg.winfo_ismapped() and self.sugg_items:
            self.sugg.focus_set()
            self.sugg.selection_clear(0, "end")
            self.sugg.selection_set(0)
            self.sugg.activate(0)
        return "break"

    def _pick_sugg(self, event=None):
        if event is not None and event.type == tk.EventType.ButtonRelease:
            idx = self.sugg.nearest(event.y)
        else:
            sel = self.sugg.curselection()
            idx = sel[0] if sel else 0
        if not (0 <= idx < len(self.sugg_items)):
            return
        name, appid = self.sugg_items[idx]
        self.suppress = True
        self.var_nome.set(name)
        self.var_appid.set(str(appid) if appid else "")
        self.suppress = False
        self._hide_sugg()
        self._search()  # com o AppID público (ou o nome, se não for da Steam) em mãos, já pesquisa

    def _global_click(self, event):
        w = str(event.widget)
        for inside in (str(self.sugg), str(self.ent_nome)):
            if w == inside or w.startswith(inside + "."):
                return
        self._hide_sugg()

    # ------------------------------------------------------------- ações
    def _pick_folder(self):
        d = filedialog.askdirectory(title=T("Pasta de instalação do jogo"))
        if d:
            self.var_pasta.set(os.path.normpath(d))

    def _begin(self, status, cancelable=True, limpar=True):
        if limpar:
            self._hide_sugg()
            for i in self.tree.get_children():
                self.tree.delete(i)
            self.row_paths.clear()
            self.row_info.clear()
            self.row_mtime.clear()
            self.row_origin.clear()
            self.row_size.clear()
            self.row_backup.clear()
            self.grupos.clear()
            self.marcados.clear()
            self.sort_desc.clear()
            self._mark_sorted(None)
        self.busy = True
        self.cancel_event.clear()
        self.btn_search.configure(state="disabled")
        self.btn_all.configure(state="disabled")
        self.btn_update.configure(state="disabled")
        self.progress.configure(mode="indeterminate")
        self.progress.start()
        if cancelable:
            self.btn_cancel.configure(state="normal")
            self.btn_cancel.grid()
        self.var_status.set(status)

    def _cancel(self):
        """Interrompe a varredura em andamento."""
        self.cancel_event.set()
        self.btn_cancel.configure(state="disabled")
        self.var_status.set(T("Cancelando..."))

    def _search(self):
        if self.busy:
            return
        nome = self.var_nome.get().strip()
        appid = self.var_appid.get().strip()
        if appid and not appid.isdigit():
            messagebox.showwarning(APP_NAME, T("O AppID deve conter apenas números."))
            return
        if not (nome or appid):
            messagebox.showwarning(APP_NAME, T("Digite o nome do jogo ou o AppID."))
            return
        pasta = self.var_pasta.get().strip()
        args = dict(
            query=appid or nome,
            modo=MODOS[self.var_modo.get()],
            nome=nome if (appid and nome) else None,
            pastas_jogo=[pasta] if pasta else [],
            atualizar=False,
            profundo=self.var_deep.get(),
            filtrar=self.var_filter.get(),
            detalhado=True,
        )
        self._begin(T("Procurando..."))
        threading.Thread(target=self._worker_search, args=(args, nome, appid), daemon=True).start()

    def _with_info(self, rows, filtrar=False):
        """
        Acrescenta data, tamanho e se o tamanho é aproximado: (jogo, appid, caminho, origem, data, tamanho, aprox).
        Com filtrar=True, descarta pastas sem nenhum arquivo dentro. Retorna (linhas, quantas_foram_ocultadas).
        """
        self.q.put(("status", T("Lendo datas e tamanhos...")))
        out, ocultas = [], 0
        for r in rows:
            if self.cancel_event.is_set():
                raise savefinder.Cancelado()
            mt, size, aprox = savefinder.path_info(r[2])
            if filtrar and savefinder.pasta_vazia_improvavel(r[2], r[3]):
                ocultas += 1
                continue
            out.append((*r, mt, size, aprox))
        return out, ocultas

    def _worker_search(self, args, nome, appid):
        try:
            found = savefinder.find(cancelar=self.cancel_event.is_set, **args)  # [(caminho, origem)]
            rows, ocultas = self._with_info([(nome or "—", appid or "—", p, origem) for p, origem in found], args.get("filtrar", True))
            rows.sort(key=lambda r: r[4] or 0, reverse=True)  # mais recente primeiro
            savefinder.log_info(f"busca '{args['query']}': {len(rows)} resultado(s), {ocultas} pasta(s) vazia(s) ocultada(s)")
            self.q.put(("done", (rows, ("modificado", True), ocultas)))
        except savefinder.Cancelado:
            self.q.put(("cancelled", None))
        except Exception as e:  # noqa: BLE001
            savefinder.log_error("busca falhou", exc=True)
            self.q.put(("error", str(e)))

    # ------------------------------------------------ atualização do programa
    def _check_program_update(self):
        """Novas versões: procura no GitHub, baixa se houver e pergunta se quer instalar."""
        if self.busy:
            return
        if not savefinder.GITHUB_REPO:
            messagebox.showinfo(APP_NAME, T("A página do projeto no GitHub ainda não foi configurada neste programa "
                                "(GITHUB_REPO no savefinder.py)."))
            return
        self._begin(T("Procurando novas versões no GitHub..."), cancelable=False, limpar=False)
        threading.Thread(target=self._worker_program_update, daemon=True).start()

    def _worker_program_update(self):
        try:
            info = savefinder.check_update()
            if info["estado"] != "nova":
                self.q.put(("prog_done", info))
                return
            self.q.put(("status", T('Baixando a versão {0}...', info['versao'])))
            last = [0]

            def prog(feito, total):
                pct = int(feito * 100 / total)
                if pct != last[0]:
                    last[0] = pct
                    self.q.put(("status", T('Baixando a versão {0}... {1}% ({2} de {3})', info['versao'], pct, savefinder.fmt_size(feito), savefinder.fmt_size(total))))

            zip_path = savefinder.download_update(info, prog)
            self.q.put(("status", T("Conferindo o pacote baixado...")))
            raiz = savefinder.prepare_update(zip_path)
            self.q.put(("prog_ready", (info, raiz)))
        except Exception as e:  # noqa: BLE001
            savefinder.log_error("atualização do programa falhou", exc=True)
            self.q.put(("prog_done", {"estado": "erro", "erro": str(e), "atual": savefinder.APP_VERSION}))

    def _on_program_update_done(self, info):
        self._finish()
        self._update_confirmado = False
        est = info["estado"]
        if est == "em_dia":
            self.var_status.set(T('Você já está com a versão mais recente ({0}).', savefinder.APP_VERSION))
            messagebox.showinfo(APP_NAME, T('Você já está com a versão mais recente ({0}).', savefinder.APP_VERSION))
        elif est == "sem_release":
            self.var_status.set(T("Ainda não há versões publicadas no GitHub."))
            messagebox.showinfo(APP_NAME, T("Ainda não há nenhuma versão publicada na página do projeto."))
        else:
            self.var_status.set(T("Não consegui verificar novas versões."))
            messagebox.showwarning(APP_NAME, T('Não consegui verificar novas versões:\n{0}', info.get('erro') or est))

    def _on_program_update_ready(self, info, raiz):
        self._finish()
        ok, motivo = savefinder.pode_instalar_update()
        notas = (info.get("notas") or "").strip()
        notas = (T("\n\nNovidades:\n") + notas[:600] + ("..." if len(notas) > 600 else "")) if notas else ""
        notas += (T("\n\nAssinatura digital conferida: a atualização é do autor do programa.") if info.get("assinatura") == "ok"
                  else T("\n\nAviso: este programa não tem chave para conferir a assinatura digital; só o SHA-256 foi conferido."))
        self.var_status.set(T('Versão {0} baixada.', info['versao']))
        if not ok:
            self._update_confirmado = False
            messagebox.showwarning(APP_NAME, T('A versão {0} foi baixada, mas não posso instalar sozinho:\n{1}{2}', info['versao'], motivo, notas))
            return
        confirmado, self._update_confirmado = self._update_confirmado, False
        if not confirmado and not messagebox.askyesno(
                APP_NAME,
                T('A versão {0} foi baixada (você usa a {1}).{2}\n\nDeseja instalar agora?\n\nPara instalar, o programa precisa ser fechado. Ele será aberto de novo sozinho depois da atualização. Seus backups e configurações não são alterados.', info['versao'], savefinder.APP_VERSION, notas)):
            self.var_status.set(T('Versão {0} baixada; instalação adiada. Clique em "Novas versões" para instalar depois.', info['versao']))
            return
        self._quando_livre(lambda: self._instalar_update(raiz), T("A atualização será instalada assim que a tarefa atual terminar."))

    def _instalar_update(self, raiz):
        """Fecha o programa e troca os arquivos (só quando nenhuma tarefa com os backups está rodando)."""
        try:
            savefinder.aplicar_update(raiz)
        except Exception as e:  # noqa: BLE001
            savefinder.log_error("não consegui iniciar a instalação", exc=True)
            messagebox.showerror(APP_NAME, T('Não consegui iniciar a instalação:\n{0}', e))
            return
        self._quit()

    def _update_manifest(self):
        """Confere se há versão nova do manifesto do Ludusavi e atualiza sozinho."""
        if self.busy:
            return
        install = self._ask_install_yaml()
        self._begin(T("Verificando se há uma versão nova do manifesto..."), cancelable=False)
        threading.Thread(target=self._worker_update, args=(install,), daemon=True).start()

    def _worker_update(self, install):
        try:
            if install:
                self.q.put(("status", T("Instalando pyyaml...")))
                _pip_install("pyyaml")
            self.q.put(("update_done", savefinder.update_manifest()))
        except Exception as e:  # noqa: BLE001
            self.q.put(("update_done", {"estado": "erro", "total": 0, "antes": 0, "erro": str(e)}))

    def _scan_all(self):
        if self.busy:
            return
        pasta = self.var_pasta.get().strip()
        self._begin(T("Verificando todos os jogos conhecidos neste PC... (pode levar um pouco)"))
        threading.Thread(
            target=self._worker_all,
            args=([pasta] if pasta else [], False, self.var_filter.get()),
            daemon=True,
        ).start()

    def _worker_all(self, extra, update, filtrar):
        try:
            rows = savefinder.scan_all(
                progress=lambda i, n: self.q.put(("progress", (i, n))),
                extra_dirs=extra,
                update=update,
                filtrar=filtrar,
                cancelar=self.cancel_event.is_set,
            )
            rows, ocultas = self._with_info(rows, filtrar)
            savefinder.log_info(f"verificação geral: {len(rows)} resultado(s), {ocultas} pasta(s) vazia(s) ocultada(s)")
            self.q.put(("done", (rows, None, ocultas)))
        except savefinder.Cancelado:
            self.q.put(("cancelled", None))
        except Exception as e:  # noqa: BLE001
            savefinder.log_error("verificação geral falhou", exc=True)
            self.q.put(("error", str(e)))

    # ------------------------------------------------------- ordenação
    def _mark_sorted(self, col, desc=False):
        """Mostra a seta ▲/▼ no cabeçalho da coluna ordenada."""
        for c, title in self.headers.items():
            arrow = (" ▼" if desc else " ▲") if c == col else ""
            self.tree.heading("#0" if c == "jogo" else c, text=title + arrow)

    def _atualizar_coluna_backup(self):
        """Preenche "Último backup" de cada linha; marca com ⚠ quando o save mudou depois dele. Retorna quantas têm ⚠."""
        try:
            indice = savefinder.indice_backups()
        except Exception:  # noqa: BLE001  (a coluna é só informativa)
            savefinder.log_error("não consegui ler os backups para a coluna Último backup", exc=True)
            return 0
        velhos, estado = 0, {}
        for iid in self._folhas():
            u = savefinder.ultimo_backup(self.row_paths.get(iid, ""), indice)
            velho = bool(u) and savefinder.backup_desatualizado(self.row_mtime.get(iid, 0), u)
            estado[iid] = (u, velho)
            velhos += velho
            self.row_backup[iid] = u[0] if u else 0
            self.tree.set(iid, "backup", self._texto_backup(u, velho))
        for pai, filhos in self.grupos.items():  # linha-mãe: backup mais recente do jogo; ⚠ se algum caminho mudou depois
            feitos = [estado[f][0] for f in filhos if f in estado and estado[f][0]]
            u = max(feitos) if feitos else None
            self.row_backup[pai] = u[0] if u else 0
            self.tree.set(pai, "backup", self._texto_backup(u, any(estado.get(f, (0, False))[1] for f in filhos)))
        return velhos

    @staticmethod
    def _texto_backup(u, velho):
        if not u:
            return T("Nunca")
        return ("⚠ " if velho else "") + u[1][:16]

    # --------------------------------------------- resultados agrupados por jogo
    def _preencher_resultados(self, val):
        """Uma linha por caminho; jogos com vários caminhos viram um bloco (linha-mãe recolhida + uma linha por caminho)."""
        confirmado = CONFIRMADOS
        pasta = self.var_pasta.get().strip()
        blocos = {}
        for r in val:  # r = (jogo, appid, caminho, origem, data, tamanho, aproximado)
            appid_txt = "—" if r[1] in (None, "") else str(r[1])  # jogos fora da Steam não têm AppID
            blocos.setdefault((str(r[0]), appid_txt), []).append(r)
        for (jogo, appid_txt), rs in blocos.items():
            pai = ""
            if len(rs) > 1:
                confirmadas = [r for r in rs if r[3] in confirmado]
                base = confirmadas or rs
                lojas = [self._loja(r, pasta) for r in base]
                loja = next((x for x in lojas if x != "—"), "—")
                mt = max((r[4] or 0) for r in rs)
                tam = sum((r[5] or 0) for r in rs if not savefinder.is_reg(r[2]))
                aprox = any(r[6] for r in rs if not savefinder.is_reg(r[2]))
                pai = self.tree.insert(
                    "", "end", open=False, text=jogo, image=self._img_chk[0],
                    values=[appid_txt, loja, T(str(base[0][3])), savefinder.fmt_mtime(mt), "",
                            savefinder.fmt_size(tam, aprox), T('{0} caminhos', len(rs))],
                    tags=() if confirmadas else ("palpite",))
                self.grupos[pai] = []
                self.row_info[pai] = (jogo, appid_txt)
                self.row_mtime[pai] = mt
                self.row_size[pai] = tam
                self.row_origin[pai] = str(base[0][3])
            for r in rs:
                eh_reg = savefinder.is_reg(r[2])
                iid = self.tree.insert(
                    pai, "end", text=jogo, image=self._img_chk[0],
                    values=["" if pai else appid_txt, self._loja(r, pasta), T(str(r[3])),
                            savefinder.fmt_mtime(r[4]), "", "—" if eh_reg else savefinder.fmt_size(r[5], r[6]), str(r[2])],
                    tags=() if r[3] in confirmado else ("palpite",),
                )
                self.row_paths[iid] = str(r[2])
                self.row_info[iid] = (jogo, appid_txt)
                self.row_mtime[iid] = r[4] or 0
                self.row_origin[iid] = str(r[3])
                self.row_size[iid] = r[5] or 0
                if pai:
                    self.grupos[pai].append(iid)

    @staticmethod
    def _loja(r, pasta):
        loja = savefinder.loja_do_caminho(str(r[2]), pasta, "" if r[1] in (None, "") else str(r[1]), str(r[0])) or "—"
        return T(loja)

    def _folhas(self):
        """Todas as linhas de caminho (sem as linhas-mãe), na ordem em que aparecem."""
        out = []
        for i in self.tree.get_children():
            out += list(self.tree.get_children(i)) if i in self.grupos else [i]
        return out

    def _sel_folhas(self, todo_o_bloco=False):
        """
        Seleção em linhas de caminho. Linha-mãe selecionada = os caminhos confirmados do jogo (os palpites só entram
        se forem selecionados um a um), ou todos se o jogo só tiver palpites. todo_o_bloco=True: todos os caminhos.
        """
        sel = set()
        for i in self.tree.selection():
            if i in self.grupos:
                filhos = self.grupos[i]
                conf = [f for f in filhos if self.row_origin.get(f) in CONFIRMADOS]
                sel.update(filhos if todo_o_bloco or not conf else conf)
            else:
                sel.add(i)
        return [i for i in self._folhas() if i in sel]

    # ------------------------------------------------- caixinhas de marcar
    @staticmethod
    def _imagens_caixinha():
        """Desmarcada, marcada e parcial (18x18), desenhadas com tk.PhotoImage (não precisa do Pillow)."""
        n, azul, branco = 18, FOCUS, "#ffffff"
        imgs = []
        for estado in range(3):
            im = tk.PhotoImage(width=n, height=n)
            if estado == 0:
                for r in ((2, 2, 16, 4), (2, 14, 16, 16), (2, 2, 4, 16), (14, 2, 16, 16)):
                    im.put(CHECK_BORDER, to=r)
            else:
                im.put(azul, to=(2, 2, 16, 16))
                if estado == 1:  # ✓
                    for x, y in ((5, 9), (6, 10), (7, 11), (8, 10), (9, 9), (10, 8), (11, 7), (12, 6)):
                        im.put(branco, to=(x, y, x + 2, y + 2))
                else:  # —
                    im.put(branco, to=(5, 8, 13, 10))
            imgs.append(im)
        return imgs

    def _estado_bloco(self, pai):
        filhos = self.grupos.get(pai, [])
        n = sum(f in self.marcados for f in filhos)
        return 0 if n == 0 else (1 if n == len(filhos) else 2)

    def _pintar_caixinhas(self):
        for iid in self._folhas():
            self.tree.item(iid, image=self._img_chk[1 if iid in self.marcados else 0])
        for pai in self.grupos:
            self.tree.item(pai, image=self._img_chk[self._estado_bloco(pai)])

    def _alternar_caixinha(self, iid):
        """Linha de caminho: marca/desmarca. Linha do jogo: desmarcada -> marca os caminhos confirmados (ou todos,
        se só houver palpites); marcada ou parcial -> desmarca todos."""
        if iid in self.grupos:
            filhos = self.grupos[iid]
            if self._estado_bloco(iid) == 0:
                conf = [f for f in filhos if self.row_origin.get(f) in CONFIRMADOS]
                self.marcados.update(conf or filhos)
            else:
                self.marcados.difference_update(filhos)
        elif iid in self.row_paths:
            self.marcados.symmetric_difference_update({iid})
        self._pintar_caixinhas()
        n = len(self.marcados)
        self.var_status.set(T('{0} caminho(s) marcado(s) para o backup.', n) if n else T("Nenhum caminho marcado."))

    def _on_click(self, event):
        """Clique na caixinha (imagem da coluna Jogo) marca/desmarca sem mudar a seleção."""
        iid = self.tree.identify_row(event.y)
        if not iid or self.tree.identify_column(event.x) != "#0":
            return None
        if "image" not in str(self.tree.identify_element(event.x, event.y)):
            return None
        self._alternar_caixinha(iid)
        return "break"

    def _on_double(self, event):
        iid = self.tree.identify_row(event.y)
        if iid in self.grupos:  # linha-mãe: abre/fecha o bloco
            self.tree.item(iid, open=not self.tree.item(iid, "open"))
            return "break"
        self._open()
        return "break"

    def _sort_by(self, col):
        # primeiro clique: Modificado = mais recente primeiro; demais colunas = A→Z
        desc = not self.sort_desc.get(col, col not in ("modificado", "tamanho", "backup"))
        self.sort_desc[col] = desc
        if col == "modificado":
            key = lambda i: self.row_mtime.get(i, 0)
        elif col == "tamanho":
            key = lambda i: self.row_size.get(i, 0)
        elif col == "backup":
            key = lambda i: self.row_backup.get(i, 0)
        elif col == "appid":
            def key(i):
                v = str(self.tree.set(i, col))
                return (0, int(v), "") if v.isdigit() else (1, 0, v.lower())
        elif col == "jogo":
            key = lambda i: str(self.tree.item(i, "text")).lower()
        elif col == "caminho":  # linha-mãe ordena pelo primeiro caminho dela
            key = lambda i: (self.row_paths.get(self.grupos[i][0], "") if i in self.grupos else self.row_paths.get(i, "")).lower()
        else:
            key = lambda i: str(self.tree.set(i, col)).lower()
        for pai in [""] + list(self.grupos):
            items = list(self.tree.get_children(pai))
            items.sort(key=key, reverse=desc)
            for idx, i in enumerate(items):
                self.tree.move(i, pai, idx)
        self._mark_sorted(col, desc)

    # ---------------------------------------------------- fila de eventos
    def _poll(self):
        """Trata as mensagens das tarefas em segundo plano. Um erro numa delas vai para o log e o resto continua."""
        if self._saindo:
            return
        try:
            while not self._saindo:
                try:
                    kind, val = self.q.get_nowait()
                except queue.Empty:
                    break
                try:
                    self._tratar_mensagem(kind, val)
                except Exception:  # noqa: BLE001
                    savefinder.log_error(f"erro ao tratar a mensagem interna '{kind}'", exc=True)
                    self._erro_inesperado()
                    try:
                        self._tarefa_terminou()  # nada fica esperando por uma tarefa cujo fim deu erro
                    except Exception:  # noqa: BLE001
                        pass
        finally:
            if not self._saindo:
                self.after(100, self._poll)

    def _erro_inesperado(self):
        try:
            self.var_status.set(T("Ocorreu um erro inesperado (detalhes em savefinder.log). O programa continua funcionando."))
        except Exception:  # noqa: BLE001
            pass

    def report_callback_exception(self, exc, val, tb):
        """Erro num botão ou num after(): vai para o savefinder.log (no .exe não há console) e o programa segue."""
        savefinder.log_error("erro inesperado na interface:\n" + "".join(traceback.format_exception(exc, val, tb)))
        self._erro_inesperado()

    def _tratar_mensagem(self, kind, val):
        if kind == "status":
            self.var_status.set(val)
        elif kind == "progress":
            i, n = val
            if str(self.progress.cget("mode")) != "determinate":
                self.progress.stop()
                self.progress.configure(mode="determinate")
            self.progress.set(i / max(n, 1))
            self.var_status.set(T('Verificando jogos... {0}/{1}', i, n))
        elif kind == "sugg":
            term, online = val
            self.sugg_cache[term.lower()] = online
            if term == self.var_nome.get().strip() and not self.suppress:
                local = savefinder.local_suggest(savefinder.cached_index(), term)
                self._show_sugg(self._merge(local, online))
        elif kind == "prog_done":
            self._on_program_update_done(val)
        elif kind == "prog_ready":
            self._on_program_update_ready(*val)
        elif kind == "update_done":
            self._finish()
            estado = val["estado"]
            src = savefinder.manifest_source()
            total = len(src["jogos"]) or val["total"]
            fonte = T('Base em uso: {0}.', src['texto'])
            if estado == "atualizado":
                novos = total - val["antes"]
                extra = T(' ({0:+d} jogos)', novos) if val["antes"] else ""
                self.var_status.set(T('Manifesto atualizado: {0} jogos conhecidos{1}. {2}', total, extra, fonte))
                messagebox.showinfo(APP_NAME, T('Manifesto atualizado com sucesso!\n\nJogos conhecidos: {0}{1}\n{2}', total, extra, fonte))
            elif estado == "em_dia":
                self.var_status.set(T('O manifesto já está na versão mais recente ({0} jogos). {1}', total, fonte))
                messagebox.showinfo(APP_NAME, T('Você já está com a versão mais recente do manifesto.\n\nJogos conhecidos: {0}\n{1}', total, fonte))
            else:
                if src["fonte"] == "nenhum":
                    self.var_status.set(T("Não consegui atualizar o manifesto."))
                    messagebox.showwarning(APP_NAME, T('Não consegui atualizar o manifesto:\n{0}', val['erro']))
                else:
                    self.var_status.set(T('Não consegui atualizar o manifesto; continuo com a base atual. {0}', fonte))
                    messagebox.showwarning(APP_NAME,
                        T('Não consegui atualizar o manifesto:\n{0}\n\nO programa continua funcionando normalmente com a base atual ({1} jogos).\n{2}', val['erro'], total, fonte))
        elif kind == "restore_done":
            ok, erros = val
            self.rest_busy = False
            self.btn_restore.configure(state="normal")
            if ok and not erros:
                self.var_status.set(T('Restauração concluída: {0} item(ns).', ok))
                messagebox.showinfo(APP_NAME, T('Restauração concluída: {0} item(ns).\n\nAbra o jogo e confira o progresso.', ok))
            else:
                self.var_status.set(T("A restauração terminou com problemas."))
                messagebox.showwarning(APP_NAME, T('Restaurados: {0}\nCom problema: {1}\n\n', ok, len(erros)) + "\n".join(erros[:6]))
            if self.tabs.get() == T("Modo de restauração"):
                self._restore_refresh()
            self._tarefa_terminou()
        elif kind == "backup_done":
            ok, erros, base, njogos, auto = val
            self._liberar_backup(seguir=False)
            if ok:
                self._atualizar_coluna_backup()
            if ok and not erros and auto:
                self.var_status.set(T('Backup automático ({0}) concluído: {1} item(ns) em {2}', T(auto), ok, base))
                self._notify(T("Backup concluído"), T('{0} item(ns) de {1} jogo(s) — {2}', ok, njogos, T(auto)))
            elif auto:
                self.var_status.set(T("Backup automático terminou com problemas (veja savefinder.log)."))
                self._notify(T("Backup automático com problemas"), "\n".join(erros[:2]) or T("veja savefinder.log"))
            elif ok and not erros:
                self.var_status.set(T('Backup concluído em: {0}', base))
                messagebox.showinfo(APP_NAME, T('Backup concluído: {0} item(ns) de {1} jogo(s).\n\nSalvo em:\n{2}', ok, njogos, base))
            else:
                self.var_status.set(T("Backup terminou com problemas."))
                messagebox.showwarning(
                    APP_NAME,
                    T('Copiados: {0}\nCom erro: {1}\n\n', ok, len(erros)) + "\n".join(erros[:5]),
                )
            if self.tabs.get() == T("Modo de restauração") and not self.rest_run and not self.rest_busy:
                self._restore_refresh()  # o backup novo (ou os apagados pelo limite) já aparecem na lista
            self._tarefa_terminou()
        elif kind == "done":
            self._finish()
            val, marca, ocultas = val
            self._preencher_resultados(val)
            velhos = self._atualizar_coluna_backup()
            if marca:
                self.sort_desc[marca[0]] = marca[1]
                self._mark_sorted(*marca)
            if val:
                self.tree.selection_set(self.tree.get_children()[0])
                self.var_status.set(
                    T('{0} caminho(s) encontrado(s).', len(val))
                    + (T(' {0} pasta(s) vazia(s) ocultada(s).', ocultas) if ocultas else "")
                    + (T(' {0} jogo(s) com mais de um caminho agrupado(s): clique na setinha para ver cada um.', len(self.grupos)) if self.grupos else "")
                    + (T(' {0} com o save mais novo que o último backup (⚠).', velhos) if velhos else "")
                    + T(" Dê dois cliques para abrir a pasta."))
            elif ocultas:
                self.var_status.set(
                    T('Só havia {0} pasta(s) vazia(s) (ocultadas). Desmarque "Ocultar resultados improváveis" para vê-las.', ocultas))
            else:
                self.var_status.set(T("Nenhum caminho encontrado. Salve o jogo antes e tente a busca profunda."))
        elif kind == "cancelled":
            self._finish()
            self.var_status.set(T("Operação cancelada."))
        elif kind == "error":
            self._finish()
            self.var_status.set(T("Erro: ") + val + T("  (detalhes em savefinder.log)"))
        elif kind == "backup_check":
            self._on_backup_check(val)
        elif kind == "auto_backup":
            self._auto_backup(*val)
        elif kind == "callback":
            val()
        elif kind == "tray":
            if val == "abrir":
                self._show_window()
            elif val == "sair":
                self._pedir_para_sair(self._quit, T("O programa vai fechar assim que a tarefa atual terminar."))

    def _finish(self):
        self.busy = False
        self.progress.stop()
        self.progress.configure(mode="determinate")
        self.progress.set(0)
        self.btn_search.configure(state="normal")
        self.btn_all.configure(state="normal")
        self.btn_update.configure(state="normal")
        self.btn_cancel.grid_remove()

    # ------------------------------------------------------ resultados
    def _paths(self, items):
        return [self.row_paths.get(i, "") for i in items]

    def _open(self):
        """Abre a origem do save no Explorer: o arquivo destacado na pasta dele, ou a própria pasta."""
        sel = self._sel_folhas() or self._folhas()
        if not sel:
            self.var_status.set(T("Nenhum resultado para abrir."))
            return
        original = self._paths(sel)[0]
        try:
            if not original:
                raise ValueError(T("a linha selecionada não tem caminho"))
            if savefinder.is_reg(original):
                self._copy(original)
                messagebox.showinfo(
                    APP_NAME,
                    T("Este item é uma chave do registro do Windows, não uma pasta.\n\n"
                    "Copiei o caminho dela para a área de transferência. Abra o Regedit e cole na barra de endereço."))
                return
            p = os.path.normpath(original)
            if os.path.isfile(p):
                # linha de comando como texto: o Explorer exige o caminho entre aspas depois de "/select,"
                subprocess.Popen(f'explorer /select,"{p}"')
            else:
                while not os.path.isdir(p):  # pasta não existe mais: abre a mais próxima que existir
                    parent = os.path.dirname(p)
                    if parent == p or not parent:
                        raise FileNotFoundError(T('o caminho não existe: {0}', original))
                    p = parent
                try:
                    os.startfile(p)  # type: ignore[attr-defined]
                except Exception:
                    subprocess.Popen(f'explorer "{p}"')  # alternativa se o startfile falhar
            self.var_status.set(T("Aberto: {0}", p))
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(
                APP_NAME,
                T('Não consegui abrir:\n{0}\n\nMotivo: {1}: {2}', original or T('(sem caminho)'), type(e).__name__, e),
            )

    def _copy(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.var_status.set(T("Copiado para a área de transferência."))

    def _copy_selected(self):
        sel = self._sel_folhas(todo_o_bloco=True)
        if sel:
            self._copy("\n".join(self._paths(sel)))

    # --------------------------------------------- aba: jogos personalizados
    def _build_custom(self):
        fr = ctk.CTkFrame(self, fg_color="transparent")
        self.custom_frame = fr
        fr.grid_columnconfigure(1, weight=1)
        fr.grid_rowconfigure(0, weight=2)
        fr.grid_rowconfigure(5, weight=1)
        self.cg_rows = {}

        f1, self.cg_tree = self._make_table(
            fr, (("nome", T("Jogo"), 300), ("appid", "AppID", 100), ("n", T("Caminhos"), 90), ("amostra", T("Primeiro caminho"), 420)),
            "amostra", height=5)
        f1.grid(row=0, column=0, columnspan=3, sticky="nsew")
        self.cg_tree.bind("<<TreeviewSelect>>", self._custom_select)

        self._label(fr, T("Nome do jogo:")).grid(row=1, column=0, sticky="w", pady=(12, 4))
        self.var_cg_nome = tk.StringVar()
        self._entry(fr, self.var_cg_nome).grid(row=1, column=1, columnspan=2, sticky="ew", pady=(12, 4))
        self._label(fr, T("AppID Steam (opcional):")).grid(row=2, column=0, sticky="w", pady=4)
        self.var_cg_appid = tk.StringVar()
        self._entry(fr, self.var_cg_appid, width=170).grid(row=2, column=1, sticky="w", pady=4)
        self._label(fr, T("Caminho do save:")).grid(row=3, column=0, sticky="w", pady=4)
        self.var_cg_path = tk.StringVar()
        self._entry(fr, self.var_cg_path).grid(row=3, column=1, sticky="ew", pady=4, padx=(0, 10))
        botoes = ctk.CTkFrame(fr, fg_color="transparent")
        botoes.grid(row=3, column=2, sticky="e")
        self._button(botoes, T("Pasta..."), self._custom_pick_dir, kind=2, width=90).grid(row=0, column=0)
        self._button(botoes, T("Arquivo..."), self._custom_pick_file, kind=2, width=90).grid(row=0, column=1, padx=8)
        self._button(botoes, T("Adicionar"), self._custom_add_path, width=100).grid(row=0, column=2)
        ctk.CTkLabel(
            fr, text=T("Pasta, arquivo (aceita * e ?, ex.: C:\\Jogo\\Saves\\*.sav) ou chave do registro (HKEY_CURRENT_USER\\Software\\...)."),
            text_color=MUTED, font=self.f_small, anchor="w",
        ).grid(row=4, column=1, columnspan=2, sticky="w")

        self.cg_list = tk.Listbox(
            fr, height=5, activestyle="none", exportselection=False, bg=PANEL, fg=TEXT, selectbackground="#2f7be0",
            selectforeground="#ffffff", relief="flat", borderwidth=0, highlightthickness=1,
            highlightbackground=TABLE_BORDER, highlightcolor=TABLE_BORDER, font=("Segoe UI", 11),
        )
        self.cg_list.grid(row=5, column=1, sticky="nsew", pady=(8, 0), padx=(0, 10))
        self._button(fr, T("Remover caminho"), self._custom_remove_path, kind=2).grid(row=5, column=2, sticky="ne", pady=(8, 0))

        acts = ctk.CTkFrame(fr, fg_color="transparent")
        acts.grid(row=6, column=0, columnspan=3, sticky="w", pady=(12, 0))
        self._button(acts, T("Novo jogo"), self._custom_new, kind=2).grid(row=0, column=0)
        self._button(acts, T("Salvar jogo"), self._custom_save).grid(row=0, column=1, padx=10)
        self._button(acts, T("Excluir jogo"), self._custom_delete, kind=2).grid(row=0, column=2)
        self._button(acts, T("Exportar jogos..."), self._custom_export, kind=2).grid(row=0, column=3, padx=(30, 0))
        self._button(acts, T("Importar jogos..."), self._custom_import, kind=2).grid(row=0, column=4, padx=10)

    def _custom_refresh(self):
        for i in self.cg_tree.get_children():
            self.cg_tree.delete(i)
        self.cg_rows = {}
        for g in savefinder.load_custom_games():
            ps = g.get("paths", [])
            iid = self.cg_tree.insert("", "end", values=(g["name"], g.get("appid") or "—", len(ps), ps[0] if ps else ""))
            self.cg_rows[iid] = g

    def _custom_fill_list(self):
        self.cg_list.delete(0, "end")
        for x in self.custom_paths:
            self.cg_list.insert("end", "  " + x)

    def _custom_select(self, _event=None):
        sel = self.cg_tree.selection()
        g = self.cg_rows.get(sel[0]) if sel else None
        if not g:
            return
        self.var_cg_nome.set(g["name"])
        self.var_cg_appid.set(g.get("appid") or "")
        self.custom_paths = list(g.get("paths", []))
        self._custom_fill_list()

    def _custom_new(self):
        self.var_cg_nome.set("")
        self.var_cg_appid.set("")
        self.var_cg_path.set("")
        self.custom_paths = []
        self._custom_fill_list()
        self.cg_tree.selection_remove(*self.cg_tree.selection())

    def _custom_pick_dir(self):
        d = filedialog.askdirectory(title=T("Pasta do save"))
        if d:
            self.var_cg_path.set(os.path.normpath(d))

    def _custom_pick_file(self):
        f = filedialog.askopenfilename(title=T("Arquivo de save"))
        if f:
            self.var_cg_path.set(os.path.normpath(f))

    def _custom_add_path(self):
        p = self.var_cg_path.get().strip().strip('"')
        if not p:
            return
        if p not in self.custom_paths:
            self.custom_paths.append(p)
        self.var_cg_path.set("")
        self._custom_fill_list()

    def _custom_remove_path(self):
        sel = self.cg_list.curselection()
        if sel:
            del self.custom_paths[sel[0]]
            self._custom_fill_list()

    def _custom_save(self):
        self._custom_add_path()  # se ainda há um caminho digitado e não adicionado, adiciona
        nome = self.var_cg_nome.get().strip()
        appid = self.var_cg_appid.get().strip()
        if not nome:
            messagebox.showwarning(APP_NAME, T("Digite o nome do jogo."))
            return
        if appid and not appid.isdigit():
            messagebox.showwarning(APP_NAME, T("O AppID deve conter apenas números (ou ficar vazio)."))
            return
        if not self.custom_paths:
            messagebox.showwarning(APP_NAME, T("Adicione pelo menos um caminho de save."))
            return
        lista = [g for g in savefinder.load_custom_games() if g["name"].lower() != nome.lower()]
        lista.append({"name": nome, "appid": appid, "paths": list(self.custom_paths)})
        lista.sort(key=lambda g: g["name"].lower())
        if savefinder.save_custom_games(lista):
            self._custom_refresh()
            self.var_status.set(T('"{0}" salvo. Ele aparece nas sugestões, na verificação, no backup e na restauração.', nome))
        else:
            messagebox.showerror(APP_NAME, T("Não consegui salvar o arquivo de jogos personalizados (veja savefinder.log)."))

    def _custom_delete(self):
        sel = self.cg_tree.selection()
        g = self.cg_rows.get(sel[0]) if sel else None
        if not g:
            messagebox.showinfo(APP_NAME, T("Selecione um jogo na lista."))
            return
        if messagebox.askyesno(T("Excluir jogo"), T('Remover "{0}" dos jogos personalizados?\n\n(Os backups já feitos não são apagados.)', g['name'])):
            savefinder.save_custom_games([x for x in savefinder.load_custom_games() if x["name"] != g["name"]])
            self._custom_new()
            self._custom_refresh()

    def _custom_export(self):
        if not savefinder.load_custom_games():
            messagebox.showinfo(APP_NAME, T("Ainda não há jogos personalizados para exportar."))
            return
        destino = filedialog.asksaveasfilename(
            title=T("Exportar jogos personalizados"), defaultextension=".json",
            initialfile="jogos_personalizados_AcheMeuSave.json", filetypes=[("JSON", "*.json")])
        if not destino:
            return
        try:
            n, fixos = savefinder.exportar_jogos(destino)
        except Exception as e:  # noqa: BLE001
            savefinder.log_error("exportar jogos falhou", exc=True)
            messagebox.showerror(APP_NAME, T("Não consegui exportar: {0}", e))
            return
        msg = T('{0} jogo(s) exportado(s) para:\n{1}\n\nO arquivo funciona em outro PC: as pastas do usuário viram marcadores e o seu nome de usuário do Windows e os IDs de conta Steam não vão nele.', n, destino)
        if fixos:
            msg += T('\n\n{0} caminho(s) fora da pasta do usuário (ex.: D:\\Jogos) continuam fixos: só funcionam se o outro PC tiver a mesma pasta.', fixos)
        self.var_status.set(T('{0} jogo(s) exportado(s).', n))
        messagebox.showinfo(T("Exportar jogos personalizados"), msg)

    def _custom_import(self):
        arquivo = filedialog.askopenfilename(title=T("Importar jogos personalizados"), filetypes=[("JSON", "*.json")])
        if not arquivo:
            return
        try:
            leitura = savefinder.ler_importacao(arquivo)
        except ValueError as e:
            messagebox.showerror(T("Importar jogos personalizados"), str(e))
            return
        except Exception as e:  # noqa: BLE001
            savefinder.log_error("importar jogos falhou", exc=True)
            messagebox.showerror(T("Importar jogos personalizados"), T("Não consegui ler o arquivo: {0}", e))
            return
        novos, conflitos, iguais = leitura["novos"], leitura["conflitos"], leitura["iguais"]
        if not novos and not conflitos:
            messagebox.showinfo(T("Importar jogos personalizados"),
                                T('Nada para importar: os {0} jogo(s) do arquivo já estão cadastrados aqui, iguais.', len(iguais)))
            return
        substituir = False
        if conflitos:
            nomes = "\n".join("• " + g["name"] for g in conflitos[:12]) + ("\n..." if len(conflitos) > 12 else "")
            resp = messagebox.askyesnocancel(
                T("Importar jogos personalizados"),
                T('{0} jogo(s) novo(s) no arquivo.\n\n{1} jogo(s) já existem aqui com outros caminhos:\n{2}\n\nSim: substituir pelos do arquivo.\nNão: manter os seus (importa só os novos).\nCancelar: não importar nada.', len(novos), len(conflitos), nomes))
            if resp is None:
                return
            substituir = bool(resp)
        try:
            n, trocados = savefinder.aplicar_importacao(leitura, substituir)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(APP_NAME, str(e))
            return
        self._custom_refresh()
        self.var_status.set(T('Importação concluída: {0} novo(s), {1} substituído(s).', n, trocados))
        messagebox.showinfo(T("Importar jogos personalizados"),
                            T('Importação concluída: {0} novo(s), {1} substituído(s).', n, trocados)
                            + T('\n\nConfira os caminhos na lista: pastas fora da pasta do usuário só funcionam se existirem neste PC.'))

    # ------------------------------------------------------ aba: configurações
    def _build_settings(self):
        fr = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.settings_frame = fr
        fr.grid_columnconfigure(1, weight=1)

        def checkbox(linha, texto, var, command=None):
            c = ctk.CTkCheckBox(
                fr, text=texto, variable=var, command=command, checkbox_width=22, checkbox_height=22, corner_radius=6,
                border_width=2, border_color=CHECK_BORDER, fg_color="#2f7be0", hover_color="#3d8bf0",
                text_color=TEXT, font=self.f_normal)
            c.grid(row=linha, column=0, columnspan=3, sticky="w", pady=5)
            return c

        def titulo(linha, texto):
            ctk.CTkLabel(fr, text=texto, text_color="#7fb4ff", font=self.f_bold, anchor="w").grid(
                row=linha, column=0, columnspan=3, sticky="w", pady=(16, 2))

        titulo(0, T("Backups"))
        self._label(fr, T("Pasta dos backups:")).grid(row=1, column=0, sticky="w", pady=6)
        self.var_pasta_bk = tk.StringVar()
        self._entry(fr, self.var_pasta_bk).grid(row=1, column=1, sticky="ew", padx=(0, 10), pady=6)
        b1 = ctk.CTkFrame(fr, fg_color="transparent")
        b1.grid(row=1, column=2, sticky="e")
        self._button(b1, T("Procurar..."), self._pick_backup_dir, width=120).grid(row=0, column=0)
        self._button(b1, T("Abrir"), self._open_backups_dir, kind=2, width=80).grid(row=0, column=1, padx=(8, 0))
        ctk.CTkLabel(fr, text=T("Vazio = pasta \"Meus Saves\" ao lado do programa. Pode ser outro disco ou uma pasta do OneDrive."),
                     text_color=MUTED, font=self.f_small, anchor="w").grid(row=2, column=1, columnspan=2, sticky="w")
        self._label(fr, T("Avisar acima de (MB):")).grid(row=3, column=0, sticky="w", pady=6)
        self.var_limite = tk.StringVar()
        self._entry(fr, self.var_limite, width=110).grid(row=3, column=1, sticky="w", pady=6)
        self.var_verificar = tk.BooleanVar(value=True)
        self.var_verif_rest = tk.BooleanVar(value=True)
        self.var_longos = tk.BooleanVar(value=True)
        checkbox(4, T("Conferir a cópia depois de copiar (recomendado)"), self.var_verificar)
        checkbox(5, T("Conferir a integridade do backup antes de restaurar (recomendado)"), self.var_verif_rest)
        checkbox(6, T("Suporte a caminhos longos, acima de 260 caracteres (recomendado)"), self.var_longos)

        titulo(7, T("Bandeja e inicialização"))
        self.var_bandeja = tk.BooleanVar(value=False)
        self.var_iniciar = tk.BooleanVar(value=False)
        checkbox(8, T("Continuar rodando na bandeja do Windows ao fechar a janela"), self.var_bandeja)
        self.var_bandeja.trace_add("write", lambda *_: self._bandeja_mudou())
        checkbox(9, T("Iniciar com o Windows (abre escondido na bandeja, se a opção acima estiver ligada)"), self.var_iniciar)

        titulo(10, T("Backups automáticos"))
        self.var_auto = tk.BooleanVar(value=False)
        self.var_periodico = tk.BooleanVar(value=False)
        checkbox(11, T("Backup automático quando um jogo vigiado fechar"), self.var_auto)
        checkbox(12, T("Backup periódico enquanto o jogo está aberto (escolha os jogos abaixo)"), self.var_periodico,
                 command=self._update_periodic_ui)
        self._label(fr, T("Repetir a cada (minutos):")).grid(row=13, column=0, sticky="w", pady=6)
        self.var_intervalo = tk.StringVar()
        self.ent_intervalo = self._entry(fr, self.var_intervalo, width=110)
        self.ent_intervalo.grid(row=13, column=1, sticky="w", pady=6)
        self.var_limitar = tk.BooleanVar(value=False)
        checkbox(14, T("Limitar os backups automáticos de cada jogo"), self.var_limitar, command=self._update_limite_ui)
        self._label(fr, T("Manter os últimos (por jogo):")).grid(row=15, column=0, sticky="w", pady=6)
        self.var_limite_n = tk.StringVar()
        self.ent_limite_n = self._entry(fr, self.var_limite_n, width=110)
        self.ent_limite_n.grid(row=15, column=1, sticky="w", pady=6)
        ctk.CTkLabel(fr, text=T("Depois de cada backup automático (\"ao fechar\" ou periódico), os automáticos mais antigos daquele jogo "
                              "são apagados até sobrar esse número. Backups manuais nunca são apagados. Para um número diferente "
                              "em um jogo, use \"Limite do jogo...\" no Modo de restauração."),
                     text_color=MUTED, font=self.f_small, anchor="w", justify="left", wraplength=760).grid(
            row=16, column=0, columnspan=3, sticky="w")

        self._label(fr, T("Jogos vigiados:")).grid(row=17, column=0, sticky="nw", pady=(12, 4))
        ctk.CTkLabel(fr, text=T("Para vigiar um jogo, selecione-o na tabela do Modo de backup e clique em \"Vigiar jogo\". "
                              "O periódico funciona com jogos que têm autosave e com os que não têm."),
                     text_color=MUTED, font=self.f_small, anchor="w", justify="left", wraplength=760).grid(
            row=18, column=0, columnspan=3, sticky="w")
        f, self.vg_tree = self._make_table(
            fr, (("jogo", T("Jogo"), 260), ("pasta", T("Pasta do jogo"), 300), ("n", T("Caminhos"), 80), ("per", T("Periódico"), 130)), "pasta", height=5)
        f.grid(row=19, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        v = ctk.CTkFrame(fr, fg_color="transparent")
        v.grid(row=20, column=0, columnspan=3, sticky="w", pady=(10, 0))
        self._button(v, T("Remover vigiado"), self._remove_watch, kind=2).grid(row=0, column=0)
        self.btn_periodico = self._button(v, T("Ligar/desligar periódico no jogo"), self._toggle_periodic, kind=2)
        self.btn_periodico.grid(row=0, column=1, padx=10)
        self._button(v, T("Periódico: nova versão / substituir"), self._toggle_periodic_modo, kind=2).grid(row=0, column=2)
        ctk.CTkLabel(v, text=T("\"Substituir\": enquanto o jogo está aberto, cada backup periódico troca o anterior da mesma sessão "
                              "(fica 1 por vez que você joga). Backups manuais e \"ao fechar\" nunca são substituídos."),
                     text_color=MUTED, font=self.f_small, anchor="w", justify="left", wraplength=760).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(8, 0))

        titulo(21, T("Ferramentas"))
        t = ctk.CTkFrame(fr, fg_color="transparent")
        t.grid(row=22, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self._button(t, T("Salvar configurações"), self._settings_save).grid(row=0, column=0)
        self._button(t, T("Diagnóstico"), self._run_diagnostico, kind=2).grid(row=0, column=1, padx=10)
        self._button(t, T("Autoteste"), self._run_autoteste, kind=2).grid(row=0, column=2)
        self._button(t, T("Abrir log"), self._open_log, kind=2).grid(row=0, column=3, padx=10)
        self._button(t, T("Abrir pasta do programa"), self._open_program_dir, kind=2).grid(row=0, column=4)
        self._button(t, T("Copiar log (sem dados pessoais)"), self._copy_log_anonimo, kind=2).grid(row=1, column=0, columnspan=2, pady=(8, 0), sticky="w")

        titulo(23, T("Atualização do programa"))
        u = ctk.CTkFrame(fr, fg_color="transparent")
        u.grid(row=24, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self.btn_novas = self._button(u, T("Novas versões"), self._check_program_update)
        self.btn_novas.grid(row=0, column=0)
        modo = ".exe" if getattr(sys, "frozen", False) else "Python"
        ctk.CTkLabel(u, text=T('Versão instalada: {0} ({1}). Procura no GitHub; se houver versão nova, baixa e pergunta se quer instalar.', savefinder.APP_VERSION, modo),
                     text_color=MUTED, font=self.f_small, anchor="w", justify="left", wraplength=640).grid(row=0, column=1, padx=12)

        titulo(25, T("Idioma"))
        li = ctk.CTkFrame(fr, fg_color="transparent")
        li.grid(row=26, column=0, columnspan=3, sticky="w", pady=(4, 0))
        self._label(li, T("Idioma da interface:")).grid(row=0, column=0, sticky="w")
        self.idiomas_map = {nome: cod for cod, nome in savefinder.IDIOMAS.items()}
        self.var_idioma = tk.StringVar(value=savefinder.IDIOMAS.get(self.cfg.get("idioma", "pt-BR"), savefinder.IDIOMAS["pt-BR"]))
        self.cmb_idioma = ctk.CTkOptionMenu(
            li, values=list(self.idiomas_map), variable=self.var_idioma, command=self._on_idioma, width=220,
            fg_color=COMBO_BG, button_color=COMBO_BG, button_hover_color=BTN_HOVER, text_color=TEXT, font=self.f_normal,
            dropdown_fg_color=COMBO_BG, dropdown_hover_color=BTN_HOVER, dropdown_text_color=TEXT, dropdown_font=self.f_normal)
        self.cmb_idioma.grid(row=0, column=1, padx=12)
        ctk.CTkLabel(li, text=T("Português (Brasil) é o idioma padrão. A mudança é aplicada ao reiniciar o programa."),
                     text_color=MUTED, font=self.f_small, anchor="w").grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

    def _on_idioma(self, nome):
        """Escolheu outro idioma: grava e oferece reiniciar para aplicar."""
        cod = self.idiomas_map.get(nome, "pt-BR")
        if cod == self.cfg.get("idioma", "pt-BR"):
            return
        self.cfg["idioma"] = cod
        savefinder.save_settings(self.cfg)
        if messagebox.askyesno(APP_NAME, T("Idioma alterado para {0}. Reiniciar o programa agora para aplicar?", nome)):
            self._quando_livre(self._reiniciar_agora, T("O programa vai reiniciar no novo idioma assim que a tarefa atual terminar."))
        else:
            self.var_status.set(T("O idioma será aplicado na próxima vez que o programa for aberto."))

    def _reiniciar_agora(self):
        try:
            savefinder.reiniciar_programa()
        except Exception as e:  # noqa: BLE001
            savefinder.log_error("não consegui reiniciar", exc=True)
            messagebox.showerror(APP_NAME, T("Não consegui reiniciar o programa:\n{0}", e))
            return
        self._quit()

    def _update_limite_ui(self):
        self.ent_limite_n.configure(state="normal" if self.var_limitar.get() else "disabled")

    def _texto_limite(self, n):
        return T("manter todos") if not n else T("manter os últimos {0}", n)

    def _update_periodic_ui(self):
        estado = "normal" if self.var_periodico.get() else "disabled"
        self.btn_periodico.configure(state=estado)
        self.ent_intervalo.configure(state=estado)

    def _settings_to_ui(self):
        c = self.cfg
        self.var_pasta_bk.set(c.get("pasta_backups", ""))
        self.var_limite.set(str(c.get("limite_mb", 500)))
        self.var_verificar.set(bool(c.get("verificar_copia", True)))
        self.var_verif_rest.set(bool(c.get("verificar_antes_restaurar", True)))
        self.var_longos.set(bool(c.get("caminhos_longos", True)))
        self.var_bandeja.set(bool(c.get("bandeja", False)))
        self.var_iniciar.set(bool(savefinder.iniciar_com_windows_ativo()))
        self.var_auto.set(bool(c.get("backup_automatico", False)))
        self.var_periodico.set(bool(c.get("periodico_ativo", False)))
        self.var_intervalo.set(str(c.get("intervalo_min", 15)))
        self.var_limitar.set(bool(c.get("limitar_auto", False)))
        self.var_limite_n.set(str(c.get("limite_auto", 5) or 5))
        self._update_periodic_ui()
        self._update_limite_ui()
        for i in self.vg_tree.get_children():
            self.vg_tree.delete(i)
        for n, g in enumerate(c.get("vigiados", [])):
            self.vg_tree.insert("", "end", iid=str(n), values=(
                g["jogo"], g.get("pasta", ""), len(g.get("caminhos", [])), self._texto_periodico(g)))

    def _settings_save(self):
        try:
            limite = int(self.var_limite.get().strip() or "500")
            intervalo = int(self.var_intervalo.get().strip() or "15")
            if limite <= 0 or intervalo <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning(APP_NAME, T("O limite de tamanho (MB) e o intervalo (minutos) devem ser números inteiros maiores que zero."))
            return
        limitar = bool(self.var_limitar.get())
        try:
            manter = int(self.var_limite_n.get().strip() or "5")
            if manter <= 0:
                raise ValueError
        except ValueError:
            if limitar:
                messagebox.showwarning(APP_NAME, T("O número de backups a manter deve ser um número inteiro maior que zero."))
                return
            manter = int(self.cfg.get("limite_auto", 5) or 5)
        self._limite_novo = (limitar, manter, [])
        antes = savefinder._inteiro(self.cfg.get("limite_auto"), 5) if self.cfg.get("limitar_auto") else 0
        if limitar and (not antes or manter < antes):  # ligou ou diminuiu (se não, a pergunta já foi feita)
            excesso = self._excedentes(dict(self.cfg, limitar_auto=True, limite_auto=manter))
            if excesso:
                resp = messagebox.askyesnocancel(T("Limite de backups"), T(
                    "Com esse limite, {0} backup(s) automático(s) antigo(s) de {1} jogo(s) passam do limite.\n\n"
                    "Sim: apagar agora.\nNão: apagar só no próximo backup automático de cada jogo.\nCancelar: não salvar.",
                    len(excesso), len({r["pasta_jogo"] for r in excesso})))
                if resp is None:
                    return
                if resp:
                    self._limite_novo = (limitar, manter, excesso)
        pasta = self.var_pasta_bk.get().strip()
        if pasta:
            try:
                os.makedirs(pasta, exist_ok=True)
            except OSError as e:
                messagebox.showwarning(APP_NAME, T('Não consegui usar essa pasta de backups:\n{0}', e))
                return
        # a bandeja precisa de pystray + Pillow: oferece instalar
        if self.var_bandeja.get() and not self._tray_deps_ok() and not getattr(sys, "frozen", False):
            if messagebox.askyesno(T("Componentes necessários"),
                                   T("A bandeja do Windows precisa dos componentes 'pystray' e 'Pillow'.\n\n"
                                   "Instalar agora automaticamente? (precisa de internet)")):
                self.var_status.set(T("Instalando pystray e Pillow..."))

                def instalar():
                    ok = _pip_install("pystray") and _pip_install("pillow")
                    self.q.put(("callback", lambda: self._finish_settings_save(limite, intervalo, pasta, ok)))

                threading.Thread(target=instalar, daemon=True).start()
                return
            self.var_bandeja.set(False)
        self._finish_settings_save(limite, intervalo, pasta, True)

    def _finish_settings_save(self, limite, intervalo, pasta, deps_ok):
        if self.var_bandeja.get() and not (deps_ok and self._tray_deps_ok()):
            self.var_bandeja.set(False)
            messagebox.showwarning(APP_NAME, T("Não consegui instalar os componentes da bandeja; a opção foi desligada."))
        # iniciar com o Windows (independente da bandeja)
        if self.var_iniciar.get() != savefinder.iniciar_com_windows_ativo():
            ok, msg = savefinder.definir_iniciar_com_windows(self.var_iniciar.get())
            if not ok:
                messagebox.showwarning(APP_NAME, T('Não consegui alterar a inicialização com o Windows:\n{0}', msg))
                self.var_iniciar.set(savefinder.iniciar_com_windows_ativo())
        self.cfg.update(
            pasta_backups=pasta, limite_mb=limite, intervalo_min=intervalo,
            verificar_copia=self.var_verificar.get(), verificar_antes_restaurar=self.var_verif_rest.get(),
            caminhos_longos=self.var_longos.get(), bandeja=self.var_bandeja.get(), iniciar_windows=self.var_iniciar.get(),
            backup_automatico=self.var_auto.get(), periodico_ativo=self.var_periodico.get())
        limitar, manter, apagar = getattr(self, "_limite_novo", (self.cfg.get("limitar_auto", False), self.cfg.get("limite_auto", 5), []))
        self.cfg.update(limitar_auto=limitar, limite_auto=manter)
        savefinder.save_settings(self.cfg)
        savefinder._long_cache[0] = 0  # relê o suporte a caminhos longos já
        self._restart_vigia()
        if self.cfg["bandeja"]:
            self._start_tray()
        else:
            self._stop_tray()
        self.var_status.set(T("Configurações salvas."))
        if apagar:
            self._limpar_excedentes(apagar)

    def _excedentes(self, cfg, pastas=None):
        try:
            return savefinder.backups_alem_do_limite(pastas, cfg)
        except Exception:  # noqa: BLE001
            savefinder.log_error("não consegui calcular o limite de backups", exc=True)
            return []

    def _limpar_excedentes(self, lista, depois=None):
        """Apaga agora os backups automáticos que passaram do limite (em segundo plano, como uma tarefa)."""
        tarefa = self._tarefa_backups()
        if tarefa:
            self.var_status.set(T("{0} Os backups antigos serão apagados no próximo backup automático de cada jogo.", tarefa))
            return
        self._limpando = True
        self.btn_backup.configure(state="disabled")

        def trabalho():
            try:
                n, erros = savefinder.aplicar_limite(lista)
            except Exception as e:  # noqa: BLE001
                savefinder.log_error("limite de backups falhou", exc=True)
                n, erros = 0, [f"{type(e).__name__}: {e}"]
            self.q.put(("callback", lambda: self._fim_limpeza(n, erros, depois)))

        self.var_status.set(T("Apagando backups automáticos antigos..."))
        threading.Thread(target=trabalho, daemon=True).start()

    def _fim_limpeza(self, n, erros, depois=None):
        self._limpando = False
        self.btn_backup.configure(state="normal")
        self.var_status.set(T("Limite de backups: {0} backup(s) automático(s) antigo(s) apagado(s).", n))
        if erros:
            messagebox.showwarning(APP_NAME, T("Alguns arquivos não puderam ser apagados:\n\n") + "\n".join(erros[:5]))
        if depois:
            depois()
        self._tarefa_terminou()

    def _limite_jogo(self):
        """Janela para escolher quantos backups automáticos manter do jogo selecionado no Modo de restauração."""
        run = self.rest_run
        if not run:
            messagebox.showinfo(APP_NAME, T("Selecione um backup do jogo na lista de cima."))
            return
        chave = savefinder.chave_jogo_backup(run["pasta_jogo"])
        por_jogo = dict(self.cfg.get("limites_jogo") or {})
        geral = savefinder.limite_do_jogo("", dict(self.cfg, limites_jogo={}))
        atual = por_jogo.get(chave)
        modo = tk.StringVar(value="geral" if atual is None else ("todos" if not atual else "ultimos"))
        numero = tk.StringVar(value=str(atual or geral or 5))

        win = ctk.CTkToplevel(self)
        _icone_secundaria(win)
        win.title(T("Limite do jogo"))
        win.configure(fg_color=BG)
        win.resizable(False, False)
        win.transient(self)
        corpo = ctk.CTkFrame(win, fg_color="transparent")
        corpo.pack(fill="both", expand=True, padx=24, pady=(20, 8))
        ctk.CTkLabel(corpo, text=run["jogo"], text_color=TEXT,
                     font=ctk.CTkFont(family="Segoe UI", size=17, weight="bold"), anchor="w", justify="left").pack(fill="x")
        ctk.CTkLabel(corpo, text=T("Quantos backups automáticos (\"ao fechar\" e periódico) manter deste jogo. "
                                   "Backups manuais nunca são apagados."),
                     text_color=MUTED, font=self.f_small, anchor="w", justify="left", wraplength=460).pack(fill="x", pady=(4, 10))

        def radio(valor, texto):
            ctk.CTkRadioButton(corpo, text=texto, variable=modo, value=valor, command=lambda: ajustar(),
                               fg_color="#2f7be0", hover_color="#3d8bf0", border_color=CHECK_BORDER,
                               text_color=TEXT, font=self.f_normal).pack(anchor="w", pady=4)

        radio("geral", T("Seguir as Configurações ({0})", self._texto_limite(geral)))
        radio("todos", T("Manter todos"))
        linha = ctk.CTkFrame(corpo, fg_color="transparent")
        ctk.CTkRadioButton(linha, text=T("Manter só os últimos:"), variable=modo, value="ultimos", command=lambda: ajustar(),
                           fg_color="#2f7be0", hover_color="#3d8bf0", border_color=CHECK_BORDER,
                           text_color=TEXT, font=self.f_normal).pack(side="left")
        ent = self._entry(linha, numero, width=80)
        ent.pack(side="left", padx=(8, 0))
        linha.pack(anchor="w", pady=4)

        def ajustar():
            ent.configure(state="normal" if modo.get() == "ultimos" else "disabled")

        ajustar()
        barra = ctk.CTkFrame(win, fg_color="transparent")
        barra.pack(fill="x", padx=24, pady=(10, 20))

        def salvar():
            escolha = modo.get()
            if escolha == "ultimos":
                try:
                    n = int(numero.get().strip())
                    if n <= 0:
                        raise ValueError
                except ValueError:
                    messagebox.showwarning(APP_NAME, T("O número de backups a manter deve ser um número inteiro maior que zero."), parent=win)
                    return
                por_jogo[chave] = n
            elif escolha == "todos":
                por_jogo[chave] = 0
            else:
                por_jogo.pop(chave, None)
            win.destroy()
            self.cfg["limites_jogo"] = por_jogo
            savefinder.save_settings(self.cfg)
            efetivo = savefinder.limite_do_jogo(chave, self.cfg)
            texto = self._texto_limite(efetivo)
            if escolha == "geral":
                texto = T("segue as Configurações ({0})", texto)
            self.var_status.set(T('Limite de "{0}": {1}.', run["jogo"], texto))
            excesso = self._excedentes(self.cfg, [run["pasta_jogo"]])
            if excesso and messagebox.askyesno(T("Limite de backups"), T(
                    'Apagar agora {0} backup(s) automático(s) antigo(s) de "{1}"?\n\n'
                    "Não: eles serão apagados no próximo backup automático deste jogo.", len(excesso), run["jogo"])):
                self._limpar_excedentes(excesso, depois=self._restore_refresh)

        self._button(barra, T("Salvar"), salvar).pack(side="right")
        self._button(barra, T("Cancelar"), win.destroy, kind=2).pack(side="right", padx=(0, 10))
        win.after(50, lambda: (win.lift(), win.focus_force()))
        return win

    @staticmethod
    def _texto_periodico(g):
        if not g.get("periodico"):
            return T("Não")
        return T("Substitui") if g.get("periodico_modo") == "substituir" else T("Nova versão")

    def _toggle_periodic_modo(self):
        sel = self.vg_tree.selection()
        if not sel:
            messagebox.showinfo(APP_NAME, T("Selecione um jogo na lista de vigiados."))
            return
        idx = int(sel[0])
        lista = [dict(g) for g in self.cfg.get("vigiados", [])]
        if 0 <= idx < len(lista):
            g = lista[idx]
            g["periodico_modo"] = "novo" if g.get("periodico_modo") == "substituir" else "substituir"
            self.cfg["vigiados"] = lista
            savefinder.save_settings(self.cfg)
            self._settings_to_ui()
            self.vg_tree.selection_set(str(idx))
            if not g.get("periodico"):
                self.var_status.set(T("Modo guardado. O periódico deste jogo está desligado: ligue-o para valer."))
            else:
                self.var_status.set(T('Periódico de "{0}": {1}.', g["jogo"], self._texto_periodico(g)))

    def _toggle_periodic(self):
        sel = self.vg_tree.selection()
        if not sel:
            messagebox.showinfo(APP_NAME, T("Selecione um jogo na lista de vigiados."))
            return
        idx = int(sel[0])
        lista = [dict(g) for g in self.cfg.get("vigiados", [])]
        if 0 <= idx < len(lista):
            lista[idx]["periodico"] = not lista[idx].get("periodico")
            self.cfg["vigiados"] = lista
            savefinder.save_settings(self.cfg)
            self._settings_to_ui()
            self.vg_tree.selection_set(str(idx))

    # --------------------------------------------- diagnóstico e autoteste
    def _show_report(self, titulo, linhas):
        win = ctk.CTkToplevel(self)
        _icone_secundaria(win)
        win.title(titulo)
        win.geometry("900x600")
        win.configure(fg_color=BG)
        win.transient(self)
        box = ctk.CTkTextbox(win, font=("Consolas", 12), fg_color=PANEL, text_color=TEXT, border_width=1, border_color=TABLE_BORDER)
        box.pack(fill="both", expand=True, padx=14, pady=(14, 6))
        original = "\n".join(linhas)
        oculto = [None]  # calculado só quando for preciso (lê as contas do PC)
        atual = [original]
        anonimo = tk.BooleanVar(value=True)

        def mostrar():
            if anonimo.get():
                if oculto[0] is None:
                    oculto[0] = savefinder.ocultar_dados_pessoais(original)
                atual[0] = oculto[0]
            else:
                atual[0] = original
            box.configure(state="normal")
            box.delete("1.0", "end")
            box.insert("1.0", atual[0])

        ctk.CTkCheckBox(
            win, text=T("Ocultar dados pessoais (usuário, contas e IDs)"), variable=anonimo, command=mostrar,
            checkbox_width=22, checkbox_height=22, corner_radius=6, border_width=2, border_color=CHECK_BORDER,
            fg_color="#2f7be0", hover_color="#3d8bf0", text_color=TEXT, font=self.f_normal).pack(anchor="w", padx=16, pady=(0, 6))
        mostrar()
        barra = ctk.CTkFrame(win, fg_color="transparent")
        barra.pack(pady=(0, 12))
        self._button(barra, T("Copiar relatório"), lambda: self._copy(atual[0]), kind=2).grid(row=0, column=0)
        self._button(barra, T("Fechar"), win.destroy, kind=2).grid(row=0, column=1, padx=10)

    def _copy_log_anonimo(self):
        texto = savefinder.log_sem_dados_pessoais()
        if not texto:
            messagebox.showinfo(APP_NAME, T("Ainda não existe um arquivo de log."))
            return
        self._copy(texto)
        self.var_status.set(T("Log copiado (sem dados pessoais)."))

    def _run_diagnostico(self):
        self.var_status.set(T("Gerando o diagnóstico..."))

        def trabalho():
            try:
                linhas = savefinder.diagnostico()
            except Exception as e:  # noqa: BLE001
                savefinder.log_error("diagnóstico falhou", exc=True)
                linhas = [T('O diagnóstico falhou: {0}: {1}', type(e).__name__, e)]
            self.q.put(("callback", lambda: (self.var_status.set(T("Diagnóstico pronto.")), self._show_report(T("Diagnóstico"), linhas))))

        threading.Thread(target=trabalho, daemon=True).start()

    def _run_autoteste(self):
        if not messagebox.askyesno(T("Autoteste"),
                                   T("O autoteste cria um jogo falso numa pasta temporária e faz um ciclo completo: backup, conferência, "
                                   "restauração no local original e em outro lugar, com um caminho de mais de 260 caracteres.\n\n"
                                   "Ele NÃO mexe nos seus saves reais.\n\nExecutar agora?")):
            return
        self.var_status.set(T("Executando o autoteste..."))

        def trabalho():
            try:
                passos = savefinder.autoteste()
            except Exception as e:  # noqa: BLE001
                savefinder.log_error("autoteste falhou", exc=True)
                passos = [(T("Erro inesperado"), False, f"{type(e).__name__}: {e}")]
            falhas = [x for x in passos if not x[1]]
            linhas = [T('Autoteste — {0} passo(s), {1} falha(s)', len(passos), len(falhas)), ""]
            for nome, passou, det in passos:
                linhas.append(f"[{'OK' if passou else 'FALHA'}] {nome}" + (f" — {det}" if det and not passou else ""))
            linhas += ["", T("Tudo certo: backup, conferência e restauração funcionam neste PC.") if not falhas else
                       T("Algo falhou. Use \"Copiar relatório\" e me envie; se a falha for em caminhos longos, desmarque essa opção nas configurações.")]
            self.q.put(("callback", lambda: (self.var_status.set(T("Autoteste concluído.")), self._show_report(T("Autoteste"), linhas))))

        threading.Thread(target=trabalho, daemon=True).start()

    def _pick_backup_dir(self):
        d = filedialog.askdirectory(title=T("Pasta onde os backups serão guardados"))
        if d:
            self.var_pasta_bk.set(os.path.normpath(d))

    def _remove_watch(self):
        sel = self.vg_tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        lista = list(self.cfg.get("vigiados", []))
        if 0 <= idx < len(lista):
            del lista[idx]
            self.cfg["vigiados"] = lista
            savefinder.save_settings(self.cfg)
            self._restart_vigia()
            self._settings_to_ui()

    def _open_log(self):
        if not os.path.exists(savefinder.LOG_FILE):
            messagebox.showinfo(APP_NAME, T("Ainda não existe um arquivo de log."))
            return
        try:
            os.startfile(savefinder.LOG_FILE)  # type: ignore[attr-defined]
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(APP_NAME, T('Não consegui abrir o log:\n{0}\n\n{1}', savefinder.LOG_FILE, e))

    def _open_program_dir(self):
        try:
            os.startfile(savefinder.app_root())  # type: ignore[attr-defined]
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(APP_NAME, T('Não consegui abrir a pasta:\n{0}', e))

    # ------------------------------------------------ modo de restauração
    def _make_table(self, parent, cols, stretch, height=5):
        frame = ctk.CTkFrame(parent, fg_color=PANEL, border_width=1, border_color=TABLE_BORDER, corner_radius=10)
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        tree = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings", selectmode="browse",
                            style="Saves.Treeview", height=height)
        for key, title, width in cols:
            tree.heading(key, text=title, anchor="w")
            tree.column(key, width=width, anchor="w", stretch=(key == stretch))
        tree.grid(row=0, column=0, sticky="nsew", padx=(2, 0), pady=(2, 0))
        sb = dict(fg_color="transparent", button_color="#2a3b55", button_hover_color="#3a5075")
        vsb = ctk.CTkScrollbar(frame, orientation="vertical", command=tree.yview, **sb)
        vsb.grid(row=0, column=1, sticky="ns", pady=4)
        hsb = ctk.CTkScrollbar(frame, orientation="horizontal", command=tree.xview, **sb)
        hsb.grid(row=1, column=0, sticky="ew", padx=4)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        return frame, tree

    def _build_restore(self):
        rest = ctk.CTkFrame(self, fg_color="transparent")
        self.rest = rest  # só aparece quando a aba "Modo de restauração" está ativa
        rest.grid_columnconfigure(0, weight=1)
        rest.grid_rowconfigure(1, weight=2)
        rest.grid_rowconfigure(5, weight=3)

        top = ctk.CTkFrame(rest, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self._button(top, T("Atualizar lista"), self._restore_refresh).grid(row=0, column=0)
        self._button(top, T("Abrir pasta de backups"), self._open_backups_dir, kind=2).grid(row=0, column=1, padx=10)
        self._button(top, T("Verificar todos os backups"), self._verify_all, kind=2).grid(row=0, column=2)
        self._button(top, T("Limite do jogo..."), self._limite_jogo, kind=2).grid(row=0, column=3, padx=(10, 0))
        self.var_rest_info = tk.StringVar()
        ctk.CTkLabel(top, textvariable=self.var_rest_info, text_color=MUTED, font=self.f_small, anchor="w").grid(
            row=0, column=4, padx=14)

        f1, self.bk_tree = self._make_table(
            rest, (("jogo", T("Jogo"), 260), ("loja", T("Loja"), 130), ("data", T("Data do backup"), 160),
                   ("itens", T("Itens"), 70), ("tipo", T("Tipo"), 170)),
            "jogo", height=6)
        f1.grid(row=1, column=0, sticky="nsew")
        self.bk_tree.bind("<<TreeviewSelect>>", self._on_backup_select)

        base = ctk.CTkFrame(rest, fg_color="transparent")
        base.grid(row=2, column=0, sticky="ew", pady=(10, 2))
        base.grid_columnconfigure(1, weight=1)
        self._label(base, T("Nova pasta do jogo (opcional):")).grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.var_nova_base = tk.StringVar()
        self._entry(base, self.var_nova_base).grid(row=0, column=1, sticky="ew")
        self._button(base, T("Aplicar"), self._restore_plan, width=100, kind=2).grid(row=0, column=2, padx=(10, 0))
        self._button(base, T("Procurar..."), self._pick_new_base, width=130).grid(row=0, column=3, padx=(10, 0))
        ctk.CTkLabel(
            rest, text=T("Use se o jogo foi reinstalado em outra pasta ou disco e o programa não o encontrou sozinho."),
            text_color=MUTED, font=self.f_small, anchor="w",
        ).grid(row=3, column=0, sticky="w")

        conta = ctk.CTkFrame(rest, fg_color="transparent")
        conta.grid(row=4, column=0, sticky="ew", pady=(6, 0))
        conta.grid_columnconfigure(1, weight=1)
        self._label(conta, T("Conta de destino (Steam/Ubisoft):")).grid(row=0, column=0, sticky="w", padx=(0, 10))
        self.var_conta = tk.StringVar(value=T("Automática (recomendado)"))
        self.cmb_conta = ctk.CTkComboBox(
            conta, values=[T("Automática (recomendado)")], variable=self.var_conta, state="readonly",
            command=lambda _v: self._restore_plan(), height=34, corner_radius=8, border_width=1,
            fg_color=COMBO_BG, border_color=BORDER, button_color=COMBO_BG, button_hover_color=BTN_HOVER,
            text_color=TEXT, font=self.f_normal, dropdown_fg_color=COMBO_BG, dropdown_hover_color=BTN_HOVER,
            dropdown_text_color=TEXT, dropdown_font=self.f_normal,
        )
        self.cmb_conta.grid(row=0, column=1, sticky="ew")

        f2, self.it_tree = self._make_table(
            rest, (("item", T("Item do backup"), 230), ("situacao", T("Situação"), 300), ("destino", T("Será restaurado em"), 470)),
            "destino", height=6)
        f2.grid(row=5, column=0, sticky="nsew", pady=(8, 0))
        self.it_tree.bind("<Double-Button-1>", lambda e: self._change_dest())

        acts = ctk.CTkFrame(rest, fg_color="transparent")
        acts.grid(row=6, column=0, sticky="ew", pady=(10, 0))
        self.var_safety = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(
            acts, text=T("Fazer cópia de segurança do que for substituído"), variable=self.var_safety,
            checkbox_width=22, checkbox_height=22, corner_radius=6, border_width=2, border_color=CHECK_BORDER,
            fg_color="#2f7be0", hover_color="#3d8bf0", text_color=TEXT, font=self.f_normal,
        ).grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 8))
        self._button(acts, T("Alterar destino..."), self._change_dest, kind=2).grid(row=1, column=0, padx=(0, 10))
        self._button(acts, T("Ver arquivos"), self._show_backup_files, kind=2).grid(row=1, column=1, padx=(0, 10))
        self._button(acts, T("Verificar integridade"), self._verify_integrity, kind=2).grid(row=1, column=2, padx=(0, 10))
        self._button(acts, T("Excluir backup"), self._delete_backup, kind=2).grid(row=1, column=3, padx=(0, 10))
        self.btn_restore = self._button(acts, T("Restaurar"), self._restore)
        self.btn_restore.grid(row=1, column=4)

    def _switch_tab(self, value):
        self._hide_sugg()
        frames = {T("Modo de backup"): self.main, T("Modo de restauração"): self.rest,
                  T("Jogos personalizados"): self.custom_frame, T("Configurações"): self.settings_frame}
        for f in frames.values():
            f.grid_remove()
        frames[value].grid(row=1, column=0, sticky="nsew", padx=22, pady=(10, 12))
        if value == T("Modo de restauração"):
            self._restore_refresh()
        elif value == T("Jogos personalizados"):
            self._custom_refresh()
        elif value == T("Configurações"):
            self._settings_to_ui()

    def _refresh_contas(self):
        try:
            contas = savefinder.contas_locais()
        except Exception:  # noqa: BLE001
            contas = []
        self.conta_map = {T("Automática (recomendado)"): ""}
        for c in contas:
            self.conta_map[savefinder.rotulo_conta(c)] = f"{c['loja']}:{c['id']}"
        self.cmb_conta.configure(values=list(self.conta_map))
        self.var_conta.set(T("Automática (recomendado)"))

    def _conta_escolhida(self):
        return self.conta_map.get(self.var_conta.get(), "")

    def _restore_refresh(self):
        for tree in (self.bk_tree, self.it_tree):
            for i in tree.get_children():
                tree.delete(i)
        self.rest_runs.clear()
        self.rest_run, self.rest_plan, self.rest_manual = None, [], {}
        self._refresh_contas()
        try:
            runs = savefinder.listar_backups()
        except Exception as e:  # noqa: BLE001
            self.var_status.set(T('Não consegui ler a pasta de backups: {0}', e))
            return
        for r in runs:
            try:
                loja = savefinder.loja_do_backup(r)
            except Exception:  # noqa: BLE001
                loja = ""
            iid = self.bk_tree.insert("", "end", values=(r["jogo"], T(loja) if loja else "—", r["data"], len(r["itens"]),
                                                         T(r["rotulo"] or "Manual")))
            self.rest_runs[iid] = r
        self.var_rest_info.set(T('{0} backup(s) de {1} jogo(s) em: {2}', len(runs), len({r['jogo'] for r in runs}), savefinder.backup_base()))
        self.var_status.set(T("Selecione um backup para ver onde ele será restaurado.") if runs else
                            T("Nenhum backup encontrado. Faça um backup no Modo de backup."))

    def _on_backup_select(self, _event=None):
        sel = self.bk_tree.selection()
        self.rest_run = self.rest_runs.get(sel[0]) if sel else None
        self.rest_manual = {}
        self._restore_plan()

    def _restore_plan(self):
        for i in self.it_tree.get_children():
            self.it_tree.delete(i)
        self.rest_plan = []
        if not self.rest_run:
            return
        try:
            self.rest_plan = savefinder.planejar_restauracao(
                self.rest_run, self.var_nova_base.get().strip(), self.rest_manual, self._conta_escolhida())
        except Exception as e:  # noqa: BLE001
            savefinder.log_error("planejar restauração falhou", exc=True)
            self.var_status.set(T('Erro ao calcular os destinos: {0}', e))
            return
        for n, it in enumerate(self.rest_plan):
            self.it_tree.insert("", "end", iid=str(n), values=(it["pasta"], it["situacao"], it["destino"] or "—"))
        pend = sum(1 for it in self.rest_plan if not it["destino"])
        notas = sorted({it["nota"] for it in self.rest_plan if it.get("nota")})
        self.var_status.set(
            T('{0} item(ns) neste backup.', len(self.rest_plan))
            + (T(' Conta trocada automaticamente ({0}): confira antes de restaurar.', '; '.join(notas)) if notas else "")
            + (T(' {0} sem destino: use "Alterar destino..." ou informe a nova pasta do jogo.', pend) if pend else ""))

    def _pick_new_base(self):
        d = filedialog.askdirectory(title=T("Pasta onde o jogo está instalado agora"))
        if d:
            self.var_nova_base.set(os.path.normpath(d))
            self._restore_plan()

    def _change_dest(self):
        sel = self.it_tree.selection()
        if not sel or not self.rest_run:
            messagebox.showinfo(APP_NAME, T("Selecione, na lista de baixo, o item que você quer redirecionar."))
            return
        n = int(sel[0])
        item = self.rest_plan[n]
        if item["tipo"] == "reg":
            messagebox.showinfo(APP_NAME, T("Chaves do registro do Windows não podem ser redirecionadas."))
            return
        atual = item["destino"]
        pai = atual if os.path.isdir(atual) else os.path.dirname(atual)
        extra = {"initialdir": pai} if pai and os.path.isdir(pai) else {}
        if item["tipo"] == "dir":
            novo = filedialog.askdirectory(
                title=T("Escolha a pasta equivalente à original (ela vai receber o conteúdo do backup)"), **extra)
        else:
            novo = filedialog.asksaveasfilename(
                title=T("Onde restaurar este arquivo"), initialfile=os.path.basename(item["origem"]) or "", **extra)
        if novo:
            self.rest_manual[n] = os.path.normpath(novo)
            self._restore_plan()

    def _restore(self):
        if self.rest_busy:
            return
        tarefa = self._tarefa_backups()
        if tarefa:
            messagebox.showinfo(APP_NAME, T("{0} Espere terminar e tente de novo.", tarefa))
            return
        run = self.rest_run
        if not run:
            messagebox.showinfo(APP_NAME, T("Selecione um backup na lista de cima."))
            return
        plano = self.rest_plan
        validos = [p for p in plano if p["destino"]]
        if not validos:
            messagebox.showwarning(
                APP_NAME,
                T("Nenhum item tem destino definido.\nUse \"Alterar destino...\" ou informe a nova pasta do jogo."))
            return
        # 1) o jogo está aberto? Ele poderia sobrescrever o save restaurado.
        bases = savefinder.bases_do_jogo(run["jogo"], run["appid"], self.var_nova_base.get().strip())
        abertos = savefinder.jogo_em_execucao(bases) if bases else []
        if abertos:
            nomes = ", ".join(sorted({os.path.basename(x) for x in abertos})[:3])
            if not messagebox.askyesno(
                T("Jogo aberto"),
                T('O jogo parece estar aberto ({0}).\n\nFeche-o antes de restaurar; senão ele pode sobrescrever o save restaurado.\n\nRestaurar mesmo assim?', nomes),
            ):
                return
        # 2) a loja/launcher está aberta? A nuvem dela pode sobrescrever o que for restaurado.
        lojas = savefinder.launchers_abertos()
        if lojas:
            if not messagebox.askyesno(
                T("Launcher aberto"),
                T('{0} está aberto.\n\nSe o jogo usa a nuvem dele, ela pode sobrescrever o save que você vai restaurar. Feche o launcher (ou desative a sincronização) antes de abrir o jogo.\n\nContinuar?', ', '.join(lojas)),
            ):
                return
        # 3) arquivos mais novos no PC do que no backup
        mais_novos = sum((p.get("cmp") or {}).get("pc_mais_novo", 0) for p in validos)
        if mais_novos:
            if not messagebox.askyesno(
                T("Save mais novo no PC"),
                T('{0} arquivo(s) no PC são MAIS NOVOS do que os deste backup.\n\nRestaurar vai trocar um progresso mais recente por um mais antigo', mais_novos)
                + (T(" (o atual ficará guardado no backup \"antes de restaurar\").") if self.var_safety.get()
                   else T(" — e a cópia de segurança está DESLIGADA, então o atual será perdido."))
                + T("\n\nUse \"Ver arquivos\" para ver quais são.\n\nSubstituir mesmo assim?"),
            ):
                return
        # 4) confirmação final
        substitui = sum(1 for p in validos if p["estado"] == "Substitui")
        pend = len(plano) - len(validos)
        modelos = [i.get("modelo", "") for i in run["itens"]]
        nuvem = [n for n, pref in (("Steam Cloud", "<root>/userdata"), ("Ubisoft Connect", "<root>/savegames"))
                 if any(m.startswith(pref) for m in modelos)]
        msg = T('Restaurar {0} item(ns) de "{1}" (backup de {2})?\n\n', len(validos), run['jogo'], run['data'])
        if substitui:
            msg += T('{0} item(ns) já existem e serão substituídos', substitui) + (
                T(" (uma cópia de segurança será feita antes).\n") if self.var_safety.get() else T(" — SEM cópia de segurança.\n"))
        if any(i.get("tipo") == "reg" for i in run["itens"]):
            msg += T("Chaves do registro do Windows serão mescladas com as atuais.\n")
        n_exec = sum((p.get("execs") or (0, []))[0] for p in validos)
        if n_exec:
            exemplos = sorted({x for p in validos for x in (p.get("execs") or (0, []))[1]})[:3]
            msg += T('Atenção: {0} arquivo(s) executável(is) ou de script neste backup (ex.: {1}). Restaure apenas backups em que você confia.\n', n_exec, ', '.join(exemplos))
        if run.get("ignorados"):
            msg += T('{0} item(ns) com nome inválido foram ignorados (o backup pode ter sido adulterado).\n', run["ignorados"])
        notas = sorted({p["nota"] for p in validos if p.get("nota")})
        if notas:
            msg += T('Conta trocada: {0}. Alguns jogos amarram o save à conta; se o jogo não reconhecer, restaure na conta original.\n', '; '.join(notas))
        sem_selo = [i for i in run["itens"] if not i.get("hashes")]
        if sem_selo and self.cfg.get("verificar_antes_restaurar", True):
            msg += T('{0} item(ns) não têm selo de integridade (backup antigo): não dá para conferir se estão intactos.\n', len(sem_selo))
        if pend:
            msg += T('{0} item(ns) sem destino serão ignorados.\n', pend)
        msg += (T('\nDepois de copiar, o programa confere se cada arquivo ficou igual ao do backup.\nAtenção: se o jogo usa sincronização na nuvem ({0}), desative-a antes de abrir o jogo.', ', '.join(nuvem) if nuvem else 'Steam Cloud, Ubisoft Connect, Epic...'))
        if not messagebox.askyesno(T("Restaurar"), msg):
            return
        self.rest_busy = True
        self.btn_restore.configure(state="disabled")
        self.var_status.set(T("Restaurando e conferindo..."))
        threading.Thread(target=self._worker_restore, args=(run, [dict(p) for p in plano], self.var_safety.get()),
                         daemon=True).start()

    def _show_backup_files(self):
        """Compara, arquivo por arquivo, o backup com o que existe agora no destino."""
        if not self.rest_run:
            messagebox.showinfo(APP_NAME, T("Selecione um backup na lista de cima."))
            return
        sel = self.it_tree.selection()
        indices = [int(sel[0])] if sel else list(range(len(self.rest_run["itens"])))
        win = ctk.CTkToplevel(self)
        _icone_secundaria(win)
        win.title(f"Backup × PC — {self.rest_run['jogo']} ({self.rest_run['data']})")
        win.geometry("980x560")
        win.configure(fg_color=BG)
        win.transient(self)
        frame, tree = self._make_table(
            win, (("arq", T("Arquivo"), 330), ("tam", T("Tamanho"), 80), ("sit", T("Situação ao restaurar"), 250),
                  ("bk", T("Data no backup"), 150), ("pc", T("Data no PC"), 150)), "arq", height=16)
        frame.pack(fill="both", expand=True, padx=14, pady=(14, 6))
        tree.tag_configure("alerta", foreground="#e0b050")
        total = {"novo": 0, "igual": 0, "backup_mais_novo": 0, "pc_mais_novo": 0}
        n = 0
        for i in indices:
            it = self.rest_run["itens"][i]
            alvo = os.path.join(self.rest_run["pasta_jogo"], it["pasta"])
            destino = self.rest_plan[i]["destino"] if i < len(self.rest_plan) else ""
            if it.get("tipo") == "reg":
                tree.insert("", "end", values=(it["pasta"], savefinder.fmt_size(os.path.getsize(alvo)) if os.path.exists(alvo) else "—",
                                               T("chave do registro (será mesclada)"), "", ""))
                continue
            linhas, resumo = savefinder.comparar_arquivos(alvo, destino) if destino else ([], total)
            for k in total:
                total[k] += resumo.get(k, 0)
            for nome, tam, dbk, sit, dpc in linhas:
                n += 1
                if n <= 5000:
                    tree.insert("", "end", values=(f"{it['pasta']}/{nome}" if nome != it["pasta"] else nome, savefinder.fmt_size(tam), T(sit),
                                                   savefinder.fmt_mtime(dbk), savefinder.fmt_mtime(dpc) if dpc else "—"),
                                tags=("alerta",) if "PC é mais novo" in sit else ())
        ctk.CTkLabel(
            win, text=(T('{0} novo(s) · {1} igual(is) · {2} substituído(s) por um mais novo · {3} com o PC mais novo', total['novo'], total['igual'], total['backup_mais_novo'], total['pc_mais_novo'])), text_color=TEXT, font=self.f_small,
        ).pack(pady=(0, 10))

    def _verify_integrity(self):
        """Confere se os arquivos do backup selecionado continuam como foram copiados."""
        run = self.rest_run
        if not run:
            messagebox.showinfo(APP_NAME, T("Selecione um backup na lista de cima."))
            return
        self.var_status.set(T("Verificando a integridade do backup..."))

        def trabalho():
            try:
                v = savefinder.verificar_backup(run)
            except Exception as e:  # noqa: BLE001
                v = {"problemas": [f"{type(e).__name__}: {e}"], "sem_selo": [], "ok_itens": 0}
            self.q.put(("callback", lambda: self._after_verify(run, v)))

        threading.Thread(target=trabalho, daemon=True).start()

    def _after_verify(self, run, v):
        if v["problemas"]:
            self.var_status.set(T("Backup com problemas de integridade."))
            messagebox.showwarning(T("Integridade do backup"), T("Este backup NÃO está íntegro:\n\n") + "\n".join(v["problemas"][:10]))
        elif v["sem_selo"]:
            self.var_status.set(T("Backup sem selo de integridade."))
            if messagebox.askyesno(
                T("Integridade do backup"),
                T('{0} item(ns) deste backup não têm selo de integridade (foi feito antes desse recurso).\n\nCriar o selo agora? A partir daí o programa consegue detectar qualquer alteração ou corrupção (ele vai considerar o conteúdo de agora como o correto).', len(v['sem_selo'])),
            ):
                n = savefinder.selar_backup(run)
                self.var_status.set(T('Selo criado para {0} item(ns).', n))
                self._restore_refresh()
        else:
            self.var_status.set(T("Backup íntegro."))
            messagebox.showinfo(T("Integridade do backup"), T('Tudo certo: {0} item(ns) conferem com o que foi copiado.', v['ok_itens']))

    def _verify_all(self):
        runs = list(self.rest_runs.values())
        if not runs:
            self.var_status.set(T("Não há backups para verificar."))
            return
        self.var_status.set(T('Verificando {0} backup(s)...', len(runs)))

        def trabalho():
            ruins, sem_selo, ok_n = [], 0, 0
            for r in runs:
                try:
                    v = savefinder.verificar_backup(r)
                except Exception as e:  # noqa: BLE001
                    v = {"problemas": [f"{type(e).__name__}: {e}"], "sem_selo": [], "ok_itens": 0}
                if v["problemas"]:
                    ruins.append(f"{r['jogo']} ({r['data']}): {v['problemas'][0]}")
                elif v["sem_selo"]:
                    sem_selo += 1
                else:
                    ok_n += 1
            self.q.put(("callback", lambda: self._after_verify_all(len(runs), ok_n, sem_selo, ruins)))

        threading.Thread(target=trabalho, daemon=True).start()

    def _after_verify_all(self, total, ok_n, sem_selo, ruins):
        self.var_status.set(T('Verificação concluída: {0} íntegro(s), {1} sem selo, {2} com problema.', ok_n, sem_selo, len(ruins)))
        msg = T('{0} backup(s) verificado(s):\n\n• {1} íntegro(s)\n• {2} sem selo (antigos)\n• {3} com problema', total, ok_n, sem_selo, len(ruins))
        if ruins:
            messagebox.showwarning(T("Verificação dos backups"), msg + "\n\n" + "\n".join(ruins[:8]))
        else:
            messagebox.showinfo(T("Verificação dos backups"), msg)

    def _delete_backup(self):
        tarefa = self._tarefa_backups()
        if tarefa:
            messagebox.showinfo(APP_NAME, T("{0} Espere terminar e tente de novo.", tarefa))
            return
        run = self.rest_run
        if not run:
            messagebox.showinfo(APP_NAME, T("Selecione um backup na lista de cima."))
            return
        if not messagebox.askyesno(
            T("Excluir backup"),
            T('Excluir definitivamente o backup de "{0}" feito em {1}?\n\n{2} item(ns) serão apagados do disco. Isso não pode ser desfeito.', run['jogo'], run['data'], len(run['itens'])),
        ):
            return
        erros = savefinder.excluir_backup(run)
        self._restore_refresh()
        if erros:
            messagebox.showwarning(APP_NAME, T("Alguns arquivos não puderam ser apagados:\n\n") + "\n".join(erros[:5]))
        else:
            self.var_status.set(T("Backup excluído."))

    def _worker_restore(self, run, plano, seguranca):
        try:
            self.q.put(("restore_done", savefinder.restaurar(run, plano, seguranca)))
        except Exception as e:  # noqa: BLE001
            self.q.put(("restore_done", (0, [f"{type(e).__name__}: {e}"])))

    def _open_backups_dir(self):
        base = savefinder.backup_base()
        try:
            os.makedirs(base, exist_ok=True)
            os.startfile(base)  # type: ignore[attr-defined]
        except Exception as e:  # noqa: BLE001
            messagebox.showerror(APP_NAME, T('Não consegui abrir:\n{0}\n\n{1}', base, e))

    def _select_all(self, _event=None):
        self.tree.selection_set(self.tree.get_children())
        return "break"

    def _rows_do_jogo(self, sel, todas):
        """Linhas que fazem parte do mesmo save: para jogos confirmados, todos os caminhos conhecidos."""
        info = lambda i: self.row_info.get(i, ("", ""))
        confirmado = CONFIRMADOS
        alvo = set(sel)
        for i in sel:
            if self.row_origin.get(i) in confirmado:
                alvo |= {j for j in todas if info(j) == info(i) and self.row_origin.get(j) in confirmado}
        return [i for i in todas if i in alvo]

    def _backup(self):
        """
        Backup COMPLETO, como no Ludusavi: para cada jogo selecionado, copia todos os caminhos que o
        manifesto (ou o cadastro personalizado) conhece para ele. Resultados de "Varredura"/"PowerShell"
        são palpites, então esses só entram se estiverem selecionados. Sem seleção: todos os jogos da tabela.
        """
        todas = self._folhas()
        if not todas:
            self.var_status.set(T("Faça uma busca antes de fazer o backup."))
            return
        info = lambda i: self.row_info.get(i, ("", ""))
        sel = self._sel_folhas()
        if self.marcados:  # o que está marcado nas caixinhas é exatamente o que vai no backup
            alvo = [i for i in todas if i in self.marcados]
        elif sel:
            alvo = self._rows_do_jogo(sel, todas)
        else:
            alvo = todas
            if not messagebox.askyesno(
                T("Fazer backup"),
                T('Nenhuma linha selecionada.\n\nFazer backup de TODOS os {0} jogo(s) listado(s) ({1} caminho(s))?', len({info(i) for i in todas}), len(todas)),
            ):
                return
        items = [(*info(i), self.row_paths.get(i, "")) for i in alvo]
        pasta = self.var_pasta.get().strip()
        self._start_backup(items, [pasta] if pasta else [], auto=False)

    def _start_backup(self, items, pastas, auto="", sessao=""):
        """Confere tamanho e duplicatas em segundo plano; depois (_on_backup_check) pergunta e copia.
        auto = "" (manual) ou o tipo do backup automático ("ao fechar", "periódico")."""
        tarefa = self._tarefa_backups()
        if tarefa:
            if not auto:
                self.var_status.set(T("{0} Espere terminar e tente de novo.", tarefa))
            return
        self.backup_busy = True
        self._sessao_backup = sessao  # periódico "substituir": a sessão de jogo deste backup
        self.btn_backup.configure(state="disabled")
        self.var_status.set(T("Conferindo o que será copiado..."))
        threading.Thread(target=self._worker_prepare, args=(items, pastas, auto), daemon=True).start()

    def _worker_prepare(self, items, pastas, auto):
        tamanhos, iguais, aprox = {}, {}, False
        if auto == "periódico":
            # o jogo está aberto e pode estar gravando agora: espera o save parar de mudar
            self.q.put(("status", T("Backup periódico: esperando o jogo terminar de gravar...")))
            if not savefinder.esperar_save_estavel([it[2] for it in items]):
                savefinder.log_info(f"backup periódico adiado: o save de {items[0][0]} não parou de mudar")
                self.q.put(("callback", lambda: (self._liberar_backup(), self.var_status.set(
                    T("Backup periódico adiado: o jogo ainda estava gravando. Tento de novo no próximo intervalo.")))))
                return
        try:
            por_jogo = {}
            for it in items:
                por_jogo.setdefault((it[0], it[1]), []).append(it)
            for chave, its in por_jogo.items():
                t, a = savefinder.tamanho_itens(its)
                tamanhos[chave], aprox = t, aprox or a
            iguais = savefinder.backups_iguais(items)
        except Exception:  # noqa: BLE001  (se a conferência falhar, o backup segue sem os avisos)
            savefinder.log_error("conferência antes do backup falhou", exc=True)
        self.q.put(("backup_check", (items, pastas, auto, tamanhos, aprox, iguais)))

    def _on_backup_check(self, val):
        items, pastas, auto, tamanhos, aprox, iguais = val

        def terminar(msg):
            self._liberar_backup()
            self.var_status.set(msg)

        # 1) o save parece o mesmo dos backups anteriores?
        if iguais:
            if auto:  # automático: não incomoda com perguntas, só pula o que não mudou
                items = [it for it in items if (it[0], it[1]) not in iguais]
            else:
                lista = "\n".join(T('• {0}  (igual ao backup de {1})', j if j and j != '—' else 'AppID ' + a, d) for (j, a), d in iguais.items())
                if not messagebox.askyesno(
                    T("Save sem alterações"),
                    T("O save parece o mesmo dos backups anteriores:\n\n") + lista +
                    T("\n\nDeseja fazer backup mesmo assim?\n\n"
                    "Sim: faz o backup de tudo.\nNão: pula só os que estão iguais."),
                ):
                    items = [it for it in items if (it[0], it[1]) not in iguais]
        if not items:
            terminar(T("Nada para copiar: o save não mudou desde o último backup."))
            return
        # 2) é grande demais para copiar sem avisar?
        jogos = {(it[0], it[1]) for it in items}
        total = sum(tamanhos.get(k, 0) for k in jogos)
        limite_mb = int(self.cfg.get("limite_mb", 500))
        if total > limite_mb * 1024 * 1024:
            if auto:  # automático nunca abre popup: pula e avisa
                savefinder.log_info(f"backup automático pulado: {savefinder.fmt_size(total, aprox)} (limite {limite_mb} MB)")
                self._notify(T("Backup automático pulado"),
                             T('{0} passa do limite de {1} MB. Faça o backup manualmente.', savefinder.fmt_size(total, aprox), limite_mb))
                terminar(T("Backup automático pulado: passa do limite de tamanho."))
                return
            if not messagebox.askyesno(
                T("Backup grande"),
                T('O backup tem {0} (acima de {1} MB).\n\n{2} jogo(s), {3} caminho(s).\n\nDeseja prosseguir?', savefinder.fmt_size(total, aprox), limite_mb, len(jogos), len(items)),
            ):
                terminar(T("Backup cancelado."))
                return
        self.var_status.set(T('Fazendo backup de {0} jogo(s) ({1})...', len(jogos), savefinder.fmt_size(total, aprox)))
        threading.Thread(target=self._worker_backup, args=(items, len(jogos), pastas, auto), daemon=True).start()

    def _worker_backup(self, items, njogos, pastas, auto):
        try:
            sessao = getattr(self, "_sessao_backup", "") if auto == "periódico" else ""
            res = savefinder.fazer_backup(items, pastas_jogo=pastas, rotulo=auto or "", sessao=sessao)
            if sessao and res[0] and not res[1]:
                # deu certo: os periódicos anteriores DESTA sessão saem (manuais e "ao fechar" nunca)
                for velho in savefinder.periodicos_para_substituir(sessao):
                    erros = savefinder.excluir_backup(velho)
                    savefinder.log_info(f"periódico substituído: {velho['jogo']} {velho['data']}"
                                        + (f" ({len(erros)} erro(s))" if erros else ""))
            if auto in savefinder.ROTULOS_AUTO and res[0] and not res[1]:
                # deu certo: os automáticos que passaram do limite deste jogo saem (manuais nunca)
                pastas_bk = [savefinder.pasta_backup_do_jogo(j, a, res[2] or None) for j, a, _c in items]
                savefinder.aplicar_limite(savefinder.backups_alem_do_limite(pastas_bk, self.cfg))
            self.q.put(("backup_done", (*res, njogos, auto)))
        except Exception as e:  # noqa: BLE001
            savefinder.log_error("backup falhou", exc=True)
            self.q.put(("backup_done", (0, [f"{type(e).__name__}: {e}"], "", njogos, auto)))

    # ------------------------------------------- vigiar jogo / backup automático
    def _watch_game(self):
        """Marca o jogo selecionado para fazer backup sozinho quando ele fechar."""
        todas = self._folhas()
        sel = self._sel_folhas()
        if not sel:
            self.var_status.set(T("Selecione o jogo que você quer vigiar."))
            return
        alvo = self._rows_do_jogo(sel, todas)
        jogo, appid = self.row_info.get(alvo[0], ("", ""))
        pasta = self.var_pasta.get().strip()
        if not savefinder.bases_do_jogo(jogo, appid.replace("—", ""), pasta):
            messagebox.showwarning(
                APP_NAME,
                T("Não sei onde esse jogo está instalado, então não consigo saber quando ele fecha.\n\n"
                "Preencha o campo \"Pasta do jogo\" com a pasta de instalação e tente de novo."))
            return
        entrada = {"jogo": jogo, "appid": appid.replace("—", ""), "pasta": pasta,
                   "caminhos": [self.row_paths[i] for i in alvo if self.row_paths.get(i)]}
        outros = [g for g in self.cfg.get("vigiados", []) if (g["jogo"], g.get("appid", "")) != (jogo, entrada["appid"])]
        self.cfg["vigiados"] = outros + [entrada]
        if not self.cfg.get("backup_automatico"):
            if messagebox.askyesno(T("Backup automático"), T('"{0}" será vigiado.\n\nAtivar agora o backup automático quando um jogo vigiado fechar?', jogo)):
                self.cfg["backup_automatico"] = True
        savefinder.save_settings(self.cfg)
        self._restart_vigia()
        self.var_status.set(T('Vigiando "{0}". ', jogo) + (T("Backup automático ativado.") if self.cfg.get("backup_automatico") else
                                                         T("Ative o backup automático em Configurações.")))

    def _restart_vigia(self):
        """(Re)inicia o vigia de processos: backup ao fechar e/ou periódico, conforme as configurações."""
        anterior = self.vigia
        if self.vigia:
            self.vigia.parar()
            self.vigia = None
        c = self.cfg
        if (c.get("backup_automatico") or c.get("periodico_ativo")) and c.get("vigiados"):
            self.vigia = savefinder.Vigia(
                lambda: self.cfg.get("vigiados", []),
                lambda g: self.cfg.get("backup_automatico") and self.q.put(("auto_backup", (g, "ao fechar"))),
                obter_periodico=lambda: (bool(self.cfg.get("periodico_ativo")), max(1, int(self.cfg.get("intervalo_min", 15)))),
                ao_periodico=lambda g: self.q.put(("auto_backup", (g, "periódico"))),
                anterior=anterior,
            )
            self.vigia.start()

    def _liberar_backup(self, seguir=True):
        """Fim de um backup (feito, pulado ou cancelado): libera o botão; com seguir, roda o que esperava (fila, fechar...)."""
        self.backup_busy = False
        self.btn_backup.configure(state="normal")
        if seguir:
            self._tarefa_terminou()

    # Backup, restauração, exclusão e limpeza do limite mexem nos mesmos arquivos: uma por vez.
    def _tarefa_backups(self):
        """Frase da tarefa com os backups em andamento, ou "" se não há nenhuma."""
        if self.backup_busy:
            return T("Um backup está em andamento.")
        if self.rest_busy:
            return T("Uma restauração está em andamento.")
        if self._limpando:
            return T("Os backups automáticos antigos estão sendo apagados.")
        return ""

    def _tarefa_terminou(self):
        """Fim de backup, restauração ou limpeza: roda o fechar/atualizar pendente ou o próximo backup da fila."""
        if self._saindo or self._tarefa_backups():
            return
        if self._acao_pendente:
            self.after(150, self._rodar_pendente)
        elif self.fila_auto:
            self.after(300, self._proximo_auto)

    def _rodar_pendente(self):
        if not self._acao_pendente or self._tarefa_backups():
            return  # outra tarefa começou: quando ela acabar, _tarefa_terminou chama de novo
        acao, self._acao_pendente = self._acao_pendente, None
        acao()

    def _quando_livre(self, acao, aviso):
        """Roda a ação agora ou, se houver tarefa com os backups, assim que ela terminar (sem cortar a cópia)."""
        if not self._tarefa_backups():
            acao()
            return
        self._acao_pendente = acao
        self.var_status.set(aviso)
        savefinder.log_info("ação adiada até a tarefa em andamento terminar")

    def _pedir_para_sair(self, acao, aviso):
        """Fechar no meio de um backup ou restauração deixaria a cópia pela metade: pergunta e espera, se o usuário quiser."""
        tarefa = self._tarefa_backups()
        if not tarefa:
            acao()
            return
        self._show_window()
        if messagebox.askyesno(APP_NAME, T("{0}\n\nSe o programa fechar agora, o trabalho fica pela metade.\n\nFechar assim que terminar?", tarefa)):
            self._quando_livre(acao, aviso)

    def _proximo_auto(self):
        if self._tarefa_backups() or self._acao_pendente or not self.fila_auto:
            return
        g, tipo = self.fila_auto.pop(0)
        self._auto_backup(g, tipo)

    def _auto_backup(self, g, tipo="ao fechar"):
        if self._tarefa_backups() or self._acao_pendente:
            # outra tarefa em andamento: entra na fila (um pedido por jogo e tipo) em vez de ser descartado
            chave = (g.get("jogo"), str(g.get("appid") or ""), tipo)
            if not any((x[0].get("jogo"), str(x[0].get("appid") or ""), x[1]) == chave for x in self.fila_auto):
                self.fila_auto.append((g, tipo))
                savefinder.log_info(f"backup automático ({tipo}) de {g.get('jogo')} na fila: outra tarefa em andamento")
            return
        items = [(g["jogo"], g.get("appid", ""), p) for p in g.get("caminhos", []) if savefinder.is_reg(p) or os.path.exists(savefinder.lp(p))]
        if not items:
            savefinder.log_info(f"backup automático: nenhum caminho de {g['jogo']} existe mais")
            return
        pasta = g.get("pasta", "")
        if tipo == "ao fechar":
            self.var_status.set(T('"{0}" foi fechado. Fazendo backup automático...', g['jogo']))
        sessao = g.get("_sessao", "") if tipo == "periódico" and g.get("periodico_modo") == "substituir" else ""
        self._start_backup(items, [pasta] if pasta else [], auto=tipo, sessao=sessao)

    # ------------------------------------------------------ configurações lembradas
    def _apply_settings(self):
        c = self.cfg
        self.var_filter.set(bool(c.get("filtrar", True)))
        self.var_deep.set(bool(c.get("profundo", False)))
        # o modo é guardado pelo código ("auto"...), que não muda com o idioma (aceita também o nome antigo)
        rotulo_modo = next((k for k, v in MODOS.items() if v == c.get("modo") or k == c.get("modo")), None)
        if rotulo_modo:
            self.var_modo.set(rotulo_modo)
        self.var_safety.set(bool(c.get("seguranca", True)))
        self._settings_to_ui()
        self._restart_vigia()
        if c.get("bandeja"):
            self._start_tray()
            if "--bandeja" in sys.argv and self.tray:  # iniciado pelo Windows: abre escondido na bandeja
                self.after(300, self.withdraw)

    def _save_live_options(self):
        self.cfg.update(filtrar=self.var_filter.get(), profundo=self.var_deep.get(),
                        modo=MODOS.get(self.var_modo.get(), "auto"), seguranca=self.var_safety.get())
        savefinder.save_settings(self.cfg)

    def _on_close(self):
        """Fechar a janela: vai para a bandeja (se a opção estiver ligada) ou encerra o programa."""
        if self.cfg.get("bandeja") and self._start_tray():
            self._save_live_options()
            self.withdraw()
            if not self.tray_avisou:
                self.tray_avisou = True
                self._notify(APP_NAME, T("Continua rodando na bandeja. Clique no ícone para abrir; \"Sair\" encerra."))
            return
        self._pedir_para_sair(self._quit, T("O programa vai fechar assim que a tarefa atual terminar."))

    def _quit(self):
        self._saindo = True
        self._save_live_options()
        if self.vigia:
            self.vigia.parar()
        self._stop_tray()
        self.destroy()

    def _show_window(self):
        self.deiconify()
        self.lift()
        self.focus_force()
        if self._aviso_pendente:
            info, self._aviso_pendente = self._aviso_pendente, None
            self.after(400, lambda: self._deve_avisar(info) and self._janela_versao(info))

    # ------------------------------------------------------ bandeja do sistema
    def _bandeja_mudou(self):
        """A caixinha da bandeja vale na hora (sem precisar de "Salvar configurações")."""
        quer = bool(self.var_bandeja.get())
        if quer == bool(self.cfg.get("bandeja")):
            return  # carregando as configurações, ou nada mudou
        if quer and not self._start_tray():
            if not getattr(sys, "frozen", False) and not self._tray_deps_ok():
                return  # pelo Python sem pystray: "Salvar configurações" oferece instalar
            self.var_bandeja.set(False)
            messagebox.showwarning(APP_NAME, T("Não consegui criar o ícone da bandeja; a opção foi desligada. Detalhes no savefinder.log."))
            return
        if not quer:
            self._stop_tray()
        self.cfg["bandeja"] = quer
        savefinder.save_settings(self.cfg)
        self.var_status.set(T("Bandeja ligada: fechar a janela deixa o programa rodando perto do relógio.") if quer
                            else T("Bandeja desligada: fechar a janela encerra o programa."))

    def _tray_deps_ok(self):
        try:
            import pystray  # noqa: F401
            from PIL import Image  # noqa: F401
            return True
        except ImportError:
            return False

    def _tray_status_text(self):
        n = len(self.cfg.get("vigiados", []))
        extra = []
        if self.cfg.get("backup_automatico"):
            extra.append(T("ao fechar"))
        if self.cfg.get("periodico_ativo"):
            extra.append(T('a cada {0} min', self.cfg.get('intervalo_min', 15)))
        return T('Vigiando {0} jogo(s)', n) + (f" ({', '.join(extra)})" if extra else "")

    def _start_tray(self):
        """Cria o ícone da bandeja (se as bibliotecas existirem). Retorna True se ele está ativo."""
        if self.tray:
            return True
        if not self._tray_deps_ok():
            return False
        try:
            import pystray
            from PIL import Image, ImageDraw
            ico = savefinder.caminho_icone()
            if ico:
                img = Image.open(ico).convert("RGBA").resize((64, 64), Image.LANCZOS)
            else:  # sem o icone.ico: desenha um disquete simples
                img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
                d = ImageDraw.Draw(img)
                d.rounded_rectangle((3, 3, 61, 61), radius=14, fill=(47, 123, 224, 255))
                d.rectangle((17, 14, 47, 50), fill=(255, 255, 255, 255))
                d.rectangle((22, 14, 42, 26), fill=(47, 123, 224, 255))
                d.rectangle((23, 34, 41, 50), fill=(200, 215, 235, 255))
            menu = pystray.Menu(
                pystray.MenuItem(T("Abrir"), lambda icon, item: self.q.put(("tray", "abrir")), default=True),
                pystray.MenuItem(lambda item: self._tray_status_text(), None, enabled=False),
                pystray.MenuItem(T("Sair"), lambda icon, item: self.q.put(("tray", "sair"))),
            )
            self.tray = pystray.Icon("savefinder", img, APP_NAME, menu)
            self.tray.run_detached()
            return True
        except Exception:  # noqa: BLE001
            savefinder.log_error("não consegui criar o ícone da bandeja", exc=True)
            self.tray = None
            return False

    def _stop_tray(self):
        if self.tray:
            try:
                self.tray.stop()
            except Exception:  # noqa: BLE001
                pass
            self.tray = None

    def _notify(self, titulo, mensagem):
        """Notificação do Windows (só existe com o ícone da bandeja ativo)."""
        if self.tray:
            try:
                self.tray.notify(mensagem, titulo)
            except Exception:  # noqa: BLE001
                pass

def _aplicar_icone(janela):
    """Põe o ícone do programa na janela (barra de título e barra de tarefas). Sem o arquivo, fica o padrão."""
    ico = savefinder.caminho_icone()
    if os.name == "nt" and not getattr(sys, "frozen", False):
        # Rodando pelo Python, a barra de tarefas mostraria o ícone do Python: com um ID próprio ela usa o da janela.
        # (No .exe não precisa: o ícone já vem do próprio arquivo, e assim os atalhos fixados continuam agrupando.)
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("IgorLimaZ.AcheMeuSave.dev")
        except Exception:  # noqa: BLE001
            pass
    if ico and os.name == "nt":
        try:
            janela.iconbitmap(ico)
        except Exception:  # noqa: BLE001
            pass


def _icone_secundaria(janela):
    """
    Ícone do programa nas janelas secundárias (CTkToplevel). A biblioteca põe o ícone dela uns 200 ms depois
    de abrir a janela, então o nosso é aplicado na hora e de novo logo depois disso.
    """
    ico = savefinder.caminho_icone()
    if not ico or os.name != "nt":
        return

    def por():
        try:
            if janela.winfo_exists():
                janela.iconbitmap(ico)
        except Exception:  # noqa: BLE001
            pass

    por()
    try:
        janela.after(300, por)
    except Exception:  # noqa: BLE001
        pass


def desinstalar_interativo(argv):
    """Desinstalação chamada pelo Windows (Aplicativos instalados): "AcheMeuSave.exe --desinstalar"."""
    pasta = None
    if "--pasta" in argv and argv.index("--pasta") + 1 < len(argv):
        pasta = argv[argv.index("--pasta") + 1]
    pasta = os.path.abspath(pasta or savefinder.app_root())
    root = tk.Tk()
    root.withdraw()
    _aplicar_icone(root)
    titulo = T("Desinstalar o {0}", APP_NAME)
    try:
        info = savefinder.info_instalacao(pasta)
        if not info:
            messagebox.showerror(titulo, T("Esta cópia não foi instalada pelo instalador. Para removê-la, basta apagar a pasta {0}.", pasta))
            return
        if not messagebox.askyesno(titulo, T("Desinstalar o {0} {1}?", APP_NAME, info.get("versao", ""))):
            return
        exe = os.path.join(pasta, savefinder.APP_SLUG + ".exe")
        while savefinder.processos_do_exe(exe, ignorar_pid=os.getpid()) > 0:
            if not messagebox.askretrycancel(titulo, T("O {0} está aberto. Feche o programa (inclusive na bandeja, perto do relógio) e clique em Repetir.", APP_NAME)):
                return
        try:
            with open(os.path.join(pasta, "configuracoes.json"), encoding="utf-8") as f:
                pasta_bk = str(__import__("json").load(f).get("pasta_backups") or "").strip()
        except Exception:  # noqa: BLE001
            pasta_bk = ""
        pasta_bk = pasta_bk or os.path.join(pasta, savefinder.BACKUP_DIR_NAME)
        # A pergunta é "manter?": clicar em Sim sem ler (o mais comum) nunca apaga nada.
        manter = messagebox.askyesno(
            titulo, T("Manter os seus backups e as configurações?\n\nBackups em: {0}\n\nSim (recomendado): eles continuam guardados e voltam a ser usados se você instalar de novo.\nNão: eles serão apagados.", pasta_bk),
            default="yes")
        apagar = False
        if not manter:
            apagar = messagebox.askyesno(
                titulo, T("Tem certeza? Os backups em {0} e as configurações serão apagados para sempre.\n\nSim: apagar.\nNão: manter.", pasta_bk),
                icon="warning", default="no")
        savefinder.desinstalar(pasta, apagar)
        messagebox.showinfo(titulo, T("O {0} foi desinstalado.", APP_NAME)
                            + ("" if apagar else T("\n\nSeus backups continuam em: {0}", pasta_bk)))
    except Exception as e:  # noqa: BLE001
        messagebox.showerror(titulo, T("Não consegui desinstalar: {0}", e))
    finally:
        root.destroy()


def main():
    if "--desinstalar" in sys.argv:
        desinstalar_interativo(sys.argv[1:])
        return
    instancia = savefinder.InstanciaUnica()
    if not instancia.adquirir():
        # já existe uma cópia aberta (talvez escondida na bandeja): pede para ela aparecer e sai.
        # Aberto pelo Windows na inicialização (--bandeja), só sai sem mostrar nada.
        if "--bandeja" not in sys.argv:
            instancia.pedir_para_mostrar()
        return
    app = App()
    instancia.esperar_pedidos(lambda: app.q.put(("tray", "abrir")))
    try:
        app.mainloop()
    finally:
        instancia.liberar()


if __name__ == "__main__":
    main()
