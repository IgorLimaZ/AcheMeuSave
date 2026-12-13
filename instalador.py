# -*- coding: utf-8 -*-
"""
instalador.py - instalador do Ache meu Save (gera o AcheMeuSave-Setup-X.Y.Z.exe com o PyInstaller).

Não usa programas de terceiros além dos que o projeto já usa (Python, customtkinter, PyInstaller).
O Setup leva dentro o MESMO .zip assinado da release (e o .sig): confere a assinatura antes de instalar.

Instala só para o usuário atual (não pede administrador), em %LOCALAPPDATA%\\Programs\\AcheMeuSave por padrão,
porque o programa grava configurações, log e backups ao lado do .exe e se atualiza sozinho nessa pasta.

Uso durante o desenvolvimento (sem compilar):
  python instalador.py --teste                 instala numa pasta de teste, com entrada de registro separada
  python instalador.py --teste --zip ARQ.zip   usa esse pacote (o .sig precisa estar ao lado: ARQ.zip.sig)
"""
import base64
import ctypes
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from datetime import datetime

import savefinder as sf
from savefinder import T, APP_NAME, APP_SLUG

try:
    import idiomas
except ImportError:  # sem idiomas.py fica só em português
    idiomas = None

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
EXE_NOME = APP_SLUG + ".exe"
CHAVE_NORMAL = APP_SLUG
CHAVE_TESTE = APP_SLUG + "-Teste"
LOG = os.path.join(tempfile.gettempdir(), APP_SLUG + "-instalador.log")


def log(msg):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")
    except OSError:
        pass


# --------------------------------------------------------------------------- #
# Pastas do Windows
# --------------------------------------------------------------------------- #
def _winreg():
    try:
        import winreg
        return winreg
    except ImportError:
        return None


def _pasta_do_shell(valor, padrao):
    """Pasta especial do usuário (respeita a Área de Trabalho redirecionada, ex.: para o OneDrive)."""
    w = _winreg()
    if w:
        try:
            with w.OpenKey(w.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                p = os.path.expandvars(str(w.QueryValueEx(k, valor)[0]))
            if p and os.path.isdir(p):
                return os.path.normpath(p)
        except OSError:
            pass
    return os.path.normpath(padrao)


def pasta_area_de_trabalho():
    return _pasta_do_shell("Desktop", os.path.join(os.path.expanduser("~"), "Desktop"))


def pasta_menu_iniciar():
    appdata = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
    return _pasta_do_shell("Programs", os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs"))


def pasta_programa_padrao(teste=False):
    if teste:
        return os.path.join(pasta_area_de_trabalho(), APP_SLUG + "-teste")
    local = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(local, "Programs", APP_SLUG)


def pasta_backups_padrao(teste=False):
    return os.path.join(pasta_area_de_trabalho(), sf.BACKUP_DIR_NAME + (" (teste)" if teste else ""))


def com_nome_final(pasta, nome):
    """Ao escolher uma pasta, o programa cria a sua própria subpasta dentro dela (D:\\Backups -> D:\\Backups\\Meus Saves)."""
    pasta = os.path.normpath(pasta)
    if os.path.basename(pasta).lower().startswith(nome.lower()):
        return pasta
    return os.path.join(pasta, nome)


def _dentro(p, base):
    if not base:
        return False
    p, base = os.path.normcase(os.path.abspath(p)), os.path.normcase(os.path.abspath(base))
    return p == base or p.startswith(base.rstrip("\\/") + os.sep)


def pastas_proibidas():
    out = [os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
           os.environ.get("ProgramW6432", ""), os.environ.get("SystemRoot", r"C:\Windows")]
    return [x for x in out if x]


def _gravavel(pasta):
    """Testa a gravação na pasta (ou na primeira pasta acima dela que já existe), sem deixar nada para trás."""
    p = os.path.abspath(pasta)
    while not os.path.isdir(p):
        pai = os.path.dirname(p)
        if pai == p:
            return False
        p = pai
    try:
        fd, tmp = tempfile.mkstemp(prefix=".teste-", dir=p)
        os.close(fd)
        os.remove(tmp)
        return True
    except OSError:
        return False


def validar_pasta(pasta, tipo, pasta_programa=""):
    """'' se a pasta serve; senão o motivo. tipo = 'programa' ou 'backups'."""
    pasta = (pasta or "").strip()
    if not pasta or not os.path.isabs(pasta):
        return T("Escolha uma pasta completa (por exemplo, C:\\Users\\voce\\...).")
    p = os.path.normpath(pasta)
    drive, resto = os.path.splitdrive(p)
    if not resto.strip("\\/"):
        return T("Não use a raiz do disco ({0}). Escolha uma pasta dentro dele.", p)
    for proibida in pastas_proibidas():
        if _dentro(p, proibida):
            return T("Não dá para usar {0}: o Windows não deixa o programa gravar lá sem permissão de administrador. Escolha outra pasta.", proibida)
    if tipo == "backups" and pasta_programa and os.path.normcase(os.path.abspath(p)) == os.path.normcase(os.path.abspath(pasta_programa)):
        return T("A pasta dos backups não pode ser a própria pasta do programa.")
    if not _gravavel(p):
        return T("Não tenho permissão para gravar em {0}. Escolha outra pasta.", p)
    return ""


def no_onedrive(pasta):
    return any(x.lower().startswith("onedrive") for x in re.split(r"[\\/]+", pasta or ""))


# --------------------------------------------------------------------------- #
# Pacote (o .zip da release) e assinatura
# --------------------------------------------------------------------------- #
def versao_do_nome(nome):
    m = re.search(r"(\d+\.\d+\.\d+)", os.path.basename(nome))
    return m.group(1) if m else ""


def achar_pacote(argv):
    """Caminho do .zip: --zip ARQ; senão o que vai dentro do Setup; senão o mais novo ao lado do instalador."""
    if "--zip" in argv:
        i = argv.index("--zip")
        if i + 1 < len(argv):
            return os.path.abspath(argv[i + 1])
    bases = []
    if getattr(sys, "_MEIPASS", None):
        bases.append(os.path.join(sys._MEIPASS, "pacote"))
    bases.append(os.path.dirname(os.path.abspath(sys.argv[0] if getattr(sys, "frozen", False) else __file__)))
    for b in bases:
        try:
            zips = [os.path.join(b, n) for n in os.listdir(b)
                    if re.fullmatch(re.escape(APP_SLUG) + r"-\d+\.\d+\.\d+\.zip", n, re.I)]
        except OSError:
            continue
        if zips:
            return max(zips, key=lambda z: sf._version_tuple(versao_do_nome(z)))
    return ""


def conferir_pacote(zip_path):
    """Confere o .sig ao lado do .zip com a chave pública do programa. Retorna a versão; levanta RuntimeError se não confere."""
    nome = os.path.basename(zip_path)
    versao = versao_do_nome(nome)
    if not versao:
        raise RuntimeError(T("O nome do pacote não tem a versão ({0}).", nome))
    if not sf.CHAVE_PUBLICA_UPDATE:
        raise RuntimeError(T("Este instalador não tem a chave pública para conferir o pacote."))
    sig_path = zip_path + ".sig"
    try:
        with open(sig_path, encoding="ascii") as f:
            sig = bytes.fromhex(f.read(4096).strip())
    except (OSError, ValueError):
        raise RuntimeError(T("Não encontrei a assinatura do pacote ({0}).", os.path.basename(sig_path))) from None
    msg = sf.mensagem_assinatura(versao, nome, sf._sha256_file(zip_path))
    if not sf.ed25519_verificar(bytes.fromhex(sf.CHAVE_PUBLICA_UPDATE), msg, sig):
        raise RuntimeError(T("A assinatura digital do pacote não confere. Por segurança, nada foi instalado."))
    return versao


def extrair_pacote(zip_path, destino_tmp):
    """Extrai com segurança (bloqueia caminhos que saiam da pasta) e devolve a pasta onde está o .exe."""
    raiz_ok = os.path.realpath(destino_tmp)
    with zipfile.ZipFile(zip_path) as z:
        for m in z.infolist():
            alvo = os.path.realpath(os.path.join(destino_tmp, m.filename))
            if alvo != raiz_ok and not alvo.startswith(raiz_ok + os.sep):
                raise RuntimeError(T("pacote inválido (caminho suspeito dentro do .zip)"))
        z.extractall(destino_tmp)
    for dirpath, _dirs, files in os.walk(destino_tmp):
        if EXE_NOME in files:
            return dirpath
    raise RuntimeError(T('pacote inválido: não encontrei {0} dentro dele', EXE_NOME))


# --------------------------------------------------------------------------- #
# Instalação
# --------------------------------------------------------------------------- #
NAO_COPIAR = set(sf.USER_FILES) | {sf.BACKUP_DIR_NAME, sf.INSTALL_INFO}


def em_uso(caminho):
    """True se o arquivo está aberto como programa (um .exe rodando não pode ser aberto para gravação)."""
    if not os.path.exists(caminho):
        return False
    try:
        with open(caminho, "r+b"):
            return False
    except OSError:
        return True


def _copiar_com_tentativas(src, dst, tentativas=4):
    for i in range(tentativas):
        try:
            shutil.copy2(src, dst)
            return
        except PermissionError:
            if i == tentativas - 1:
                raise
            time.sleep(1)


def copiar_programa(raiz, destino, progresso=None):
    """
    Copia os arquivos do programa para 'destino' sem tocar nos dados do usuário (configurações, jogos personalizados,
    log, Meus Saves). O que já existia é guardado e volta se a cópia falhar. Retorna (itens do topo, bytes copiados).
    """
    itens = sorted(n for n in os.listdir(raiz) if n not in NAO_COPIAR)
    arquivos = []
    for n in itens:
        p = os.path.join(raiz, n)
        if os.path.isdir(p):
            for dp, _ds, fs in os.walk(p):
                arquivos += [os.path.join(dp, f) for f in fs]
        else:
            arquivos.append(p)
    os.makedirs(destino, exist_ok=True)
    guardados = []
    try:
        for n in itens:
            atual = os.path.join(destino, n)
            if os.path.lexists(atual):
                velho = atual + ".antigo-instalador"
                if os.path.isdir(velho):
                    shutil.rmtree(velho, ignore_errors=True)
                elif os.path.exists(velho):
                    os.remove(velho)
                os.replace(atual, velho)
                guardados.append((atual, velho))
        total, feitos = 0, 0
        for src in arquivos:
            rel = os.path.relpath(src, raiz)
            dst = os.path.join(destino, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            _copiar_com_tentativas(src, dst)
            total += os.path.getsize(src)
            feitos += 1
            if progresso:
                progresso(feitos / max(1, len(arquivos)))
    except Exception:
        for n in itens:  # desfaz: tira o que foi copiado pela metade e devolve o que existia
            p = os.path.join(destino, n)
            if os.path.isdir(p):
                shutil.rmtree(p, ignore_errors=True)
            elif os.path.exists(p):
                try:
                    os.remove(p)
                except OSError:
                    pass
        for atual, velho in guardados:
            try:
                os.replace(velho, atual)
            except OSError:
                pass
        raise
    for _atual, velho in guardados:
        if os.path.isdir(velho):
            shutil.rmtree(velho, ignore_errors=True)
        else:
            try:
                os.remove(velho)
            except OSError:
                pass
    return itens, total


def ler_config(destino):
    try:
        with open(os.path.join(destino, "configuracoes.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar_config(destino, pasta_backups, idioma=""):
    """Grava a pasta dos backups (e o idioma, se ainda não houver) sem apagar as outras configurações."""
    cfg = ler_config(destino)
    cfg["pasta_backups"] = pasta_backups
    if idioma and not cfg.get("idioma"):
        cfg["idioma"] = idioma
    arq = os.path.join(destino, "configuracoes.json")
    tmp = arq + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, arq)


def pasta_backups_da_instalacao(destino):
    """Pasta de backups que uma instalação existente usa ('' se não houver instalação)."""
    if not os.path.isdir(destino):
        return ""
    escolhida = str(ler_config(destino).get("pasta_backups") or "").strip()
    if escolhida:
        return escolhida
    antiga = os.path.join(destino, sf.BACKUP_DIR_NAME)
    return antiga if os.path.isdir(antiga) else ""


def tem_backups(pasta):
    try:
        return any(os.path.isfile(os.path.join(pasta, n, "backups.json")) for n in os.listdir(pasta))
    except OSError:
        return False


def _ps(script, timeout=60):
    """Roda um comando do PowerShell sem janela (texto em Unicode via -EncodedCommand)."""
    enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    return subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                           "-EncodedCommand", enc], creationflags=NO_WINDOW, capture_output=True, timeout=timeout)


def _ps_txt(s):
    return "'" + str(s).replace("'", "''") + "'"


def criar_atalho(lnk, alvo, pasta_trabalho, argumentos="", icone=""):
    """Cria um atalho .lnk usando o próprio Windows (WScript.Shell)."""
    os.makedirs(os.path.dirname(lnk), exist_ok=True)
    script = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut({_ps_txt(lnk)});"
              f"$s.TargetPath={_ps_txt(alvo)};$s.WorkingDirectory={_ps_txt(pasta_trabalho)};"
              f"$s.IconLocation={_ps_txt((icone or alvo) + ',0')};"
              + (f"$s.Arguments={_ps_txt(argumentos)};" if argumentos else "") + "$s.Save()")
    r = _ps(script)
    if r.returncode != 0 or not os.path.exists(lnk):
        raise RuntimeError(T("Não consegui criar o atalho {0}.", os.path.basename(lnk)))


def registrar(chave, destino, versao, comando_desinstalar, tamanho_bytes, teste=False, icone=""):
    """Cria/atualiza a entrada em Configurações > Aplicativos instalados (só para este usuário)."""
    w = _winreg()
    if not w:
        raise RuntimeError(T("isso só funciona no Windows"))
    exe = os.path.join(destino, EXE_NOME)
    with w.CreateKeyEx(w.HKEY_CURRENT_USER, sf.UNINSTALL_KEY + "\\" + chave, 0, w.KEY_SET_VALUE) as k:
        txt = {"DisplayName": APP_NAME + (" (teste)" if teste else ""), "DisplayVersion": versao,
               "Publisher": sf.autor_projeto() or APP_NAME, "DisplayIcon": icone or exe, "InstallLocation": destino,
               "UninstallString": comando_desinstalar, "URLInfoAbout": sf.url_projeto() or "",
               "InstallDate": datetime.now().strftime("%Y%m%d")}
        for nome, valor in txt.items():
            w.SetValueEx(k, nome, 0, w.REG_SZ, str(valor))
        for nome, valor in {"NoModify": 1, "NoRepair": 1, "EstimatedSize": max(1, tamanho_bytes // 1024)}.items():
            w.SetValueEx(k, nome, 0, w.REG_DWORD, int(valor))


def instalacao_registrada(chave):
    """Pasta de uma instalação já registrada com essa chave ('' se não houver)."""
    w = _winreg()
    if not w:
        return ""
    try:
        with w.OpenKey(w.HKEY_CURRENT_USER, sf.UNINSTALL_KEY + "\\" + chave) as k:
            p = str(w.QueryValueEx(k, "InstallLocation")[0]).strip().strip('"')
        return p if p and os.path.isdir(p) else ""
    except OSError:
        return ""


def comando_desinstalar(destino, teste=False):
    """
    O que o Windows roda ao desinstalar. Rodando pelo Python (sem compilar), usa o código desta pasta: o .exe instalado
    pode ser de uma versão que ainda não sabe desinstalar (antes da 1.0.7) e só abriria o programa.
    """
    if not getattr(sys, "frozen", False):
        py = sys.executable
        pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
        gui = os.path.join(os.path.dirname(os.path.abspath(__file__)), "savefinder_gui.pyw")
        return f'"{pyw if os.path.exists(pyw) else py}" "{gui}" --desinstalar --pasta "{destino}"'
    return f'"{os.path.join(destino, EXE_NOME)}" --desinstalar'


def instalar(op, progresso=lambda frac, txt: None):
    """
    op: zip, destino, pasta_backups, atalho_desktop, teste, idioma.
    Retorna o caminho do .exe instalado. Levanta RuntimeError com uma mensagem clara se algo der errado.
    """
    destino, teste = os.path.normpath(op["destino"]), bool(op.get("teste"))
    chave = CHAVE_TESTE if teste else CHAVE_NORMAL
    log(f"instalando {op['zip']} em {destino} (teste={teste})")
    progresso(0.02, T("Conferindo a assinatura do pacote..."))
    versao = conferir_pacote(op["zip"])
    exe = os.path.join(destino, EXE_NOME)
    if em_uso(exe):
        raise RuntimeError(T("O {0} está aberto. Feche o programa (inclusive na bandeja, perto do relógio) e tente de novo.", APP_NAME))
    tmp = tempfile.mkdtemp(prefix=APP_SLUG + "-instalar-")
    try:
        progresso(0.08, T("Extraindo os arquivos..."))
        raiz = extrair_pacote(op["zip"], tmp)
        progresso(0.15, T("Copiando o programa..."))
        itens, tamanho = copiar_programa(raiz, destino, lambda f: progresso(0.15 + 0.65 * f, T("Copiando o programa...")))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    icone = ""  # o ícone vai junto para a pasta instalada (atalhos e Aplicativos instalados usam ele)
    origem_ico = sf.caminho_icone()
    if origem_ico:
        try:
            destino_ico = os.path.join(destino, sf.ICONE_NOME)
            if os.path.normcase(os.path.abspath(origem_ico)) != os.path.normcase(os.path.abspath(destino_ico)):
                shutil.copy2(origem_ico, destino_ico)
            icone = destino_ico
            if sf.ICONE_NOME not in itens:
                itens.append(sf.ICONE_NOME)
        except OSError as e:
            log(f"não consegui copiar o ícone: {e}")
    progresso(0.82, T("Gravando as configurações..."))
    os.makedirs(op["pasta_backups"], exist_ok=True)
    gravar_config(destino, op["pasta_backups"], op.get("idioma", ""))
    progresso(0.88, T("Criando os atalhos..."))
    nome_atalho = APP_NAME + (" (teste)" if teste else "") + ".lnk"
    atalhos = [os.path.join(pasta_menu_iniciar(), nome_atalho)]
    if op.get("atalho_desktop"):
        atalhos.append(os.path.join(pasta_area_de_trabalho(), nome_atalho))
    else:  # desmarcou: tira o atalho de uma instalação anterior
        velho = os.path.join(pasta_area_de_trabalho(), nome_atalho)
        if os.path.exists(velho):
            try:
                os.remove(velho)
            except OSError:
                pass
    for lnk in atalhos:
        criar_atalho(lnk, exe, destino, icone=icone)
    progresso(0.95, T("Registrando em Aplicativos instalados..."))
    registrar(chave, destino, versao, comando_desinstalar(destino, teste), tamanho, teste, icone)
    info = {"versao": versao, "chave_registro": chave, "atalhos": atalhos, "arquivos": itens, "teste": teste,
            "instalado_em": datetime.now().isoformat(timespec="seconds")}
    with open(os.path.join(destino, sf.INSTALL_INFO), "w", encoding="utf-8") as f:
        json.dump(info, f, ensure_ascii=False, indent=2)
    progresso(1.0, T("Pronto!"))
    log("instalação concluída")
    return exe


def idioma_do_windows():
    try:
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
    except Exception:  # noqa: BLE001
        return "pt-BR"
    return {0x16: "pt-BR", 0x0A: "es"}.get(lid, "en")


# --------------------------------------------------------------------------- #
# Janela
# --------------------------------------------------------------------------- #
BG, PANEL, TEXT, MUTED, ACCENT, WARN, ERR = "#162231", "#0c1526", "#e6edf7", "#8a97ab", "#4ea1ff", "#e0b050", "#ff7a7a"
BTN, BTN_HOVER, BTN_BORDER = "#254864", "#2f5d80", "#3a6585"


def main():
    import customtkinter as ctk
    from tkinter import filedialog, messagebox

    argv = sys.argv[1:]
    teste = "--teste" in argv
    if idiomas:
        idiomas.definir_idioma(idioma_do_windows())

    class Instalador(ctk.CTk):
        def __init__(self):
            super().__init__()
            ctk.set_appearance_mode("dark")
            self.configure(fg_color=BG)
            self.resizable(False, False)
            self.geometry("680x470")
            self.protocol("WM_DELETE_WINDOW", self._fechar)
            ico = sf.caminho_icone()
            if os.name == "nt" and not getattr(sys, "frozen", False):
                try:  # pelo Python: ícone próprio na barra de tarefas (senão aparece o do Python)
                    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("IgorLimaZ.AcheMeuSave.instalador")
                except Exception:  # noqa: BLE001
                    pass
            if ico and os.name == "nt":
                try:
                    self.iconbitmap(ico)
                except Exception:  # noqa: BLE001
                    pass
            self.zip = achar_pacote(argv)
            if not self.zip:
                self.withdraw()
                self.zip = filedialog.askopenfilename(title=T("Escolha o pacote AcheMeuSave-X.Y.Z.zip"),
                                                      filetypes=[("Zip", "*.zip")])
                self.deiconify()
                if not self.zip:
                    self.after(10, self.destroy)
                    return
            self.versao = versao_do_nome(self.zip)
            existente = instalacao_registrada(CHAVE_TESTE if teste else CHAVE_NORMAL)
            self.existente = existente
            self.var_destino = ctk.StringVar(value=existente or pasta_programa_padrao(teste))
            bk = pasta_backups_da_instalacao(existente) if existente else ""
            self.bk_anterior = bk
            self.var_backups = ctk.StringVar(value=bk or pasta_backups_padrao(teste))
            self.var_atalho = ctk.BooleanVar(value=True)
            self.var_iniciar = ctk.BooleanVar(value=True)
            self.var_idioma = ctk.StringVar(value=idiomas.idioma_atual() if idiomas else "pt-BR")
            self.fila = queue.Queue()
            self.ocupado = False
            self.tela = 1
            self._montar()

        # ---------------------------------------------------------- estrutura
        def _montar(self):
            for w in self.winfo_children():
                w.destroy()
            self.title(T("Instalar o {0}", APP_NAME) + (" (teste)" if teste else ""))
            topo = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=0, height=86)
            topo.pack(fill="x")
            topo.pack_propagate(False)
            ctk.CTkLabel(topo, text=APP_NAME, text_color=TEXT, font=("Segoe UI", 24, "bold")).place(x=28, y=14)
            ctk.CTkLabel(topo, text=T("Versão {0}", self.versao) + ("   •   " + T("MODO DE TESTE") if teste else ""),
                         text_color=WARN if teste else MUTED, font=("Segoe UI", 12)).place(x=30, y=52)
            if self.tela == 1 and idiomas:
                nomes = list(idiomas.IDIOMAS.values())
                cods = list(idiomas.IDIOMAS.keys())
                om = ctk.CTkOptionMenu(topo, values=nomes, width=170, command=lambda n: self._trocar_idioma(cods[nomes.index(n)]),
                                       fg_color=BTN, button_color=BTN, button_hover_color=BTN_HOVER)
                om.set(idiomas.IDIOMAS.get(self.var_idioma.get(), nomes[0]))
                om.place(relx=1.0, x=-24, y=28, anchor="ne")
            self.corpo = ctk.CTkFrame(self, fg_color="transparent")
            self.corpo.pack(fill="both", expand=True, padx=28, pady=(18, 0))
            self.rodape = ctk.CTkFrame(self, fg_color="transparent")
            self.rodape.pack(fill="x", padx=28, pady=18)
            {1: self._tela_programa, 2: self._tela_backups, 3: self._tela_progresso, 4: self._tela_fim,
             5: self._tela_erro}[self.tela]()

        def _trocar_idioma(self, cod):
            self.var_idioma.set(cod)
            if idiomas:
                idiomas.definir_idioma(cod)
            self._montar()

        def _texto(self, txt, cor=TEXT, tam=13, **kw):
            return ctk.CTkLabel(self.corpo, text=txt, text_color=cor, font=("Segoe UI", tam), justify="left",
                                anchor="w", wraplength=620, **kw)

        def _botao(self, txt, cmd, principal=False, **kw):
            return ctk.CTkButton(self.rodape, text=txt, command=cmd, width=120, height=36, corner_radius=8,
                                 fg_color=ACCENT if principal else BTN, hover_color="#3b8ee6" if principal else BTN_HOVER,
                                 border_width=0 if principal else 1, border_color=BTN_BORDER,
                                 text_color="#0b1a2e" if principal else TEXT, font=("Segoe UI", 13, "bold" if principal else "normal"), **kw)

        def _campo_pasta(self, var, ao_trocar):
            linha = ctk.CTkFrame(self.corpo, fg_color="transparent")
            linha.pack(fill="x", pady=(6, 4))
            ctk.CTkEntry(linha, textvariable=var, state="readonly", height=34, fg_color=PANEL, border_color="#26354d",
                         text_color=TEXT, font=("Segoe UI", 12)).pack(side="left", fill="x", expand=True)
            ctk.CTkButton(linha, text=T("Alterar..."), width=110, height=34, fg_color=BTN, hover_color=BTN_HOVER,
                          border_width=1, border_color=BTN_BORDER, command=ao_trocar).pack(side="left", padx=(10, 0))

        # ---------------------------------------------------------- telas
        def _tela_programa(self):
            titulo = T("Atualizar o {0}", APP_NAME) if self.existente else T("Bem-vindo ao instalador do {0}", APP_NAME)
            self._texto(titulo, tam=18).pack(fill="x")
            self._texto(T("O programa será instalado só para o seu usuário: não precisa de permissão de administrador. "
                          "Ele encontra, copia e restaura os saves dos seus jogos."), cor=MUTED, tam=12).pack(fill="x", pady=(6, 14))
            self._texto(T("Pasta do programa:")).pack(fill="x")
            self._campo_pasta(self.var_destino, self._escolher_destino)
            if self.existente:
                self._texto(T("Já existe uma instalação nesta pasta: só os arquivos do programa serão trocados. "
                              "Suas configurações e backups ficam."), cor=MUTED, tam=11).pack(fill="x")
            ctk.CTkCheckBox(self.corpo, text=T("Criar atalho na Área de Trabalho"), variable=self.var_atalho,
                            text_color=TEXT, font=("Segoe UI", 13)).pack(anchor="w", pady=(16, 0))
            self._texto(T("Licença MIT. Código aberto: {0}", sf.url_projeto() or ""), cor=MUTED, tam=11).pack(fill="x", side="bottom")
            self._botao(T("Avançar"), self._avancar_1, principal=True).pack(side="right")
            self._botao(T("Cancelar"), self._fechar).pack(side="right", padx=10)

        def _tela_backups(self):
            self._texto(T("Onde guardar os backups?"), tam=18).pack(fill="x")
            self._texto(T("É nesta pasta que ficam as cópias dos seus saves. Escolha um lugar fácil de achar; "
                          "se quiser, depois dá para mudar em Configurações."), cor=MUTED, tam=12).pack(fill="x", pady=(6, 14))
            self._texto(T("Pasta dos backups:")).pack(fill="x")
            self._campo_pasta(self.var_backups, self._escolher_backups)
            self.lbl_aviso = self._texto("", cor=WARN, tam=12)
            self.lbl_aviso.pack(fill="x", pady=(8, 0))
            self._atualizar_aviso()
            self._botao(T("Instalar"), self._avancar_2, principal=True).pack(side="right")
            self._botao(T("Cancelar"), self._fechar).pack(side="right", padx=10)
            self._botao(T("Voltar"), lambda: self._ir(1)).pack(side="right")

        def _tela_progresso(self):
            self._texto(T("Instalando..."), tam=18).pack(fill="x")
            self.lbl_passo = self._texto("", cor=MUTED, tam=12)
            self.lbl_passo.pack(fill="x", pady=(18, 8))
            self.barra = ctk.CTkProgressBar(self.corpo, height=14, progress_color=ACCENT)
            self.barra.set(0)
            self.barra.pack(fill="x")
            self.ocupado = True
            op = {"zip": self.zip, "destino": self.var_destino.get(), "pasta_backups": self.var_backups.get(),
                  "atalho_desktop": self.var_atalho.get(), "teste": teste, "idioma": self.var_idioma.get()}

            def rodar():
                try:
                    self.exe = instalar(op, lambda f, t: self.fila.put(("prog", f, t)))
                    self.fila.put(("fim",))
                except Exception as e:  # noqa: BLE001
                    log(f"ERRO: {e!r}")
                    self.fila.put(("erro", str(e)))
            threading.Thread(target=rodar, daemon=True).start()
            self.after(100, self._ler_fila)

        def _tela_fim(self):
            self._texto(T("Pronto! O {0} foi instalado.", APP_NAME), tam=18).pack(fill="x")
            self._texto(T("Você encontra o programa no Menu Iniciar{0}. Os backups ficam em:\n{1}",
                          T(" e na Área de Trabalho") if self.var_atalho.get() else "", self.var_backups.get()),
                        cor=MUTED, tam=12).pack(fill="x", pady=(8, 16))
            if self.bk_anterior and os.path.normcase(self.bk_anterior) != os.path.normcase(self.var_backups.get()) \
                    and tem_backups(self.bk_anterior):
                self._texto(T("Os backups antigos não foram movidos: continuam em {0}", self.bk_anterior),
                            cor=WARN, tam=12).pack(fill="x", pady=(0, 12))
            ctk.CTkCheckBox(self.corpo, text=T("Iniciar o {0}", APP_NAME), variable=self.var_iniciar,
                            text_color=TEXT, font=("Segoe UI", 13)).pack(anchor="w")
            self._botao(T("Concluir"), self._concluir, principal=True).pack(side="right")

        def _tela_erro(self):
            self._texto(T("A instalação não terminou"), cor=ERR, tam=18).pack(fill="x")
            self._texto(self.erro, tam=13).pack(fill="x", pady=(10, 10))
            self._texto(T("Nada do que você já tinha foi apagado. Detalhes em: {0}", LOG), cor=MUTED, tam=11).pack(fill="x")
            self._botao(T("Fechar"), self.destroy, principal=True).pack(side="right")
            self._botao(T("Tentar de novo"), lambda: self._ir(1)).pack(side="right", padx=10)

        # ---------------------------------------------------------- ações
        def _ir(self, tela):
            self.tela = tela
            self._montar()

        def _escolher_destino(self):
            p = filedialog.askdirectory(title=T("Pasta do programa"), initialdir=os.path.dirname(self.var_destino.get()))
            if p:
                self.var_destino.set(com_nome_final(p, APP_SLUG))

        def _escolher_backups(self):
            atual = self.var_backups.get()
            p = filedialog.askdirectory(title=T("Pasta dos backups"),
                                        initialdir=os.path.dirname(atual) if os.path.isdir(os.path.dirname(atual)) else pasta_area_de_trabalho())
            if p:
                self.var_backups.set(com_nome_final(p, sf.BACKUP_DIR_NAME))
                self._atualizar_aviso()

        def _atualizar_aviso(self):
            avisos = []
            if no_onedrive(self.var_backups.get()):
                avisos.append(T("Esta pasta fica no OneDrive: os backups também vão para a nuvem e ocupam espaço lá."))
            if self.bk_anterior and os.path.normcase(self.bk_anterior) != os.path.normcase(self.var_backups.get()) \
                    and tem_backups(self.bk_anterior):
                avisos.append(T("Os backups que você já tem continuam em {0} (não serão movidos).", self.bk_anterior))
            self.lbl_aviso.configure(text="\n\n".join(avisos))

        def _avancar_1(self):
            erro = validar_pasta(self.var_destino.get(), "programa")
            if erro:
                messagebox.showwarning(APP_NAME, erro, parent=self)
                return
            self._ir(2)

        def _avancar_2(self):
            erro = validar_pasta(self.var_backups.get(), "backups", self.var_destino.get())
            if erro:
                messagebox.showwarning(APP_NAME, erro, parent=self)
                return
            self._ir(3)

        def _ler_fila(self):
            try:
                while True:
                    m = self.fila.get_nowait()
                    if m[0] == "prog":
                        self.barra.set(m[1])
                        self.lbl_passo.configure(text=m[2])
                    elif m[0] == "fim":
                        self.ocupado = False
                        self._ir(4)
                        return
                    elif m[0] == "erro":
                        self.ocupado = False
                        self.erro = m[1]
                        self._ir(5)
                        return
            except queue.Empty:
                pass
            self.after(100, self._ler_fila)

        def _concluir(self):
            if self.var_iniciar.get():
                try:
                    subprocess.Popen([self.exe], cwd=os.path.dirname(self.exe), close_fds=True,
                                     creationflags=0x00000008 | 0x00000200)
                except OSError as e:
                    log(f"não consegui abrir o programa: {e}")
            self.destroy()

        def _fechar(self):
            if self.ocupado:
                return  # não interrompe uma cópia no meio
            if self.tela in (4, 5) or messagebox.askyesno(APP_NAME, T("Cancelar a instalação?"), parent=self):
                self.destroy()

    Instalador().mainloop()


if __name__ == "__main__":
    main()
