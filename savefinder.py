#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
savefinder.py - encontra a pasta de save de um jogo e imprime SOMENTE os caminhos.

Uso:
    python savefinder.py 3357650                 # automático (manifesto -> varredura -> powershell)
    python savefinder.py Pragmata                # também aceita o nome do jogo
    python savefinder.py 3357650 --modo manifesto
    python savefinder.py 3357650 --modo varredura
    python savefinder.py 3357650 --modo powershell
    python savefinder.py 3357650 --pasta-jogo "D:\\Games\\Pragmata"
    python savefinder.py 3357650 --profundo      # powershell varrendo todos os discos

Modos:
    manifesto   consulta o manifesto aberto do Ludusavi (derivado do PCGamingWiki)
    varredura   procura o AppID / nome em locais típicos (AppData, Documents, etc.)
    powershell  procura o AppID diretamente via PowerShell (Get-ChildItem)
    auto        tenta manifesto; se nada existir no PC, tenta varredura; depois powershell

Tudo que não é caminho (avisos, progresso) vai para stderr; o stdout só tem caminhos.
Requisito para o modo manifesto: pip install pyyaml
"""
import argparse
import glob
import hashlib
import json
import logging
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import zipfile
from email.utils import parsedate_to_datetime
import urllib.parse
import urllib.request
from datetime import datetime
from functools import lru_cache
from logging.handlers import RotatingFileHandler
from pathlib import Path

try:
    from idiomas import T, IDIOMAS  # textos da interface em vários idiomas (pt-BR é o padrão)
except ImportError:  # sem o idiomas.py o programa funciona só em português
    IDIOMAS = {"pt-BR": "Português (Brasil)"}

    def T(texto, *args):
        return texto.format(*args) if args else texto

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def app_root():
    """Pasta onde estão o savefinder_gui e o savefinder (ou o .exe)."""
    return os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))


LOG_FILE = os.path.join(app_root(), "savefinder.log")
SETTINGS_FILE = os.path.join(app_root(), "configuracoes.json")
CUSTOM_FILE = os.path.join(app_root(), "jogos_personalizados.json")
APP_NAME = "Ache meu Save"  # nome provisório; igual em todos os idiomas (não é traduzido)
APP_SLUG = "AcheMeuSave"   # nome sem espaços: .exe, pasta de distribuição e entrada de inicialização do Windows
APP_VERSION = "1.0.10"
CHAVE_PUBLICA_UPDATE = "10cdec9a2433ef33fd5baf4455fc835c5bf42df6f27b454ed3b17fe8498fe769"  # chave pública Ed25519 (64 caracteres hex) que assina as releases; veja ferramentas_release.py
GITHUB_REPO = "IgorLimaZ/AcheMeuSave"  # "usuario/repositorio" da página do projeto no GitHub; vazio = atualização do programa desligada
EMBEDDED_NAME = "manifesto_embutido.json"  # manifesto que vai junto com o programa (somente leitura)
ICONE_NOME = "icone.ico"                   # ícone do programa (janela, bandeja, instalador)
INDEX_VERSION = 2  # muda quando o formato do índice do manifesto muda (força baixar de novo)

MANIFEST_URL = (
    "https://raw.githubusercontent.com/mtkennerly/ludusavi-manifest/master/data/manifest.yaml"
)
CACHE_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "savefinder"
CACHE_FILE = CACHE_DIR / "manifest_index.json"
META_FILE = CACHE_DIR / "manifest_meta.json"  # guarda a versão (ETag) do manifesto baixado
CHECK_FILE = CACHE_DIR / "manifest_check.json"  # quando foi a última verificação bem-sucedida
CACHE_MAX_AGE = 7 * 24 * 3600  # 7 dias
SCAN_MAX_DEPTH = 6


def log(msg):
    print(msg, file=sys.stderr)


_logger = logging.getLogger("savefinder")


def _setup_log():
    if _logger.handlers:
        return
    _logger.setLevel(logging.INFO)
    try:
        h = RotatingFileHandler(LOG_FILE, maxBytes=512 * 1024, backupCount=2, encoding="utf-8")
    except OSError:
        return  # pasta sem permissão de escrita: segue sem log em arquivo
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    _logger.addHandler(h)


def log_info(msg):
    """Registra uma linha em savefinder.log (ao lado do programa)."""
    _setup_log()
    _logger.info(msg)


def log_error(msg, exc=False):
    _setup_log()
    _logger.error(msg, exc_info=exc)


class Cancelado(Exception):
    """A operação foi cancelada pelo usuário."""


def _checar(cancelar):
    if cancelar and cancelar():
        raise Cancelado()


_long_cache = [0.0, True]


def _long_enabled():
    agora = time.time()
    if agora - _long_cache[0] > 2:  # relê a configuração no máximo a cada 2 s
        _long_cache[0], _long_cache[1] = agora, bool(load_settings().get("caminhos_longos", True))
    return _long_cache[1]


def lp(path):
    r"""
    Caminho no formato que o Windows aceita acima de 260 caracteres (\\?\C:\...). É usado SÓ na hora de
    copiar, comparar e apagar arquivos: o que fica gravado nos backups e o que aparece na tela continuam
    sendo o caminho normal, por isso a restauração sempre vai para o lugar certo.
    """
    if os.name != "nt" or not path or str(path).upper().startswith("HKEY_") or not _long_enabled():
        return path
    p = os.path.abspath(path)
    if p.startswith("\\\\?\\"):
        return p
    if p.startswith("\\\\"):  # caminho de rede
        return "\\\\?\\UNC\\" + p[2:]
    return "\\\\?\\" + p


DEFAULT_SETTINGS = {
    "pasta_backups": "",         # vazio = "Meus Saves" ao lado do programa
    "limite_mb": 500,            # acima disso, pergunta antes de fazer o backup
    "verificar_copia": True,     # confere a cópia depois de copiar
    "backup_automatico": False,  # backup quando um jogo vigiado fecha
    "vigiados": [],              # [{jogo, appid, pasta, caminhos}]
    "filtrar": True,
    "profundo": False,
    "modo": "",
    "seguranca": True,
    "caminhos_longos": True,         # usa o prefixo \\?\ do Windows para caminhos acima de 260 caracteres
    "verificar_antes_restaurar": True,  # confere a integridade do backup antes de restaurar
    "bandeja": False,                # fechar a janela mantém o programa rodando na bandeja
    "iniciar_windows": False,        # inicia junto com o Windows
    "periodico_ativo": False,        # backup periódico enquanto um jogo escolhido está aberto
    "intervalo_min": 15,             # de quantos em quantos minutos
    "idioma": "pt-BR",               # idioma da interface: pt-BR (padrão), en, es
    "ignorar_versao": "",            # versão nova que o usuário pediu para não ser avisado de novo
    "limitar_auto": False,           # limitar os backups automáticos de cada jogo (padrão: manter todos)
    "limite_auto": 5,                # quantos backups automáticos manter por jogo, quando limitado
    "limites_jogo": {},              # {pasta do jogo em "Meus Saves": N}; 0 = manter todos; ausente = segue o geral
}


# Leitura segura: um arquivo que existe mas não pôde ser lido NUNCA é sobrescrito por uma lista/config "vazia".
#  - bloqueado (antivírus, OneDrive, outro programa): tenta de novo; se continuar, nada é salvo por cima nesta sessão.
#  - conteúdo inválido: guarda uma cópia "<nome>.corrompido-<data>" e só então permite salvar de novo.
PROBLEMAS_LEITURA = []      # [(arquivo, "bloqueado" | "corrompido", cópia_ou_"")], para a interface avisar
_ARQ_BLOQUEADO = set()      # arquivos cuja última leitura falhou por bloqueio: não salvar por cima


def _ler_json_seguro(arquivo, tipo_esperado, tentativas=4, espera=0.4):
    """
    Retorna (dados, situacao): situacao = "ok" | "ausente" | "bloqueado" | "corrompido".
    "corrompido" guarda uma cópia do arquivo ruim antes de devolver.
    """
    if not os.path.exists(arquivo):
        _ARQ_BLOQUEADO.discard(arquivo)
        return None, "ausente"
    texto = None
    for i in range(tentativas):
        try:
            texto = Path(arquivo).read_text(encoding="utf-8-sig")
            break
        except FileNotFoundError:
            _ARQ_BLOQUEADO.discard(arquivo)
            return None, "ausente"
        except (OSError, UnicodeDecodeError) as e:
            if isinstance(e, UnicodeDecodeError):
                break
            if i == tentativas - 1:
                log_error(f"não consegui ler {os.path.basename(arquivo)} (bloqueado?): {e}")
                _ARQ_BLOQUEADO.add(arquivo)
                _anotar_problema(arquivo, "bloqueado", "")
                return None, "bloqueado"
            time.sleep(espera)
    try:
        if texto is None:
            raise ValueError("texto ilegível")
        dados = json.loads(texto)
        if not isinstance(dados, tipo_esperado):
            raise ValueError("formato inesperado")
    except ValueError as e:
        copia = f"{arquivo}.corrompido-{datetime.now():%Y-%m-%d_%H-%M-%S}"
        try:
            shutil.copy2(arquivo, copia)
        except OSError:
            copia = ""
        log_error(f"{os.path.basename(arquivo)} inválido ({e}); cópia guardada em {copia or '(não consegui copiar)'}")
        _ARQ_BLOQUEADO.discard(arquivo)
        _anotar_problema(arquivo, "corrompido", copia)
        return None, "corrompido"
    _ARQ_BLOQUEADO.discard(arquivo)
    return dados, "ok"


def _anotar_problema(arquivo, tipo, copia):
    if not any(p[0] == arquivo and p[1] == tipo for p in PROBLEMAS_LEITURA):
        PROBLEMAS_LEITURA.append((arquivo, tipo, copia))


def _pode_gravar(arquivo):
    """Só grava se a última leitura não falhou por bloqueio (senão apagaria dados que não chegamos a ler)."""
    if arquivo not in _ARQ_BLOQUEADO:
        return True
    _dados, sit = _ler_json_seguro(arquivo, (dict, list), tentativas=2)
    if sit in ("ausente", "corrompido"):
        return True
    # o arquivo voltou a ser legível (ou continua bloqueado): o que está na memória veio de uma leitura que falhou
    log_error(f"não salvei {os.path.basename(arquivo)}: ele não foi lido nesta sessão e eu apagaria o que já existe")
    _ARQ_BLOQUEADO.add(arquivo)
    return False


def _gravar_json(arquivo, dados):
    tmp = Path(arquivo + ".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, arquivo)


def load_settings():
    d = dict(DEFAULT_SETTINGS)
    dados, _sit = _ler_json_seguro(SETTINGS_FILE, dict)
    if dados:
        d.update(dados)
    return d


def save_settings(d):
    if not _pode_gravar(SETTINGS_FILE):
        return False
    try:
        _gravar_json(SETTINGS_FILE, d)
        return True
    except OSError as e:
        log_error(f"não consegui salvar as configurações: {e}")
        return False


def load_custom_games():
    """Jogos cadastrados à mão: [{name, appid, paths}]."""
    dados, _sit = _ler_json_seguro(CUSTOM_FILE, list)
    return [g for g in (dados or []) if isinstance(g, dict) and g.get("name")]


def save_custom_games(lista):
    if not _pode_gravar(CUSTOM_FILE):
        return False
    try:
        _gravar_json(CUSTOM_FILE, lista)
        return True
    except OSError as e:
        log_error(f"não consegui salvar os jogos personalizados: {e}")
        return False


def custom_entries():
    """Jogos personalizados no mesmo formato das entradas do manifesto."""
    out = []
    for g in load_custom_games():
        appid = str(g.get("appid") or "").strip()
        caminhos = [str(x).strip() for x in g.get("paths", []) if str(x).strip()]
        out.append({
            "name": g["name"],
            "steam_id": int(appid) if appid.isdigit() else None,
            "install": [],
            "files": [x for x in caminhos if not x.upper().startswith("HKEY_")],
            "registry": [x.replace("/", "\\") for x in caminhos if x.upper().startswith("HKEY_")],
            "custom": True,
        })
    return out


# --------------------------------------------------------------------------- #
# Exportar / importar jogos personalizados (caminhos portáteis)
# --------------------------------------------------------------------------- #
FORMATO_EXPORTACAO = "AcheMeuSave-jogos"
_MARCADORES_PORTATEIS = ("<winLocalAppDataLow>", "<winLocalAppData>", "<winAppData>", "<winDocuments>",
                         "<winPublic>", "<winProgramData>", "<home>")
_RE_ID64 = re.compile(r"(?<!\d)7656119\d{10}(?!\d)")
LIMITE_IMPORT_JOGOS = 1000
LIMITE_IMPORT_CAMINHOS = 50
LIMITE_IMPORT_TEXTO = 1024


def caminho_portavel(caminho):
    """
    Deixa o caminho válido em qualquer PC e sem dados pessoais: troca a pasta do usuário por marcadores
    (<winAppData>, <winDocuments>, <home>...), a pasta da Steam por <root>, IDs de conta Steam por
    <storeUserId> e o nome de usuário do Windows por <osUserName>. Chaves do registro ficam como estão.
    """
    p = str(caminho or "").strip()
    if not p or p.upper().startswith("HKEY_") or p.startswith("<"):
        return p
    p = os.path.normpath(p)
    dirs = win_dirs()
    achados = []
    for m in _MARCADORES_PORTATEIS:
        rel = _rel_to(p, str(dirs[m]))
        if rel is not None:
            achados.append((len(str(dirs[m])), m, rel))
    for raiz in steam_roots():
        rel = _rel_to(p, raiz)
        if rel is not None:
            achados.append((len(raiz), "<root>", rel))
    if achados:
        _, marcador, rel = max(achados)
        partes = [x for x in rel.replace("\\", "/").split("/") if x]
    else:
        drive, resto = os.path.splitdrive(p)
        marcador, partes = drive, [x for x in resto.replace("\\", "/").split("/") if x]
    usuario = (os.environ.get("USERNAME") or "").strip().lower()
    saida = []
    for i, parte in enumerate(partes):
        if marcador == "<root>" and i == 1 and partes[0].lower() == "userdata" and parte.isdigit():
            parte = "<storeUserId>"
        elif _RE_ID64.fullmatch(parte):
            parte = "<storeUserId>"
        elif usuario and parte.lower() == usuario:
            parte = "<osUserName>"
        saida.append(parte)
    if not marcador.startswith("<"):  # caminho fora das pastas do usuário (ex.: D:\Jogos\...): fica absoluto
        return marcador + "\\" + "\\".join(saida) if saida else marcador + "\\"
    return marcador + ("/" + "/".join(saida) if saida else "")


def caminho_local(caminho):
    """Desfaz caminho_portavel() neste PC. <root> e <storeUserId> ficam: a busca os resolve (Steam/curinga)."""
    p = str(caminho or "").strip()
    if not p or p.upper().startswith("HKEY_"):
        return p
    usuario = os.environ.get("USERNAME") or ""
    if usuario:
        p = p.replace("<osUserName>", usuario)
    marcador, sep, rel = p.partition("/")
    pasta = win_dirs().get(marcador) if marcador in _MARCADORES_PORTATEIS else None
    if pasta:
        return os.path.normpath(os.path.join(str(pasta), *[x for x in rel.split("/") if x]))
    if p.startswith("<"):
        return p
    return os.path.normpath(p)


def exportar_jogos(destino, nomes=None):
    """Grava os jogos personalizados (todos, ou só os de 'nomes') num arquivo portátil. Retorna (jogos, caminhos_fixos)."""
    jogos = load_custom_games()
    if nomes:
        alvo = {n.lower() for n in nomes}
        jogos = [g for g in jogos if g["name"].lower() in alvo]
    saida, fixos = [], 0
    for g in jogos:
        paths = []
        for x in g.get("paths", []):
            px = caminho_portavel(x)
            if px and not px.startswith("<") and not px.upper().startswith("HKEY_"):
                fixos += 1  # ficou absoluto (ex.: D:\Jogos): só funciona se o outro PC tiver a mesma pasta
            paths.append(px)
        saida.append({"name": g["name"], "appid": str(g.get("appid") or ""), "paths": paths})
    dados = {"formato": FORMATO_EXPORTACAO, "versao": 1, "programa": f"{APP_NAME} {APP_VERSION}", "jogos": saida}
    tmp = Path(str(destino) + ".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, destino)
    log_info(f"exportados {len(saida)} jogo(s) personalizado(s)")
    return len(saida), fixos


def ler_importacao(arquivo):
    """
    Lê e valida um arquivo exportado. Retorna {"jogos": [...], "novos": [...], "iguais": [...], "conflitos": [...]}
    com os caminhos já convertidos para este PC. Levanta ValueError se o arquivo não for válido.
    """
    try:
        if os.path.getsize(arquivo) > 5 * 1024 * 1024:
            raise ValueError(T("arquivo grande demais"))
        dados = json.loads(Path(arquivo).read_text(encoding="utf-8-sig"))
    except ValueError as e:
        raise ValueError(T("arquivo inválido: {0}", e)) from None
    if not isinstance(dados, dict) or dados.get("formato") != FORMATO_EXPORTACAO or not isinstance(dados.get("jogos"), list):
        raise ValueError(T("este arquivo não é uma exportação de jogos do {0}", APP_NAME))
    jogos, vistos = [], set()
    for g in dados["jogos"][:LIMITE_IMPORT_JOGOS]:
        if not isinstance(g, dict):
            continue
        nome = str(g.get("name") or "").strip()[:200]
        appid = str(g.get("appid") or "").strip()
        if not nome or nome.lower() in vistos:
            continue
        if not appid.isdigit():
            appid = ""
        paths = []
        for x in (g.get("paths") if isinstance(g.get("paths"), list) else [])[:LIMITE_IMPORT_CAMINHOS]:
            x = str(x or "").strip()
            if not x or len(x) > LIMITE_IMPORT_TEXTO or "\x00" in x:
                continue
            local = caminho_local(x)
            if local and local not in paths:
                paths.append(local)
        if not paths:
            continue
        vistos.add(nome.lower())
        jogos.append({"name": nome, "appid": appid, "paths": paths})
    atuais = {g["name"].lower(): g for g in load_custom_games()}
    novos, iguais, conflitos = [], [], []
    for g in jogos:
        a = atuais.get(g["name"].lower())
        if not a:
            novos.append(g)
        elif str(a.get("appid") or "") == g["appid"] and list(a.get("paths", [])) == g["paths"]:
            iguais.append(g)
        else:
            conflitos.append(g)
    return {"jogos": jogos, "novos": novos, "iguais": iguais, "conflitos": conflitos}


def aplicar_importacao(leitura, substituir=False):
    """Junta a importação aos jogos personalizados. Conflitos só são trocados com substituir=True. Retorna (novos, trocados)."""
    lista = {g["name"].lower(): g for g in load_custom_games()}
    for g in leitura["novos"]:
        lista[g["name"].lower()] = g
    if substituir:
        for g in leitura["conflitos"]:
            lista[g["name"].lower()] = g
    final = sorted(lista.values(), key=lambda g: g["name"].lower())
    if not save_custom_games(final):
        raise OSError(T("Não consegui salvar o arquivo de jogos personalizados (veja savefinder.log)."))
    trocados = len(leitura["conflitos"]) if substituir else 0
    log_info(f"importados {len(leitura['novos'])} jogo(s) novo(s), {trocados} substituído(s)")
    return len(leitura["novos"]), trocados


# --------------------------------------------------------------------------- #
# Pastas do Windows
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=None)
def win_dirs():
    home = Path.home()
    appdata = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
    local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local")
    public = Path(os.environ.get("PUBLIC") or r"C:\Users\Public")
    return {
        "<home>": home,
        "<winAppData>": appdata,
        "<winLocalAppData>": local,
        "<winLocalAppDataLow>": local.parent / "LocalLow",
        "<winDocuments>": home / "Documents",
        "<winPublic>": public,
        "<winProgramData>": Path(os.environ.get("PROGRAMDATA") or r"C:\ProgramData"),
        "<winDir>": Path(os.environ.get("WINDIR") or r"C:\Windows"),
    }


def steam_roots():
    roots = []
    try:
        import winreg  # só existe no Windows

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            roots.append(winreg.QueryValueEx(k, "SteamPath")[0])
    except Exception:
        pass
    roots += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    return [os.path.normpath(r) for r in dict.fromkeys(roots) if os.path.isdir(r)]


def ubisoft_roots():
    """Pasta do Ubisoft Connect (onde ficam os saves em savegames\\<conta>\\<id>)."""
    roots = []
    try:
        import winreg  # só existe no Windows

        for sub in (r"SOFTWARE\WOW6432Node\Ubisoft\Launcher", r"SOFTWARE\Ubisoft\Launcher"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub) as k:
                    roots.append(winreg.QueryValueEx(k, "InstallDir")[0])
            except OSError:
                pass
    except Exception:
        pass
    roots += [r"C:\Program Files (x86)\Ubisoft\Ubisoft Game Launcher",
              r"C:\Program Files\Ubisoft\Ubisoft Game Launcher"]
    return [os.path.normpath(r) for r in dict.fromkeys(roots) if os.path.isdir(r)]


def fixed_drives():
    """Raízes dos discos fixos do Windows (C:, D:...)."""
    try:
        import ctypes

        k32 = ctypes.windll.kernel32
        mask, out = k32.GetLogicalDrives(), []
        for i in range(26):
            if mask & (1 << i) and k32.GetDriveTypeW(f"{chr(65 + i)}:\\") == 3:
                out.append(f"{chr(65 + i)}:\\")
        return out
    except Exception:
        return []


def _norm(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def _registry_installs():
    """[(nome, pasta)] de tudo que está instalado: GOG, Battle.net/Blizzard, EA app, Ubisoft, Steam..."""
    out = []
    try:
        import winreg  # só existe no Windows
    except ImportError:
        return out
    uninstall = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    keys = [
        (winreg.HKEY_LOCAL_MACHINE, uninstall),
        (winreg.HKEY_LOCAL_MACHINE, uninstall.replace("SOFTWARE\\", "SOFTWARE\\WOW6432Node\\")),
        (winreg.HKEY_CURRENT_USER, uninstall),
    ]
    for hive, sub in keys:
        try:
            parent = winreg.OpenKey(hive, sub)
        except OSError:
            continue
        with parent:
            i = 0
            while True:
                try:
                    name = winreg.EnumKey(parent, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(parent, name) as k:
                        loc = str(winreg.QueryValueEx(k, "InstallLocation")[0]).strip().strip('"')
                        disp = str(winreg.QueryValueEx(k, "DisplayName")[0])
                except OSError:
                    continue
                if loc and os.path.isdir(loc):
                    out.append((disp, os.path.normpath(loc)))
    try:  # GOG Galaxy / instaladores da GOG
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\GOG.com\Games") as g:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(g, i)
                except OSError:
                    break
                i += 1
                try:
                    with winreg.OpenKey(g, sub) as k:
                        path = str(winreg.QueryValueEx(k, "path")[0]).strip().strip('"')
                        disp = str(winreg.QueryValueEx(k, "gameName")[0])
                except OSError:
                    continue
                if path and os.path.isdir(path):
                    out.append((disp, os.path.normpath(path)))
    except OSError:
        pass
    return out


def _epic_installs():
    """[(nome, pasta)] dos jogos da Epic Games Store (lê os manifestos do launcher)."""
    out = []
    manifests = Path(os.environ.get("PROGRAMDATA") or r"C:\ProgramData") / "Epic" / "EpicGamesLauncher" / "Data" / "Manifests"
    for f in glob.glob(str(manifests / "*.item")):
        try:
            j = json.loads(Path(f).read_text(encoding="utf-8"))
            loc = j.get("InstallLocation")
            if loc and os.path.isdir(loc):
                out.append((j.get("DisplayName") or j.get("AppName") or os.path.basename(loc), os.path.normpath(loc)))
        except Exception:
            pass
    return out


# --------------------------------------------------------------------------- #
# Loja / launcher de um caminho (coluna "Loja")
# --------------------------------------------------------------------------- #
# (trecho do caminho em minúsculas, loja). A primeira regra que casar vale. Só vale o que o caminho PROVA:
# um save em Documentos\\Meus Jogos\\X pode ser de qualquer loja, então fica sem loja ("").
# Pastas de EMULADORES de Steam/crack: não são loja. Valem antes de qualquer outra regra.
_EMULADORES = ("\\gse saves\\", "\\goldberg steamemu saves\\", "\\goldberg\\", "\\smartsteamemu\\", "\\ali213\\",
               "\\public\\documents\\steam\\", "\\documents\\onlinefix\\", "\\appdata\\roaming\\empress\\")
LOJA_EMULADOR = "Emulador"
LOJA_ID_DE_FORA = LOJA_EMULADOR
LOJA_SEM_REGISTRO = LOJA_EMULADOR
_REGRAS_LOJA = (
    ("\\steamapps\\", "Steam"), ("\\steam\\userdata\\", "Steam"), ("\\valve\\steam", "Steam"),
    ("\\epic games\\", "Epic Games"), ("\\epicgameslauncher\\", "Epic Games"),
    ("\\gog.com\\", "GOG"), ("\\gog games\\", "GOG"), ("\\gog galaxy\\", "GOG"),
    ("\\xboxgames\\", "Xbox / Microsoft Store"), ("_8wekyb3d8bbwe", "Xbox / Microsoft Store"),
    ("\\systemappdata\\wgs", "Xbox / Microsoft Store"),
    ("\\ubisoft game launcher\\", "Ubisoft Connect"), ("\\ubisoft\\", "Ubisoft Connect"),
    ("\\ea games\\", "EA"), ("\\origin games\\", "EA"), ("\\electronic arts\\", "EA"), ("\\ea desktop\\", "EA"),
    ("\\battle.net\\", "Battle.net"),
    ("\\amazon games\\", "Amazon Games"),
    ("\\itch\\apps\\", "itch.io"),
    ("\\heroic\\", "Heroic"),
)
_CACHE_LOJA = {}
_RE_STEAMID64 = re.compile(r"(?<!\d)7656119\d{10}(?!\d)")


def _cache_loja(chave, calcular):
    """Guarda por 60 s o que custa ler do disco (manifestos da Steam/Epic, contas), para a tabela não ficar lenta."""
    t, val = _CACHE_LOJA.get(chave, (0.0, None))
    if val is None or time.time() - t > 60:
        try:
            val = calcular()
        except Exception:  # noqa: BLE001
            val = val if val is not None else set()
        _CACHE_LOJA[chave] = (time.time(), val)
    return val


def _norm_loja(p):
    return os.path.normpath(str(p).replace("/", "\\")).lower().replace("/", "\\")


def _pastas_epic():
    """Pastas de jogos instalados pela Epic (lê os manifestos do launcher)."""
    return _cache_loja("epic_dirs", lambda: {_norm_loja(p) for _, p in _epic_installs()})


def _nomes_epic():
    return _cache_loja("epic_nomes", lambda: {_norm(n) for n, _ in _epic_installs()} - {""})


def _apps_jogados_vdf(txt):
    """AppIDs com "LastPlayed" > 0 dentro do bloco "apps" de um localconfig.vdf (lê blocos { } aninhados)."""
    ids, pilha, chave = set(), [], None
    for linha in txt.splitlines():
        t = linha.strip()
        if t == "{":
            pilha.append((chave or "").lower())
            chave = None
        elif t == "}":
            if pilha:
                pilha.pop()
            chave = None
        else:
            m = re.match(r'^"([^"]*)"\s*(?:"([^"]*)")?\s*$', t)
            if not m:
                continue
            if m.group(2) is None:
                chave = m.group(1)
            elif m.group(1).lower() == "lastplayed" and m.group(2).isdigit() and int(m.group(2)) > 0:
                if len(pilha) >= 2 and pilha[-2] == "apps" and pilha[-1].isdigit():
                    ids.add(pilha[-1])
    return ids


def _steam_appids_conhecidos():
    """
    AppIDs que a Steam deste PC conhece de verdade: jogos instalados (appmanifest_<id>.acf), pastas
    userdata\\<conta>\\<appid> (a Steam as cria quando o jogo roda por ela) e jogos com "LastPlayed" no
    localconfig.vdf de alguma conta.
    """
    def ler():
        ids = set()
        for lib in steam_libraries(steam_roots()):
            for f in glob.glob(os.path.join(lib, "steamapps", "appmanifest_*.acf")):
                m = re.search(r"appmanifest_(\d+)\.acf$", f)
                if m:
                    ids.add(m.group(1))
        for raiz in steam_roots():
            ud = os.path.join(raiz, "userdata")
            try:
                contas = [d for d in os.listdir(ud) if d.isdigit() and d != "0"]
            except OSError:
                continue
            for c in contas:
                try:
                    ids.update(d for d in os.listdir(os.path.join(ud, c)) if d.isdigit() and d not in ("0", "7", "760"))
                except OSError:
                    pass
                try:
                    with open(os.path.join(ud, c, "config", "localconfig.vdf"), encoding="utf-8", errors="ignore") as f:
                        txt = f.read()
                    ids.update(_apps_jogados_vdf(txt))
                except OSError:
                    pass
        return ids
    return _cache_loja("steam_appids", ler)


def _steam_ids_conta():
    """IDs das contas Steam deste PC, nas duas formas (32 bits, como em userdata\\<id>, e 64 bits)."""
    def ler():
        ids = set()
        for c in contas_locais():
            if c.get("loja") == "steam":
                ids.update(x for x in (c.get("id"), c.get("id64")) if x)
        return ids
    return _cache_loja("steam_contas", ler)


def _prova_steam_na_pasta(caminho, contas, limite=400):
    """Dentro da pasta de save há prova de Steam? (steam_autocloud.vdf, ou uma pasta/arquivo com o ID de uma conta daqui)."""
    if not caminho or str(caminho).upper().startswith("HKEY_") or not os.path.isdir(lp(caminho)):
        return False
    visto, fila = 0, [(lp(caminho), 0)]
    while fila:
        pasta, nivel = fila.pop(0)
        try:
            with os.scandir(pasta) as it:
                for e in it:
                    visto += 1
                    if visto > limite:
                        return False
                    nome = e.name.lower()
                    if nome == "steam_autocloud.vdf" or (contas and nome in contas):
                        return True
                    if nivel < 3 and e.is_dir(follow_symlinks=False):
                        fila.append((e.path, nivel + 1))
        except OSError:
            pass
    return False


def loja_do_caminho(caminho, pasta_jogo="", appid="", nome=""):
    """
    Loja/launcher de um save ("Steam", "Epic Games", "GOG", ...) ou "" quando não há prova. Só afirma com prova:
    (1) pasta de emulador conhecida -> "Emulador (não oficial)"; (2) o caminho mostra a loja (steamapps,
    Steam\\userdata, Ubisoft Game Launcher...); (3) o caminho traz o ID de uma conta Steam DESTE PC;
    (4) dentro da pasta do save há steam_autocloud.vdf ou o ID de uma conta daqui; (5) a Steam deste PC conhece o
    AppID (instalado, userdata ou LastPlayed); (6) o jogo está instalado na Epic.
    Um ID Steam (7656119...) que não é de nenhuma conta daqui, sem outra prova, vira "ID Steam de fora"
    (típico de emulador). Jogo com AppID da Steam que a Steam deste PC nunca registrou: "Sem registro na Steam". "Documentos\\Meus Jogos" sozinho não prova nada.
    """
    contas = _steam_ids_conta()
    de_fora = False
    for p in (caminho, pasta_jogo):
        if not p:
            continue
        n = _norm_loja(p)
        low = "\\" + n.strip("\\") + "\\"
        if any(t in low for t in _EMULADORES):
            return LOJA_EMULADOR
        for trecho, loja in _REGRAS_LOJA:
            if trecho in low:
                return loja
        if not str(p).upper().startswith("HKEY_") and any(n == d or n.startswith(d + "\\") for d in _pastas_epic() if d):
            return "Epic Games"
        segs = set(low.strip("\\").split("\\"))
        if contas and segs & contas:
            return "Steam"
        if _RE_STEAMID64.search(low):
            de_fora = True
    if _prova_steam_na_pasta(caminho, contas):
        return "Steam"
    a = str(appid or "").strip()
    if a.isdigit() and a in _steam_appids_conhecidos():
        return "Steam"
    if nome and _norm(nome) in _nomes_epic():
        return "Epic Games"
    if de_fora:
        return LOJA_ID_DE_FORA
    # Jogo da Steam (tem AppID), a Steam existe neste PC e não tem NENHUM registro dele: fato útil, não um palpite de loja.
    if a.isdigit() and contas and steam_roots():
        return LOJA_SEM_REGISTRO
    return ""


def store_context():
    """
    Descobre onde as lojas/launchers instalam jogos: Steam, Epic, GOG, EA, Ubisoft, Battle.net
    (Blizzard), Xbox, Amazon, Rockstar, itch, Heroic e pastas comuns em cada disco.
    """
    steam = steam_roots()
    ubi = ubisoft_roots()
    installs = list(dict.fromkeys(_registry_installs() + _epic_installs()))
    dirs = [os.path.join(lib, "steamapps", "common") for lib in steam_libraries(steam)]
    dirs += [os.path.join(r, "games") for r in ubi]
    program_files = {os.environ.get("ProgramFiles", r"C:\Program Files"),
                     os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")}
    for pf in program_files:
        dirs.append(pf)  # Battle.net/Blizzard e instaladores comuns criam a pasta do jogo aqui
        dirs += [os.path.join(pf, n) for n in ("Epic Games", "EA Games", "Origin Games", "Electronic Arts",
                                                "Rockstar Games", os.path.join("GOG Galaxy", "Games"))]
    dirs += [r"C:\GOG Games", r"C:\XboxGames", r"C:\Amazon Games\Library",
             os.path.join(str(Path.home()), "Games", "Heroic"),
             os.path.join(os.environ.get("APPDATA", ""), "itch", "apps")]
    for drive in fixed_drives():
        dirs += [drive + n for n in ("Games", "Epic Games", "GOG Games", "XboxGames", "Amazon Games\\Library")]
    dirs += [os.path.dirname(path) for _, path in installs]  # onde você escolheu instalar (ex.: D:\Epic)
    dirs = [os.path.normpath(d) for d in dict.fromkeys(dirs) if d and os.path.isdir(d)]

    children = {}
    for d in dirs:
        try:
            children[d] = {n.lower(): n for n in os.listdir(d)}
        except OSError:
            pass
    by_name = {}
    for name, path in installs:
        for key in (_norm(name), _norm(os.path.basename(path))):
            by_name.setdefault(key, []).append(path)
    return {
        "launchers": list(dict.fromkeys(steam + ubi)),               # Steam / Ubisoft Connect
        "roots": list(dict.fromkeys(steam + ubi + list(children))),  # <root>
        "dirs": list(children),                                       # pastas que contêm pastas de jogos
        "children": children,
        "by_name": by_name,
    }


def base_candidates(entry, ctx):
    """Possíveis pastas de instalação (<base>) de um jogo, em qualquer loja."""
    games = entry["install"] or [entry["name"]]
    out = []
    for d in ctx["dirs"]:
        for g in games:
            real = ctx["children"][d].get(g.lower())
            if real:
                out.append(os.path.join(d, real))
    for key in {_norm(x) for x in games + [entry["name"]]}:
        out += ctx["by_name"].get(key, [])
    return list(dict.fromkeys(out))


def steam_libraries(roots):
    libs = list(roots)
    for r in roots:
        vdf = os.path.join(r, "steamapps", "libraryfolders.vdf")
        try:
            with open(vdf, encoding="utf-8", errors="ignore") as f:
                txt = f.read()
            libs += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', txt)]
        except OSError:
            pass
    return list(dict.fromkeys(os.path.normpath(p) for p in libs))


# --------------------------------------------------------------------------- #
# Manifesto do Ludusavi
# --------------------------------------------------------------------------- #
def build_index(text):
    import yaml

    loader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
    data = yaml.load(text, Loader=loader)

    def salvavel(meta):
        meta = meta or {}
        tags = meta.get("tags")
        if tags and "save" not in tags:
            return False
        when = meta.get("when")
        return not (when and not any(("os" not in w) or w["os"] == "windows" for w in when))

    index = []
    for name, g in data.items():
        if not isinstance(g, dict):
            continue
        files = [pat for pat, meta in (g.get("files") or {}).items() if salvavel(meta)]
        regs = [key for key, meta in (g.get("registry") or {}).items() if salvavel(meta)]
        if not files and not regs:
            continue
        index.append(
            {
                "name": name,
                "steam_id": (g.get("steam") or {}).get("id"),
                "install": list((g.get("installDir") or {}).keys()),
                "files": files,
                "registry": regs,
            }
        )
    return index


def _read_meta():
    try:
        return json.loads(META_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _marcar_verificado():
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        CHECK_FILE.write_text(json.dumps({"checked": time.time()}), encoding="utf-8")
    except OSError:
        pass


def _ultima_verificacao():
    try:
        return json.loads(CHECK_FILE.read_text(encoding="utf-8")).get("checked", 0)
    except Exception:
        return 0


def update_manifest():
    """
    Verifica se existe uma versão nova do manifesto do Ludusavi e, se existir, baixa e atualiza
    sozinho. A verificação é leve: o servidor responde "304 não mudou" sem reenviar o arquivo.
    Retorna um dict: estado ("atualizado" | "em_dia" | "erro"), total, antes, erro.
    """
    src = manifest_source()
    have = src["jogos"]
    meta = src["meta"] if have else {}  # versão (ETag) do manifesto em uso, baixado ou embutido
    headers = {"User-Agent": "savefinder"}
    if meta.get("etag"):
        headers["If-None-Match"] = meta["etag"]
    if meta.get("last_modified"):
        headers["If-Modified-Since"] = meta["last_modified"]
    res = {"estado": "erro", "total": len(have), "antes": len(have), "erro": ""}
    try:
        req = urllib.request.Request(MANIFEST_URL, headers=headers)
        with urllib.request.urlopen(req, timeout=60) as r:
            etag = r.headers.get("ETag") or ""
            last_modified = r.headers.get("Last-Modified") or ""
            text = r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 304:  # nada mudou desde o último download
            _marcar_verificado()
            res["estado"] = "em_dia"
        else:
            res["erro"] = T('o servidor respondeu HTTP {0}', e.code)
        log_info(f"manifesto: {res['estado']} {res['erro']}")
        return res
    except Exception as e:
        res["erro"] = T('sem conexão ou servidor indisponível ({0})', e)
        log_error("manifesto: " + res["erro"])
        return res
    try:
        index = build_index(text)
        if not index:
            raise ValueError(T("o manifesto veio vazio"))
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        # grava em arquivo temporário e só então troca: se algo falhar, o manifesto anterior continua intacto
        tmp_c, tmp_m = CACHE_FILE.with_suffix(".tmp"), META_FILE.with_suffix(".tmp")
        tmp_c.write_text(json.dumps(index), encoding="utf-8")
        tmp_m.write_text(
            json.dumps({"etag": etag, "last_modified": last_modified, "updated": time.time(),
                        "index_version": INDEX_VERSION}),
            encoding="utf-8",
        )
        os.replace(tmp_c, CACHE_FILE)
        os.replace(tmp_m, META_FILE)
        _marcar_verificado()
    except Exception as e:
        res["erro"] = T('não consegui processar o manifesto ({0}); a base atual foi mantida', e)
        log_error("manifesto: " + res["erro"], exc=True)
        return res
    res.update(estado="atualizado", total=len(index))
    log_info(f"manifesto atualizado: {len(index)} jogos")
    return res


def gerar_manifesto_embutido(destino=None):
    """
    Gera o arquivo do manifesto embutido (para ser incluído na compilação). Precisa de internet e pyyaml.
    Se não houver internet mas existir um manifesto já baixado, usa ele. Retorna (caminho, total de jogos, origem).
    """
    destino = Path(destino or (Path(app_root()) / EMBEDDED_NAME))
    games, meta, origem = [], {}, ""
    try:
        req = urllib.request.Request(MANIFEST_URL, headers={"User-Agent": "savefinder"})
        with urllib.request.urlopen(req, timeout=120) as r:
            etag = r.headers.get("ETag") or ""
            last_modified = r.headers.get("Last-Modified") or ""
            games = build_index(r.read().decode("utf-8"))
        meta = {"etag": etag, "last_modified": last_modified}
        origem = T("baixado agora do repositório do Ludusavi")
    except Exception as e:
        log(T('não consegui baixar o manifesto ({0}); tentando usar o que já está baixado', e))
        dl, dmeta = _downloaded()
        if dl:
            games, meta, origem = dl, {"etag": dmeta.get("etag", ""), "last_modified": dmeta.get("last_modified", "")}, T("cópia do manifesto já baixado")
    if not games:
        raise RuntimeError(T("sem internet e sem manifesto baixado: nada para embutir"))
    data = dict(meta, index_version=INDEX_VERSION, generated=time.time(), total=len(games), games=games)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    os.replace(tmp, destino)
    return str(destino), len(games), origem


def load_index(force=False):
    """Manifesto + jogos personalizados. Confere se há versão nova a cada 7 dias (ou se force=True)."""
    fresh = False
    if _cached_manifest() and not force:
        fresh = time.time() - _ultima_verificacao() < CACHE_MAX_AGE
    if not fresh:
        log(T("verificando o manifesto do Ludusavi..."))
        res = update_manifest()
        if res["estado"] == "erro":
            log(T('manifesto indisponível: {0}', res['erro']))
    return cached_index()


def match_entries(index, query):
    q = query.strip()
    if q.isdigit():
        return [e for e in index if str(e["steam_id"]) == q]
    ql = q.lower()
    exact = [e for e in index if e["name"].lower() == ql]
    return exact or [e for e in index if ql in e["name"].lower()]


def expand(pattern, entry, ctx, bases):
    """Troca os placeholders do Ludusavi por caminhos reais do Windows."""
    for key, val in win_dirs().items():
        pattern = pattern.replace(key, str(val))
    pattern = pattern.replace("<storeUserId>", "*")
    pattern = pattern.replace("<osUserName>", os.environ.get("USERNAME", "*"))
    pattern = pattern.replace("<storeGameId>", str(entry.get("steam_id") or "*"))
    games = entry["install"] or [entry["name"]]
    out = [pattern]
    if "<root>" in pattern:
        out = [p.replace("<root>", r) for p in out for r in ctx["roots"]]
    if "<base>" in pattern:
        out = [p.replace("<base>", b) for p in out for b in bases]
    if "<game>" in pattern:
        out = [p.replace("<game>", g) for p in out for g in games]
    return out


def by_manifest(query, update=False, detalhado=False):
    """
    Caminhos (e chaves de registro) que existem neste PC para o jogo, segundo o manifesto e os jogos
    personalizados. Retorna (caminhos, entradas); com detalhado=True, ([(caminho, origem)], entradas).
    """
    index = load_index(update)
    entries = match_entries(index, query)
    ctx = store_context()
    found = {}
    for e in entries:
        origem = "Personalizado" if e.get("custom") else "Manifesto"
        bases = base_candidates(e, ctx)
        for pattern in e["files"]:
            for cand in expand(pattern, e, ctx, bases):
                for p in glob.glob(cand):
                    found.setdefault(os.path.normpath(p), origem)
        for key in e.get("registry", []):
            k = key.replace("/", "\\")
            if reg_info(k) is not None:
                found.setdefault(k, origem)
    paths = sorted(found)
    return ([(p, found[p]) for p in paths] if detalhado else paths), entries


# --------------------------------------------------------------------------- #
# Registro do Windows (alguns jogos guardam o save lá)
# --------------------------------------------------------------------------- #
def is_reg(path):
    return str(path).upper().startswith("HKEY_")


def _reg_parts(key):
    hive, _, sub = key.replace("/", "\\").strip("\\").partition("\\")
    return hive.upper(), sub


def reg_info(key):
    """Data da última alteração da chave (timestamp) ou None se ela não existe (ou fora do Windows)."""
    try:
        import winreg
    except ImportError:
        return None
    hive, sub = _reg_parts(key)
    h = getattr(winreg, hive, None)
    if h is None:
        return None
    try:
        with winreg.OpenKey(h, sub) as k:
            return winreg.QueryInfoKey(k)[2] / 1e7 - 11644473600
    except OSError:
        return None


def _reg_cmd(args):
    r = subprocess.run(["reg"] + args, capture_output=True, text=True, creationflags=NO_WINDOW)
    if r.returncode != 0:
        raise OSError((r.stderr or r.stdout or T("o comando reg falhou")).strip())


def reg_export(key, destino):
    _reg_cmd(["export", key, destino, "/y"])


def reg_import(arquivo):
    _reg_cmd(["import", arquivo])


# --------------------------------------------------------------------------- #
# Sugestões de jogos (base online da Steam + nomes do manifesto) e AppID
# --------------------------------------------------------------------------- #
STEAM_SEARCH = "https://store.steampowered.com/api/storesearch/?term={}&l=english&cc=US"


def _read_index_file(path):
    """Lê um arquivo de índice (lista de jogos). Vazio se não existir ou estiver corrompido."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return []
    return data if isinstance(data, list) else []


def caminho_icone():
    """Caminho do icone.ico (dentro do .exe ou ao lado do programa); '' se não existir."""
    pastas = [getattr(sys, "_MEIPASS", None), app_root(), os.path.dirname(os.path.abspath(__file__))]
    for p in pastas:
        if p and os.path.isfile(os.path.join(p, ICONE_NOME)):
            return os.path.join(p, ICONE_NOME)
    return ""


def _embedded_candidates():
    pastas = []
    if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        pastas.append(Path(sys._MEIPASS))  # dentro do .exe (onedir: pasta _internal)
    pastas.append(Path(app_root()))
    pastas.append(Path(os.path.dirname(os.path.abspath(__file__))))
    vistos, out = set(), []
    for p in pastas:
        f = p / EMBEDDED_NAME
        if str(f) not in vistos:
            vistos.add(str(f))
            out.append(f)
    return out


_EMB = {"loaded": False, "games": [], "meta": {}, "path": None}


def _embedded():
    """Manifesto embutido: (jogos, metadados). Lido uma vez; nunca é alterado pelo programa."""
    if not _EMB["loaded"]:
        _EMB["loaded"] = True
        for f in _embedded_candidates():
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                games = data.get("games") if isinstance(data, dict) else None
                if isinstance(games, list) and games and data.get("index_version") == INDEX_VERSION:
                    meta = {k: v for k, v in data.items() if k != "games"}
                    _EMB.update(games=games, meta=meta, path=str(f))
                    break
            except Exception:
                continue
    return _EMB["games"], _EMB["meta"]


def _http_date(txt):
    """Cabeçalho Last-Modified -> timestamp (ou 0)."""
    try:
        return parsedate_to_datetime(txt).timestamp() if txt else 0
    except Exception:
        return 0


def _downloaded():
    """Manifesto baixado (cache): (jogos, metadados). Vazio se não existe, está corrompido ou é de formato antigo."""
    games = _read_index_file(CACHE_FILE)
    meta = _read_meta() if games else {}
    if games and meta.get("index_version") != INDEX_VERSION:
        return [], {}
    return games, meta


def _download_stamp(meta):
    """Data do manifesto baixado, para comparar com o embutido."""
    return _http_date(meta.get("last_modified")) or meta.get("updated") or 0


def manifest_source():
    """
    Escolhe qual manifesto usar: o mais novo entre o baixado e o embutido.
    Se o baixado faltar/estiver corrompido, usa o embutido; se não houver nenhum, a lista fica vazia.
    Retorna dict: fonte ("baixado" | "embutido" | "nenhum"), jogos, meta, data (timestamp), texto.
    """
    dl, dmeta = _downloaded()
    em, emeta = _embedded()
    emb_stamp = _http_date(emeta.get("last_modified")) or emeta.get("generated") or 0
    if dl and (not em or _download_stamp(dmeta) >= emb_stamp):
        data = dmeta.get("updated") or _download_stamp(dmeta)
        return {"fonte": "baixado", "jogos": dl, "meta": dmeta, "data": data,
                "texto": T('baixado em {0:%d/%m/%Y}', datetime.fromtimestamp(data)) if data else T("baixado")}
    if em:
        return {"fonte": "embutido", "jogos": em, "meta": emeta, "data": emb_stamp,
                "texto": T('embutido, de {0:%d/%m/%Y}', datetime.fromtimestamp(emb_stamp)) if emb_stamp else T("embutido")}
    return {"fonte": "nenhum", "jogos": [], "meta": {}, "data": 0, "texto": T("nenhum manifesto disponível")}


def _cached_manifest():
    """Índice do manifesto em uso, SEM baixar nada (baixado ou embutido; vazio se não houver nenhum)."""
    return manifest_source()["jogos"]


def cached_index():
    """Jogos personalizados + manifesto (sem baixar nada)."""
    return custom_entries() + _cached_manifest()


def local_suggest(index, term, limit=8):
    """Sugestões offline a partir dos nomes do manifesto: [(nome, appid)]."""
    t = term.lower().strip()
    if len(t) < 2:
        return []
    starts, contains = [], []
    for e in index:
        n = e["name"].lower()
        if n.startswith(t):
            starts.append(e)
        elif t in n:
            contains.append(e)
    return [(e["name"], e["steam_id"]) for e in (starts + contains)[:limit]]  # appid pode ser None (jogo fora da Steam)


def steam_suggest(term, limit=8):
    """Sugestões online (busca pública da loja Steam): [(nome, appid)]. Máx. ~10 resultados."""
    url = STEAM_SEARCH.format(urllib.parse.quote(term.strip()))
    req = urllib.request.Request(url, headers={"User-Agent": "savefinder"})
    with urllib.request.urlopen(req, timeout=8) as r:
        data = json.loads(r.read().decode("utf-8"))
    out = []
    for it in data.get("items", []):
        if it.get("id") and it.get("name") and it.get("type", "app") == "app":
            out.append((it["name"], it["id"]))
    return out[:limit]


def resolve_appid_online(name):
    """Descobre o AppID público pelo nome. Só devolve se o resultado for inequívoco."""
    try:
        items = steam_suggest(name, 10)
    except Exception as e:
        log(T('busca online indisponível ({0})', e))
        return None
    exact = [i for i in items if i[0].lower() == name.strip().lower()]
    if len(exact) == 1:
        return exact[0]
    if len(items) == 1:
        return items[0]
    return None


# --------------------------------------------------------------------------- #
# Varredura por identificadores (AppID / nome)
# --------------------------------------------------------------------------- #
# Extensões e pastas que quase nunca guardam progresso de jogo (atalhos, logs, caches, apps de terceiros)
NOISE_EXT = {".lnk", ".url", ".exe", ".dll", ".log", ".tmp", ".etl", ".ico", ".png", ".jpg", ".jpeg"}
NOISE_SEGMENTS = {
    "nvidia corporation", "nvidia", "temp", "tmp", "cache", "caches", "code cache", "gpucache",
    "crashdumps", "crashes", "webcache", "inetcache", "appcache", "depotcache", "htmlcache",
    "logs", "$recycle.bin", "chrome", "mozilla", "discord", "jetbrains", "librarycache",
}
NOISE_PREFIXES = ("microsoft\\windows", "microsoft\\edge", "microsoft\\office")


def tem_arquivos(pasta):
    """True se há pelo menos um arquivo (de qualquer tamanho) dentro da pasta ou de suas subpastas."""
    ilegivel = []
    for _, _, arquivos in os.walk(lp(pasta), onerror=ilegivel.append):
        if arquivos:
            return True
    return bool(ilegivel)  # não deu para ler alguma pasta: na dúvida, considera que há conteúdo


def pasta_vazia_improvavel(path, origem=""):
    """
    True só para pasta SEM nenhum arquivo dentro (vazia, ou só com subpastas vazias): quase nunca é um save.
    Pasta que tem arquivo, mesmo de 0 B (ex.: um .txt vazio), continua visível, porque pode ser necessária
    para um backup completo. Não vale para chaves do registro nem para jogos personalizados.
    """
    if origem == "Personalizado" or is_reg(path) or not os.path.isdir(lp(path)):
        return False
    return not tem_arquivos(path)


vazia_improvavel = pasta_vazia_improvavel  # nome usado pela linha de comando


def _is_noise_dir(rel):
    """rel = caminho da pasta relativo à raiz da varredura."""
    low = rel.lower().replace("/", "\\")
    return low.split("\\")[-1] in NOISE_SEGMENTS or any(
        low == p or low.startswith(p + "\\") for p in NOISE_PREFIXES
    )


def _is_noise_file(name):
    return os.path.splitext(name.lower())[1] in NOISE_EXT


def path_has_noise(path):
    """Versão para caminhos absolutos (usada nos resultados do PowerShell)."""
    parts = path.lower().replace("/", "\\").split("\\")
    return _is_noise_file(parts[-1]) or any(x in NOISE_SEGMENTS for x in parts[:-1])


def _prune(dirnames, dirpath, root):
    """Remove da varredura as pastas improváveis (também deixa a busca mais rápida)."""
    rel = os.path.relpath(dirpath, root)
    base = "" if rel == "." else rel
    dirnames[:] = [d for d in dirnames if not _is_noise_dir(os.path.join(base, d) if base else d)]


def path_info(path, limit=20000):
    """(data de modificação mais recente, tamanho total em bytes, aproximado?) de um arquivo, pasta ou chave."""
    if is_reg(path):
        return reg_info(path), 0, False
    real = lp(path)
    try:
        st = os.stat(real)
    except OSError:
        return None, 0, False
    if not os.path.isdir(real):
        return st.st_mtime, st.st_size, False
    newest, total, count = st.st_mtime, 0, 0
    for dirpath, _, files in os.walk(real):
        for f in files:
            try:
                s = os.stat(os.path.join(dirpath, f))
            except OSError:
                continue
            newest, total, count = max(newest, s.st_mtime), total + s.st_size, count + 1
            if count >= limit:
                return newest, total, True  # pasta enorme: o tamanho é aproximado
    return newest, total, False


def latest_mtime(path, limit=3000):
    """Data de modificação mais recente: do arquivo, da chave, ou do arquivo mais novo dentro da pasta."""
    return path_info(path, limit)[0]


def fmt_size(n, aprox=False):
    n = float(n or 0)
    for unidade in ("B", "KB", "MB", "GB"):
        if n < 1024 or unidade == "GB":
            txt = f"{n:.0f} {unidade}" if unidade == "B" else f"{n:.1f} {unidade}"
            return ("≥ " if aprox else "") + txt
        n /= 1024


def fmt_mtime(ts):
    return datetime.fromtimestamp(ts).strftime("%d/%m/%Y %H:%M:%S") if ts else ""


def scan_roots(extra_dirs=()):
    d = win_dirs()
    home = d["<home>"]
    roots = [
        d["<winAppData>"],
        d["<winLocalAppData>"],
        d["<winLocalAppDataLow>"],
        d["<winDocuments>"],
        d["<winPublic>"] / "Documents",
        home / "Saved Games",
    ]
    onedrive = os.environ.get("OneDrive")
    if onedrive:
        roots.append(Path(onedrive) / "Documents")
    for r in steam_roots():  # userdata do Steam (versão oficial)
        roots.append(Path(r) / "userdata")
    roots += [Path(p) for p in extra_dirs]
    return [str(r) for r in dict.fromkeys(roots) if os.path.isdir(r)]


def by_scan(appid, names, extra_dirs=(), filtrar=True, cancelar=None):
    found = []
    names_l = [n.lower() for n in names if n]
    for root in scan_roots(extra_dirs):
        base_depth = root.rstrip("\\/").count(os.sep)
        for dirpath, dirnames, filenames in os.walk(root):
            _checar(cancelar)
            if filtrar:
                _prune(dirnames, dirpath, root)
            if dirpath.count(os.sep) - base_depth >= SCAN_MAX_DEPTH:
                dirnames[:] = []
            if filtrar:
                filenames = [f for f in filenames if not _is_noise_file(f)]
            for n in dirnames + filenames:
                low = n.lower()
                stem = os.path.splitext(low)[0]
                if (appid and appid in (low, stem)) or any(x in low for x in names_l):
                    found.append(os.path.join(dirpath, n))
    return sorted(set(found))


# --------------------------------------------------------------------------- #
# Verificação geral: todos os jogos do manifesto que já têm save neste PC
# --------------------------------------------------------------------------- #
def appid_dirs(ids, extra_dirs=(), filtrar=True, cancelar=None):
    """Pastas com nome numérico que correspondem a AppIDs conhecidos (instalações não oficiais)."""
    d = win_dirs()
    emu = [d["<winAppData>"] / "GSE Saves", d["<winAppData>"] / "Goldberg SteamEmu Saves",
           d["<winPublic>"] / "Documents" / "Steam"]
    found = set()

    def walk(root, depth, min_len):
        root = str(root)
        if not os.path.isdir(root):
            return
        base = root.rstrip("\\/").count(os.sep)
        for dirpath, dirnames, _ in os.walk(root):
            _checar(cancelar)
            if filtrar:
                _prune(dirnames, dirpath, root)
            if dirpath.count(os.sep) - base >= depth:
                dirnames[:] = []
            for n in dirnames:
                if n.isdigit() and len(n) >= min_len and int(n) in ids:
                    found.add((int(n), os.path.join(dirpath, n)))

    for r in emu:  # pastas típicas de emuladores: aceita qualquer tamanho de AppID
        walk(r, 3, 1)
    for r in scan_roots(extra_dirs):  # demais locais: só AppIDs com 5+ dígitos (evita falsos positivos)
        walk(r, 5, 5)
    return found


def scan_all(progress=None, extra_dirs=(), update=False, filtrar=True, cancelar=None):
    """Retorna [(jogo, appid, caminho, origem)] de todos os jogos encontrados no PC."""
    index = load_index(update)
    ctx = store_context()
    rows, seen = [], set()
    total = len(index)
    for i, e in enumerate(index):
        if i % 250 == 0:
            _checar(cancelar)
            if progress:
                progress(i, total)
        origem = "Personalizado" if e.get("custom") else "Manifesto"
        bases = base_candidates(e, ctx)
        for pattern in e["files"]:
            for cand in expand(pattern, e, ctx, bases):
                for p in glob.glob(cand):
                    key = (e["name"], os.path.normpath(p))
                    if key not in seen:
                        seen.add(key)
                        rows.append((e["name"], e["steam_id"], key[1], origem))
        for reg in e.get("registry", []):
            k = reg.replace("/", "\\")
            if (e["name"], k) not in seen and reg_info(k) is not None:
                seen.add((e["name"], k))
                rows.append((e["name"], e["steam_id"], k, origem))
    if progress:
        progress(total, total)
    log(T("procurando instalações não oficiais (por AppID)..."))
    ids = {}
    for e in index:
        try:
            ids[int(e["steam_id"])] = e["name"]
        except (TypeError, ValueError):
            pass
    known = {path for _, _, path, _ in rows}
    for appid, path in sorted(appid_dirs(ids, extra_dirs, filtrar, cancelar)):
        path = os.path.normpath(path)
        if path not in known:
            rows.append((ids[appid], appid, path, "Varredura"))
    log_info(f"verificação geral: {len(rows)} caminho(s)")
    return sorted(rows, key=lambda r: (r[0].lower(), r[2].lower()))


# --------------------------------------------------------------------------- #
# PowerShell direto pelo AppID
# --------------------------------------------------------------------------- #
def by_powershell(appid, extra_dirs=(), deep=False, cancelar=None):
    if not (appid and appid.isdigit()):
        log(T("o modo powershell precisa do AppID numérico"))
        return []
    if deep:
        paths = "(Get-PSDrive -PSProvider FileSystem).Root"
    else:
        paths = ",".join("'" + p.replace("'", "''") + "'" for p in scan_roots(extra_dirs))
        if not paths:
            return []
    cmd = (
        f"Get-ChildItem -Path {paths} -Recurse -Force -Filter '{appid}' "
        "-ErrorAction SilentlyContinue | ForEach-Object { $_.FullName }"
    )
    try:
        proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, creationflags=NO_WINDOW,
        )
    except FileNotFoundError:
        log(T("PowerShell não encontrado neste sistema"))
        return []
    while True:
        try:
            out, _ = proc.communicate(timeout=0.5)
            break
        except subprocess.TimeoutExpired:
            if cancelar and cancelar():  # o usuário cancelou: encerra o PowerShell
                proc.kill()
                proc.communicate()
                raise Cancelado()
    return sorted({line.strip() for line in out.splitlines() if line.strip()})


# --------------------------------------------------------------------------- #
# --------------------------------------------------------------------------- #
# Backup e restauração (pasta "Meus Saves")
# --------------------------------------------------------------------------- #
BACKUP_DIR_NAME = "Meus Saves"
BACKUP_META = "backups.json"
RE_PASTA = re.compile(r"^(?P<nome>.*) \((?P<stamp>\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2})(?:_\d+)?\)(?P<ext>\.[^.]*)?$")


def backup_base():
    """Pasta dos backups: a escolhida nas configurações ou "Meus Saves" ao lado do programa."""
    escolhida = str(load_settings().get("pasta_backups") or "").strip()
    return escolhida or os.path.join(app_root(), BACKUP_DIR_NAME)


def _safe_name(text):
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", str(text)).strip().rstrip(".")
    return text or "Sem nome"


def _rel_to(path, prefix):
    """Caminho relativo de path dentro de prefix ('' se for o próprio prefix; None se estiver fora)."""
    pf = os.path.normcase(os.path.normpath(prefix)).rstrip("\\/")
    pn = os.path.normcase(os.path.normpath(path))
    if pn == pf:
        return ""
    if pn.startswith(pf + os.sep):
        return os.path.normpath(path)[len(pf) + 1:]
    return None


def _sem_aninhados(items):
    """Remove caminhos que já estão dentro de outro caminho do mesmo jogo (evita cópia duplicada)."""
    norm = [(j, a, os.path.normpath(p)) for j, a, p in items if p]
    keep = []
    for j, a, p in norm:
        dentro = any((j2, a2) == (j, a) and q != p and _rel_to(p, q) for j2, a2, q in norm)
        if not dentro and (j, a, p) not in keep:
            keep.append((j, a, p))
    return keep


def find_entry(index, jogo="", appid=""):
    """Acha o jogo no manifesto pelo AppID ou pelo nome exato."""
    appid = str(appid or "").strip()
    if appid.isdigit():
        for e in index:
            if str(e["steam_id"]) == appid:
                return e
    nome = (jogo or "").strip().lower()
    if nome and nome != "—":
        for e in index:
            if e["name"].lower() == nome:
                return e
    return None


def to_template(path, entry, ctx, extra_bases=()):
    """
    Troca o começo do caminho por um marcador para que o save possa ser restaurado em outro lugar:
    <base> = pasta de instalação do jogo; <root> = Steam/Ubisoft Connect; <winAppData>, <winDocuments>,
    <home>... = pastas do Windows. Sem correspondência, devolve o caminho absoluto.
    """
    p = os.path.normpath(path)
    bases = list(extra_bases) + (base_candidates(entry, ctx) if entry else [])
    achados = [(len(b), "<base>", r) for b in bases if (r := _rel_to(p, b)) is not None]
    if achados:
        _, marcador, rel = max(achados)
    else:
        outros = [(r, "<root>") for r in ctx.get("launchers", [])]
        outros += [(str(v), k) for k, v in win_dirs().items() if k != "<winDir>"]
        achados = [(len(pref), m, r) for pref, m in outros if (r := _rel_to(p, pref)) is not None]
        if not achados:
            return p
        _, marcador, rel = max(achados)
    return marcador + ("/" + rel.replace("\\", "/") if rel else "")


def resolve_template(modelo, entry, ctx, nova_base=""):
    """Devolve (caminho_de_destino, problema). 'problema' é vazio quando deu certo."""
    if not modelo:
        return "", ""
    if not modelo.startswith("<"):
        return os.path.normpath(modelo), ""
    marcador, _, rel = modelo.partition("/")
    partes = [x for x in rel.split("/") if x]
    if marcador == "<base>":
        base = nova_base or next((b for b in (base_candidates(entry, ctx) if entry else []) if os.path.isdir(b)), "")
        if not base:
            return "", T("jogo não encontrado: instale-o ou informe a nova pasta do jogo")
        return os.path.normpath(os.path.join(base, *partes)), ""
    if marcador == "<root>":
        raizes = ctx.get("launchers") or []
        for r in raizes:
            if not partes or os.path.exists(os.path.join(r, partes[0])):
                return os.path.normpath(os.path.join(r, *partes)), ""
        if raizes:
            return os.path.normpath(os.path.join(raizes[0], *partes)), ""
        return "", T("Steam/Ubisoft Connect não encontrado")
    pasta = win_dirs().get(marcador)
    if pasta:
        return os.path.normpath(os.path.join(str(pasta), *partes)), ""
    return "", T('marcador desconhecido ({0})', marcador)


# Só um trabalho por vez lê-e-regrava o backups.json de um jogo (backup, exclusão, selo); sem isso,
# dois gravando juntos fariam um apagar o registro que o outro acabou de pôr.
_TRAVA_REGISTRO = threading.RLock()


class RegistroIlegivel(OSError):
    """O backups.json de um jogo existe, mas não pôde ser lido: quem ia gravar não grava (apagaria o histórico)."""


def _ler_backups(pasta_jogo, para_gravar=False, avisos=None):
    """
    Registro (backups.json) dos backups de um jogo; sem o arquivo, {}.
    - Só para mostrar (para_gravar=False): se não der para ler, devolve {} (os backups aparecem sem os detalhes).
    - Para gravar (para_gravar=True): arquivo bloqueado (antivírus, OneDrive...) levanta RegistroIlegivel, para
      ninguém regravar por cima e apagar o histórico; arquivo danificado ganha uma cópia
      "backups.json.corrompido-<data>" e começa um registro novo (o antigo já não dava para ler).
    Aceita arquivo com BOM (salvo pelo Bloco de Notas).
    """
    arquivo = os.path.join(pasta_jogo, BACKUP_META)
    if not para_gravar:
        try:
            dados = json.loads(Path(arquivo).read_text(encoding="utf-8-sig"))
        except Exception:  # noqa: BLE001  (só para mostrar)
            return {}
        return dados if isinstance(dados, dict) else {}
    dados, situacao = _ler_json_seguro(arquivo, dict)
    if situacao == "bloqueado":
        raise RegistroIlegivel(T("a lista de backups deste jogo está em uso por outro programa e não pôde ser lida"))
    if situacao == "corrompido" and avisos is not None:
        copia = next((c for a, t, c in reversed(PROBLEMAS_LEITURA) if a == arquivo and t == "corrompido"), "")
        avisos.append(T('a lista de backups de "{0}" estava danificada: guardei uma cópia ({1}) e comecei uma lista nova',
                        os.path.basename(pasta_jogo), os.path.basename(copia) or T("não consegui copiar")))
    return dados or {}


def _gravar_backups(pasta_jogo, dados, tentativas=4, espera=0.4):
    destino = Path(pasta_jogo, BACKUP_META)
    tmp = destino.with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    for i in range(tentativas):
        try:
            os.replace(tmp, destino)
            return
        except PermissionError:  # antivírus ou sincronização segurando o arquivo por um instante
            if i == tentativas - 1:
                raise
            time.sleep(espera)


STEAM_ID64_BASE = 76561197960265728


def contas_locais():
    """Contas deste PC: Steam (pastas de userdata) e Ubisoft Connect (pastas de savegames)."""
    out = []
    for raiz in steam_roots():
        nomes, recente = {}, ""
        try:
            with open(os.path.join(raiz, "config", "loginusers.vdf"), encoding="utf-8", errors="ignore") as f:
                texto = f.read()
            for m in re.finditer(r'"(\d{17})"\s*\{(.*?)\}', texto, re.S):
                id32 = str(int(m.group(1)) - STEAM_ID64_BASE)
                nome = re.search(r'"PersonaName"\s+"([^"]*)"', m.group(2))
                nomes[id32] = nome.group(1) if nome else ""
                if re.search(r'"MostRecent"\s+"1"', m.group(2)):
                    recente = id32
        except OSError:
            pass
        ud = os.path.join(raiz, "userdata")
        try:
            ids = sorted(d for d in os.listdir(ud) if d.isdigit() and d != "0" and os.path.isdir(os.path.join(ud, d)))
        except OSError:
            ids = []
        if ids and recente not in ids:
            recente = max(ids, key=lambda d: os.path.getmtime(os.path.join(ud, d)))
        for d in ids:
            out.append({"loja": "steam", "id": d, "id64": str(int(d) + STEAM_ID64_BASE),
                        "nome": nomes.get(d, ""), "recente": d == recente})
    for raiz in ubisoft_roots():
        sg = os.path.join(raiz, "savegames")
        try:
            pastas = [d for d in os.listdir(sg) if os.path.isdir(os.path.join(sg, d))]
            pastas.sort(key=lambda d: os.path.getmtime(os.path.join(sg, d)), reverse=True)
        except OSError:
            pastas = []
        for n, d in enumerate(pastas):
            out.append({"loja": "ubisoft", "id": d, "id64": "", "nome": "", "recente": n == 0})
    return out


def rotulo_conta(c):
    nome = c.get("nome") or ""
    return f"{'Steam' if c['loja'] == 'steam' else 'Ubisoft Connect'}: {nome + ' ' if nome else ''}({c['id']})"


def detectar_conta(path, contas):
    """Se o caminho tem o ID de uma conta Steam/Ubisoft deste PC, devolve {loja, id, forma}."""
    if not contas or is_reg(path):
        return None
    for parte in os.path.normpath(path).split(os.sep):
        for c in contas:
            if c["loja"] == "steam":
                if parte == c["id"]:
                    return {"loja": "steam", "id": parte, "forma": "id32"}
                if parte == c["id64"]:
                    return {"loja": "steam", "id": parte, "forma": "id64"}
            elif parte.lower() == c["id"].lower():
                return {"loja": "ubisoft", "id": parte, "forma": "guid"}
    return None


def _mesma_conta(local, conta):
    if local["loja"] != conta["loja"]:
        return False
    if local["loja"] == "steam":
        return conta["id"] in (local["id"], local["id64"])
    return local["id"].lower() == conta["id"].lower()


def trocar_conta(destino, conta, contas, escolha=""):
    """
    Se o save era de uma conta que não existe neste PC, troca o ID dela, no destino, pelo da conta atual
    (a escolhida, ou a mais recente). Retorna (novo_destino, nota). 'escolha' tem o formato "steam:ID".
    """
    if not conta or not destino or is_reg(destino):
        return destino, ""
    locais = [c for c in contas if c["loja"] == conta["loja"]]
    if not locais:
        return destino, ""
    alvo = next((c for c in locais if f"{c['loja']}:{c['id']}" == escolha), None) if escolha else None
    if alvo is None:
        if any(_mesma_conta(c, conta) for c in locais):
            return destino, ""
        alvo = next((c for c in locais if c["recente"]), locais[0])
    if _mesma_conta(alvo, conta):
        return destino, ""
    novo = alvo["id64"] if conta["forma"] == "id64" else alvo["id"]
    partes, trocou = os.path.normpath(destino).split(os.sep), False
    for i, parte in enumerate(partes):
        if parte.lower() == conta["id"].lower():
            partes[i], trocou = novo, True
    if not trocou:
        return destino, ""
    return os.sep.join(partes), T('conta {0} → {1}', conta['id'], alvo['nome'] or alvo['id'])


def comparar_arquivos(origem, destino, limite=5000):
    """
    Compara os arquivos do backup (origem) com os que existem agora no destino.
    Retorna (linhas, resumo): linhas = [(nome, tamanho, data_do_backup, situacao, data_no_pc)].
    """
    resumo = {"novo": 0, "igual": 0, "backup_mais_novo": 0, "pc_mais_novo": 0, "total": 0, "cortado": False}
    linhas = []
    ro, rd = lp(origem), lp(destino)
    a = _lista_arquivos(ro) if os.path.exists(ro) else {}
    if os.path.isdir(ro):
        b = _lista_arquivos(rd) if os.path.isdir(rd) else {}
    else:
        b = {"": rd} if os.path.exists(rd) else {}
    for n, (rel, fa) in enumerate(sorted(a.items())):
        if n >= limite:
            resumo["cortado"] = True
            break
        sa, fb, da = os.stat(fa), b.get(rel), None
        if not fb or not os.path.exists(fb):
            sit = "Novo"
            resumo["novo"] += 1
        else:
            sb = os.stat(fb)
            da = sb.st_mtime
            if sa.st_size == sb.st_size and (int(sa.st_mtime) // 2 == int(sb.st_mtime) // 2 or (
                    sa.st_size <= 8 * 1024 * 1024 and _hash_arquivo(fa) == _hash_arquivo(fb))):
                sit = "Igual"
                resumo["igual"] += 1
            elif sb.st_mtime > sa.st_mtime + 2:
                sit = "Substitui (o do PC é mais novo!)"
                resumo["pc_mais_novo"] += 1
            else:
                sit = "Substitui (o do backup é mais novo)"
                resumo["backup_mais_novo"] += 1
        linhas.append((rel or os.path.basename(fa), sa.st_size, sa.st_mtime, sit, da))
    resumo["total"] = len(linhas)
    return linhas, resumo


def verificar_backup(run, cancelar=None):
    """Confere se os arquivos do backup continuam como foram copiados (usa os hashes registrados)."""
    problemas, sem_selo, ok_itens = [], [], 0
    for it in run["itens"]:
        _checar(cancelar)
        alvo = lp(os.path.join(run["pasta_jogo"], it["pasta"]))
        hashes = it.get("hashes")
        if not hashes:
            sem_selo.append(it["pasta"])  # backup antigo ou feito com a conferência desligada
            continue
        if os.path.isfile(alvo):
            atual = {"": alvo}
        elif os.path.isdir(alvo):
            atual = _lista_arquivos(alvo)
        else:
            problemas.append(T('{0}: não existe mais', it['pasta']))
            continue
        ruim = False
        for rel in sorted(set(hashes) - set(atual)):
            problemas.append(T('{0}: falta {1}', it['pasta'], rel or T('o arquivo')))
            ruim = True
        for rel in sorted(set(atual) - set(hashes)):
            problemas.append(T('{0}: arquivo a mais ({1})', it['pasta'], rel))
            ruim = True
        for rel in sorted(set(hashes) & set(atual)):
            esperado, fp = hashes[rel], atual[rel]
            igual = (str(os.path.getsize(fp)) == esperado[8:]) if esperado.startswith("tamanho:") else _hash_arquivo(fp) == esperado
            if not igual:
                problemas.append(T('{0}: {1} foi alterado', it['pasta'], rel or T('o arquivo')))
                ruim = True
        ok_itens += 0 if ruim else 1
    return {"problemas": problemas, "sem_selo": sem_selo, "ok_itens": ok_itens}


def selar_backup(run):
    """Registra o selo (hashes) dos itens que ainda não têm, confiando no conteúdo de agora. Retorna quantos."""
    with _TRAVA_REGISTRO:
        try:
            dados = _ler_backups(run["pasta_jogo"], para_gravar=True)
        except RegistroIlegivel as e:
            log_error(f"selo de {run['jogo']} ({run['data']}) não gravado: {e}")
            return 0
        n = 0
        for b in dados.get("backups", []):
            if b["id"] != run["id"]:
                continue
            for it in b.get("itens", []):
                alvo = os.path.join(run["pasta_jogo"], it["pasta"])
                if not it.get("hashes") and os.path.exists(lp(alvo)):
                    it["hashes"] = _hashes_item(alvo)
                    n += 1
        if n:
            _gravar_backups(run["pasta_jogo"], dados)
        return n


def _titulo(jogo, appid):
    if jogo and jogo != "—":
        return jogo
    if appid and appid != "—":
        return f"AppID {appid}"
    return "Sem nome"


def _hash_arquivo(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloco in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloco)
    return h.hexdigest()


def _lista_arquivos(raiz):
    if os.path.isfile(raiz):
        return {"": raiz}
    out = {}
    for dp, _, fs in os.walk(raiz):
        for f in fs:
            fp = os.path.join(dp, f)
            out[fp[len(raiz):].lstrip("\\/").replace("\\", "/")] = fp
    return out


LIMITE_HASH = 64 * 1024 * 1024


def _verificar_copia(src, dst, limite_hash=LIMITE_HASH, coletar=None):
    """
    Confere se a cópia tem os mesmos arquivos e tamanhos (e o mesmo conteúdo, até 64 MB por arquivo).
    Se 'coletar' for um dict, guarda nele o hash de cada arquivo (o "selo" de integridade do backup).
    """
    a, b = _lista_arquivos(src), _lista_arquivos(dst)
    if set(a) != set(b):
        return T("faltam ou sobram arquivos")
    for rel, fa in a.items():
        fb = b[rel]
        nome = rel or os.path.basename(fa)
        tam = os.path.getsize(fa)
        if tam != os.path.getsize(fb):
            return T('tamanho diferente em {0}', nome)
        if tam <= limite_hash:
            ha = _hash_arquivo(fa)
            if ha != _hash_arquivo(fb):
                return T('conteúdo diferente em {0}', nome)
            if coletar is not None:
                coletar[rel] = ha
        elif coletar is not None:
            coletar[rel] = f"tamanho:{tam}"
    return ""


def _verificar_restauracao(origem, destino, limite_hash=LIMITE_HASH):
    """Confere se tudo o que veio do backup (origem) está no destino com o mesmo tamanho e conteúdo."""
    a = _lista_arquivos(origem)
    b = _lista_arquivos(destino) if os.path.isdir(origem) else {"": destino}
    for rel, fa in a.items():
        fb = b.get(rel)
        nome = rel or os.path.basename(fa)
        if not fb or not os.path.exists(fb):
            return T('{0} não está no destino', nome)
        tam = os.path.getsize(fa)
        if tam != os.path.getsize(fb):
            return T('tamanho diferente em {0}', nome)
        if tam <= limite_hash and _hash_arquivo(fa) != _hash_arquivo(fb):
            return T('conteúdo diferente em {0}', nome)
    return ""


def _hashes_item(alvo):
    """{arquivo: sha256 | "tamanho:N"} do que está guardado no backup."""
    real = lp(alvo)
    lista = {"": real} if os.path.isfile(real) else _lista_arquivos(real)
    out = {}
    for rel, fp in lista.items():
        tam = os.path.getsize(fp)
        out[rel] = _hash_arquivo(fp) if tam <= LIMITE_HASH else f"tamanho:{tam}"
    return out


def _remover(path):
    path = lp(path)
    try:
        shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    except OSError:
        pass


def fazer_backup(items, base=None, rotulo="", pastas_jogo=(), verificar=None, sessao=""):
    """
    Copia cada caminho (ou chave do registro) para  <pasta de backups>/<Jogo>/<nome> (<data_hora>)  sem
    sobrescrever backups antigos, confere a cópia e registra em backups.json de onde cada item veio:
    o caminho, um "modelo" dele (permite restaurar mesmo que o jogo tenha sido reinstalado em outra pasta
    ou disco), a conta Steam/Ubisoft e o "selo" de integridade (hash de cada arquivo).
    items = [(jogo, appid, caminho)]. Retorna (quantos_ok, [erros], pasta_de_backups).
    """
    base = base or backup_base()
    if verificar is None:
        verificar = load_settings().get("verificar_copia", True)
    agora = datetime.now()
    stamp = agora.strftime("%Y-%m-%d_%H-%M-%S")
    index, ctx, contas = cached_index(), store_context(), contas_locais()
    ok, erros, registros = 0, [], {}
    for jogo, appid, src in _sem_aninhados(items):
        dst = ""
        try:
            if not src:
                raise ValueError(T("linha sem caminho"))
            eh_reg = is_reg(src)
            if eh_reg:
                src = src.replace("/", "\\")
                if reg_info(src) is None:
                    raise FileNotFoundError(T('a chave do registro não existe mais: {0}', src))
            else:
                src = os.path.normpath(src)
                if not os.path.exists(lp(src)):
                    raise FileNotFoundError(T('não existe mais: {0}', src))
            titulo = _titulo(jogo, appid)
            pasta_jogo = os.path.join(base, _safe_name(titulo))
            os.makedirs(lp(pasta_jogo), exist_ok=True)
            eh_dir = (not eh_reg) and os.path.isdir(lp(src))
            if eh_reg:
                stem, ext = _safe_name("Registro - " + src.rstrip("\\").split("\\")[-1]), ".reg"
            else:
                nome = _safe_name(os.path.basename(src.rstrip("\\/")) or "save")
                stem, ext = (nome, "") if eh_dir else os.path.splitext(nome)
            dst, n = os.path.join(pasta_jogo, f"{stem} ({stamp}){ext}"), 1
            while os.path.exists(lp(dst)):  # nunca sobrescreve
                n += 1
                dst = os.path.join(pasta_jogo, f"{stem} ({stamp}_{n}){ext}")
            if eh_reg:
                reg_export(src, dst)
            elif eh_dir:
                shutil.copytree(lp(src), lp(dst))
            else:
                shutil.copy2(lp(src), lp(dst))
            hashes = {}
            if verificar:
                if eh_reg:
                    problema = "" if os.path.getsize(dst) > 0 else T("arquivo .reg vazio")
                    if not problema:
                        hashes = {"": _hash_arquivo(dst)}
                else:
                    problema = _verificar_copia(lp(src), lp(dst), coletar=hashes)
                if problema:
                    raise OSError(T('a cópia não confere com o original ({0})', problema))
            entry = find_entry(index, jogo, appid)
            reg = registros.setdefault(pasta_jogo, {"jogo": titulo, "appid": "" if appid == "—" else str(appid or ""), "itens": []})
            item = {
                "pasta": os.path.basename(dst),
                "origem": src,
                "modelo": src if eh_reg else to_template(src, entry, ctx, [x for x in pastas_jogo if x]),
                "tipo": "reg" if eh_reg else ("dir" if eh_dir else "file"),
            }
            if hashes:
                item["hashes"] = hashes
            conta = detectar_conta(src, contas)
            if conta:
                item["conta"] = conta
            try:
                item["loja"] = loja_do_caminho(src, next((x for x in pastas_jogo if x), ""),
                                               "" if appid in (None, "—") else str(appid), str(jogo or ""))
            except Exception:  # noqa: BLE001  (a loja é só informativa; nunca impede o backup)
                pass
            reg["itens"].append(item)
            ok += 1
        except Exception as e:  # noqa: BLE001
            if dst and os.path.exists(lp(dst)):
                _remover(dst)  # não deixa cópia incompleta para trás
            erros.append(f"{src}: {type(e).__name__}: {e}")
            log_error(f"backup falhou: {src}: {type(e).__name__}: {e}")
    for pasta_jogo, reg in registros.items():
        try:
            with _TRAVA_REGISTRO:
                _registrar_backup(pasta_jogo, reg, stamp, agora, rotulo, sessao, erros)
        except OSError as e:
            erros.append(T('não consegui gravar o registro do backup: {0}', e))
            log_error(f"registro do backup: {e}")
    log_info(f"backup{' (' + rotulo + ')' if rotulo else ''}: {ok} item(ns) copiado(s), {len(erros)} erro(s), em {base}")
    return ok, erros, base


def _registrar_backup(pasta_jogo, reg, stamp, agora, rotulo, sessao, avisos):
    """Acrescenta o backup novo ao backups.json do jogo (chamar com _TRAVA_REGISTRO)."""
    dados = _ler_backups(pasta_jogo, para_gravar=True, avisos=avisos)  # bloqueado: levanta e o histórico fica intacto
    dados.setdefault("backups", [])
    dados["jogo"], dados["appid"] = reg["jogo"], reg["appid"] or dados.get("appid", "")
    ids = {b["id"] for b in dados["backups"]}
    rid, k = stamp, 1
    while rid in ids:
        k += 1
        rid = f"{stamp}_{k}"
    registro = {"id": rid, "data": agora.strftime("%d/%m/%Y %H:%M:%S"), "rotulo": rotulo, "itens": reg["itens"]}
    if sessao:  # backup periódico em modo "substituir": identifica a sessão de jogo
        registro["sessao"] = sessao
    dados["backups"].append(registro)
    _gravar_backups(pasta_jogo, dados)


def tamanho_itens(items):
    """Tamanho total (bytes) do que será copiado e se o valor é aproximado."""
    total, aprox = 0, False
    for _, _, src in _sem_aninhados(items):
        _, t, a = path_info(src)
        total, aprox = total + t, aprox or a
    return total, aprox


def _sig_fs(path):
    path = lp(path)
    st = os.stat(path)
    if not os.path.isdir(path):
        return [("", st.st_size, int(st.st_mtime) // 2)]
    out = []
    for dp, _, fs in os.walk(path):
        for f in fs:
            fp = os.path.join(dp, f)
            s2 = os.stat(fp)
            out.append((fp[len(path):].lstrip("\\/").replace("\\", "/"), s2.st_size, int(s2.st_mtime) // 2))
    return sorted(out)


def assinatura(path):
    """Impressão digital leve do conteúdo atual: arquivos, tamanhos e datas (ou hash da exportação do registro)."""
    if is_reg(path):
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "k.reg")
            reg_export(path, f)
            return hashlib.sha1(Path(f).read_bytes()).hexdigest()
    return _sig_fs(path)


def _sig_item(caminho, tipo):
    if tipo == "reg":
        return hashlib.sha1(Path(caminho).read_bytes()).hexdigest()
    return _sig_fs(caminho)


def _mesma_origem(item, src):
    a = item.get("origem") or ""
    if not a:
        return False
    if is_reg(src):
        return a.lower() == src.lower()
    return os.path.normcase(os.path.normpath(a)) == os.path.normcase(os.path.normpath(src))


def loja_do_backup(run):
    """Loja gravada no backup; para backups antigos (sem esse dado) calcula pela origem dos itens."""
    gravadas = [i.get("loja") for i in run.get("itens", []) if "loja" in i]
    if gravadas:
        return next((x for x in gravadas if x), "")
    appid = str(run.get("appid") or "")
    for i in sorted(run.get("itens", []), key=lambda i: i.get("tipo") == "reg"):
        origem = i.get("origem") or ""
        if origem:
            try:
                loja = loja_do_caminho(origem, "", appid, run.get("jogo", ""))
            except Exception:  # noqa: BLE001
                loja = ""
            if loja:
                return loja
    return ""


def _ts_backup(run):
    try:
        return datetime.strptime(str(run.get("id", ""))[:19], "%Y-%m-%d_%H-%M-%S").timestamp()
    except ValueError:
        return 0.0


def indice_backups(runs=None):
    """[(origem normalizada, é_registro, timestamp, data)] de todos os itens de todos os backups."""
    if runs is None:
        try:
            runs = listar_backups()
        except Exception:  # noqa: BLE001
            runs = []
    out = []
    for r in runs:
        ts = _ts_backup(r)
        if not ts:
            continue
        for i in r.get("itens", []):
            origem = i.get("origem") or ""
            if not origem:
                continue
            if is_reg(origem):
                out.append((origem.replace("/", "\\").lower(), True, ts, r.get("data", "")))
            else:
                out.append((os.path.normcase(os.path.normpath(origem)), False, ts, r.get("data", "")))
    return out


def ultimo_backup(caminho, indice):
    """(timestamp, data) do backup mais recente que cobre este caminho (ele mesmo ou uma pasta acima); None se nunca."""
    if not caminho:
        return None
    if is_reg(caminho):
        alvo, reg = caminho.replace("/", "\\").lower(), True
    else:
        alvo, reg = os.path.normcase(os.path.normpath(caminho)), False
    melhor = None
    for origem, eh_reg, ts, data in indice:
        if eh_reg != reg:
            continue
        cobre = (alvo == origem or alvo.startswith(origem.rstrip("\\") + "\\")) if reg else _rel_to(alvo, origem) is not None
        if cobre and (melhor is None or ts > melhor[0]):
            melhor = (ts, data)
    return melhor


def backup_desatualizado(mtime_save, ultimo):
    """True quando o save foi modificado depois do último backup (com folga de 2 s)."""
    return bool(ultimo and mtime_save and mtime_save > ultimo[0] + 2)


def backups_iguais(items, base=None, cancelar=None):
    """
    Para cada jogo, vê se o save de agora parece igual ao do último backup (mesmos arquivos, tamanhos
    e datas). Retorna {(jogo, appid): data_do_backup} só dos jogos que parecem iguais.
    """
    runs = listar_backups(base)
    por_jogo = {}
    for jogo, appid, src in _sem_aninhados(items):
        por_jogo.setdefault((jogo, appid), []).append(src)
    iguais = {}
    for (jogo, appid), srcs in por_jogo.items():
        candidatos = sorted((r for r in runs if r["jogo"] == _titulo(jogo, appid)), key=lambda r: r["id"], reverse=True)
        achados, todos = [], True
        for src in srcs:
            _checar(cancelar)
            par = next(((r, i) for r in candidatos for i in r["itens"] if _mesma_origem(i, src)), None)
            if not par:
                todos = False
                break
            r, it = par
            try:
                if assinatura(src) != _sig_item(os.path.join(r["pasta_jogo"], it["pasta"]), it.get("tipo")):
                    todos = False
                    break
            except Exception:  # noqa: BLE001
                todos = False
                break
            achados.append((r["id"], r["data"]))
        if todos and achados:
            iguais[(jogo, appid)] = max(achados)[1]
    return iguais


# --------------------------------------------------------------------------- #
# Segurança: um backup vindo de fora (pendrive, download) não pode escrever em qualquer lugar
# --------------------------------------------------------------------------- #
EXT_PERIGOSAS = (".exe", ".dll", ".bat", ".cmd", ".ps1", ".vbs", ".vbe", ".wsf", ".hta", ".lnk", ".scr", ".msi", ".com", ".pif")
REG_SEGMENTOS_PROIBIDOS = {"run", "runonce", "runonceex", "runservices", "runservicesonce", "image file execution options",
                           "winlogon", "appinit_dlls"}
REG_PREFIXOS_PROIBIDOS = ("software\\microsoft\\windows", "software\\policies", "software\\classes",
                          "software\\wow6432node\\microsoft\\windows", "software\\wow6432node\\policies",
                          "software\\wow6432node\\classes")


def _pasta_item_segura(nome):
    """O nome do item dentro do backup precisa ser simples: sem caminho, sem "..", sem caracteres de caminho."""
    return (isinstance(nome, str) and nome not in ("", ".", "..") and len(nome) < 200
            and not any(c in nome for c in '\\/:*?"<>|\0'))


def _norm(p):
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/")


def _dentro(base, p):
    b, x = _norm(base), _norm(p)
    return x == b or x.startswith(b + os.sep)


def _pastas_bloqueadas():
    """Pastas onde nunca se restaura (sistema, inicialização do Windows, chaves SSH, perfis do PowerShell)."""
    env, out = os.environ, []
    for var in ("WINDIR", "SystemRoot"):
        if env.get(var):
            out.append(env[var])
    for var in ("ProgramData", "APPDATA", "LOCALAPPDATA"):
        if env.get(var):
            out.append(os.path.join(env[var], "Microsoft", "Windows"))
    if env.get("USERPROFILE"):
        up = env["USERPROFILE"]
        out += [os.path.join(up, ".ssh"), os.path.join(up, "Documents", "WindowsPowerShell"),
                os.path.join(up, "Documents", "PowerShell")]
    return out


def _pastas_inteiras_protegidas():
    env = os.environ
    return [env[v] for v in ("USERPROFILE", "APPDATA", "LOCALAPPDATA", "ProgramData", "ProgramFiles", "ProgramFiles(x86)",
                             "WINDIR", "SystemRoot") if env.get(v)]


def validar_destino_arquivo(destino):
    """(ok, motivo): o destino de uma restauração de arquivos/pastas é um lugar aceitável?"""
    a = os.path.abspath(str(destino))
    if os.path.dirname(a) == a:
        return False, T("o destino é a raiz de um disco")
    for b in _pastas_bloqueadas():
        if _dentro(b, a):
            return False, T('pasta do sistema ou de inicialização do Windows: {0}', b)
    for r in _pastas_inteiras_protegidas():
        if _norm(r) == _norm(a):
            return False, T('o destino é uma pasta inteira do sistema ou do usuário; deve ser uma subpasta do jogo: {0}', r)
    return True, ""


def validar_chave_registro(chave):
    """(ok, motivo): só chaves de jogo em Software (HKCU/HKLM), fora dos locais que o Windows usa para iniciar programas."""
    partes = str(chave).replace("/", "\\").strip("\\").split("\\")
    baixo = [x.lower() for x in partes]
    if (len(partes) < 3 or baixo[0] not in ("hkey_current_user", "hkey_local_machine") or baixo[1] != "software"
            or any(s in REG_SEGMENTOS_PROIBIDOS for s in baixo)
            or any("\\".join(baixo[1:]).startswith(p) for p in REG_PREFIXOS_PROIBIDOS)):
        return False, T('chave do registro fora do que um jogo costuma usar ({0})', chave)
    return True, ""


def validar_reg_arquivo(arquivo, chave):
    """(ok, motivo): o .reg do backup só pode mexer na chave registrada (nada de outras chaves nem de apagar chaves)."""
    try:
        if os.path.getsize(lp(arquivo)) > 50 * 1024 * 1024:
            return False, T('o arquivo .reg do backup não pôde ser lido ({0})', "> 50 MB")
        with open(lp(arquivo), "rb") as f:
            bruto = f.read()
        if bruto[:2] in (b"\xff\xfe", b"\xfe\xff"):
            texto = bruto.decode("utf-16")
        elif b"\x00" in bruto[:200]:
            texto = bruto.decode("utf-16-le", errors="replace")
        else:
            texto = bruto.decode("utf-8-sig", errors="replace")
    except (OSError, UnicodeError) as e:
        return False, T('o arquivo .reg do backup não pôde ser lido ({0})', e)
    linhas = [x.strip() for x in texto.splitlines()]
    primeira = next((x for x in linhas if x), "")
    if not (primeira.startswith("Windows Registry Editor Version 5.00") or primeira == "REGEDIT4"):
        return False, T("o arquivo .reg do backup tem o cabeçalho inválido")

    def base(k):
        return re.sub(r"\\wow6432node", "", k.replace("/", "\\").rstrip("\\"), flags=re.I).upper()

    alvo = base(chave)
    for x in linhas:
        if not x.startswith("["):
            continue
        m = re.fullmatch(r"\[(-?)(.*)\]", x)
        if not m:
            return False, T('o arquivo .reg do backup mexe em outra chave: {0}', x[:80])
        if m.group(1):
            return False, T('o arquivo .reg do backup apaga chaves: {0}', m.group(2)[:80])
        k = base(m.group(2))
        if k != alvo and not k.startswith(alvo + "\\"):
            return False, T('o arquivo .reg do backup mexe em outra chave: {0}', m.group(2)[:80])
    return True, ""


def contar_executaveis(origem, limite=20000):
    """(quantidade, até 3 exemplos) de executáveis/scripts dentro de um item do backup (só um aviso, não bloqueia)."""
    achados, n, vistos = [], 0, 0
    try:
        if os.path.isfile(lp(origem)):
            nomes = [(os.path.dirname(origem), [os.path.basename(origem)])]
        else:
            nomes = ((d, fs) for d, _ds, fs in os.walk(lp(origem)))
        for _d, fs in nomes:
            for fn in fs:
                vistos += 1
                if fn.lower().endswith(EXT_PERIGOSAS):
                    n += 1
                    if len(achados) < 3:
                        achados.append(fn)
            if vistos >= limite:
                break
    except OSError:
        pass
    return n, achados


def ocultar_dados_pessoais(texto):
    """Troca usuário do Windows, nome do PC, contas e IDs por marcadores, para o relatório poder ser publicado."""
    t = str(texto)
    t = re.sub(r"(?i)(\bUsers[\\/])(?!(?:Public|Default|All Users|Default User)(?:[\\/]|\b))([^\\/\r\n]+)", r"\1<user>", t)
    t = re.sub(r"(?i)(userdata[\\/])\d+", r"\1<id>", t)
    t = re.sub(r"(?i)(savegames[\\/])[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", r"\1<id>", t)
    t = re.sub(r"\b7656119\d{10}\b", "<steamid64>", t)
    nomes = {}
    for v, marcador in ((os.environ.get("USERNAME"), "<user>"), (os.environ.get("USER"), "<user>"),
                        (os.environ.get("COMPUTERNAME"), "<pc>")):
        if v and len(v) >= 4 and v.lower() not in ("root", "user", "admin", "public", "default"):
            nomes[v] = marcador
    try:
        for c in contas_locais():
            for campo, marcador in (("nome", "<account>"), ("id", "<id>")):
                v = str(c.get(campo) or "")
                if len(v) >= 4:
                    nomes[v] = marcador
    except Exception:  # noqa: BLE001
        pass
    for v in sorted(nomes, key=len, reverse=True):
        t = re.sub(r"(?i)(?<![\w])" + re.escape(v) + r"(?![\w])", nomes[v], t)
    return t


def log_sem_dados_pessoais(linhas=300):
    """Últimas linhas do log, já com os dados pessoais ocultados."""
    try:
        with open(LOG_FILE, encoding="utf-8", errors="replace") as f:
            return ocultar_dados_pessoais("".join(f.readlines()[-linhas:]))
    except OSError:
        return ""


def listar_backups(base=None):
    """
    Lê "Meus Saves" e devolve uma lista de backups:
    {jogo, appid, pasta_jogo, id, data, rotulo, itens: [{pasta, origem, modelo, tipo}]}.
    Também reconhece pastas de backups feitos por versões antigas do programa (sem registro).
    """
    base = base or backup_base()
    runs = []
    if not os.path.isdir(base):
        return runs
    for nome_jogo in sorted(os.listdir(base), key=str.lower):
        pj = os.path.join(base, nome_jogo)
        if not os.path.isdir(pj):
            continue
        meta = _ler_backups(pj)
        jogo, appid = meta.get("jogo") or nome_jogo, meta.get("appid") or ""
        por_id, conhecidas = {}, set()
        for r in meta.get("backups", []):
            if not isinstance(r, dict) or not isinstance(r.get("id"), str):
                continue
            itens, ignorados = [], 0
            for i in r.get("itens", []):
                if isinstance(i, dict) and _pasta_item_segura(i.get("pasta")):
                    itens.append(dict(i))
                else:  # nome com caminho/".." (backup adulterado): nunca é usado para copiar nem apagar
                    ignorados += 1
                    log_error(f"backup suspeito em {pj}: item ignorado ({str(i)[:80]})")
            run = {"jogo": jogo, "appid": appid, "pasta_jogo": pj, "id": r["id"], "data": r.get("data", ""),
                   "rotulo": r.get("rotulo", ""), "itens": itens, "ignorados": ignorados,
                   "sessao": str(r.get("sessao") or "")}
            conhecidas.update(i["pasta"] for i in run["itens"])
            por_id[run["id"]] = run
        antigo = {}
        try:  # origens.txt da versão anterior
            with open(os.path.join(pj, "origens.txt"), encoding="utf-8") as f:
                for linha in f:
                    partes = linha.rstrip("\n").split("\t")
                    if len(partes) == 3:
                        antigo[partes[1]] = partes[2]
        except OSError:
            pass
        for filho in sorted(os.listdir(pj)):
            if filho in conhecidas or filho in (BACKUP_META, "origens.txt"):
                continue
            m = RE_PASTA.match(filho)
            if not m:
                continue
            rid = m.group("stamp")
            data = datetime.strptime(rid, "%Y-%m-%d_%H-%M-%S").strftime("%d/%m/%Y %H:%M:%S")
            run = por_id.setdefault(rid, {"jogo": jogo, "appid": appid, "pasta_jogo": pj, "id": rid,
                                          "data": data, "rotulo": "", "itens": []})
            origem = antigo.get(filho, "")
            run["itens"].append({"pasta": filho, "origem": origem, "modelo": origem,
                                 "tipo": "dir" if os.path.isdir(lp(os.path.join(pj, filho))) else "file"})
        for run in por_id.values():  # ignora itens que o usuário apagou do disco
            run["itens"] = [i for i in run["itens"] if os.path.exists(lp(os.path.join(pj, i["pasta"])))]
            if run["itens"]:
                runs.append(run)
    runs.sort(key=lambda r: r["id"], reverse=True)          # mais novo primeiro...
    runs.sort(key=lambda r: r["jogo"].lower())              # ...dentro de cada jogo (ordem alfabética)
    return runs


def _existe(destino):
    return reg_info(destino) is not None if is_reg(destino) else os.path.exists(destino)


def planejar_restauracao(run, nova_base="", manuais=None, conta=""):
    """
    Para cada item do backup, descobre onde ele será restaurado agora (pré-visualização): resolve o
    modelo do caminho (pasta do jogo, Steam, AppData...), troca a conta Steam/Ubisoft se for preciso e
    compara com o que já existe no destino.
    """
    manuais = manuais or {}
    entry = find_entry(cached_index(), run["jogo"], run["appid"])
    ctx = store_context()
    contas = contas_locais()
    plano = []
    for n, it in enumerate(run["itens"]):
        tipo = it.get("tipo", "dir")
        modelo = it.get("modelo") or it.get("origem") or ""
        nota, cmp_ = "", None
        if tipo == "reg" or is_reg(modelo):
            destino, problema = (modelo.replace("/", "\\"), "") if modelo else ("", T("chave do registro não registrada"))
        elif n in manuais:
            destino, problema = os.path.normpath(manuais[n]), ""
        else:
            destino, problema = resolve_template(modelo, entry, ctx, nova_base)
            if destino:
                destino, nota = trocar_conta(destino, it.get("conta"), contas, conta)
            elif not problema:
                problema = T("origem não registrada: use \"Alterar destino\"")
        execs = (0, [])
        if destino:  # segurança: o destino (e o .reg) precisam ser aceitáveis, mesmo que o backup venha de fora
            origem_item = os.path.join(run["pasta_jogo"], it["pasta"])
            if tipo == "reg" or is_reg(destino):
                bloq = validar_chave_registro(destino)
                if bloq[0]:
                    bloq = validar_reg_arquivo(origem_item, destino)
            else:
                bloq = validar_destino_arquivo(destino)
                execs = contar_executaveis(origem_item)
            if not bloq[0]:
                destino, problema = "", T('destino bloqueado por segurança: {0}', bloq[1])
        estado = ""
        if destino:
            estado = "Substitui" if _existe(destino) else "Novo"
            if tipo != "reg":
                _, cmp_ = comparar_arquivos(os.path.join(run["pasta_jogo"], it["pasta"]), destino, limite=3000)
        texto = T(estado) if estado else problema
        if cmp_ and cmp_["pc_mais_novo"]:
            texto += T(' — {0} arquivo(s) MAIS NOVO(S) no PC', cmp_['pc_mais_novo'])
        elif cmp_ and estado == "Substitui" and cmp_["total"] and cmp_["igual"] == cmp_["total"]:
            texto += T(" (já está igual)")
        if nota:
            texto += f" · {nota}"
        plano.append({"pasta": it["pasta"], "tipo": tipo, "origem": it.get("origem", ""), "destino": destino,
                      "estado": estado, "situacao": texto, "nota": nota, "cmp": cmp_, "execs": execs})
    return plano


def restaurar(run, plano, seguranca=True, verificar_antes=None):
    """
    Copia os itens do backup de volta para os destinos do plano, por cima do que já existe (arquivos que
    não estão no backup são mantidos; chaves do registro são mescladas). Garantias:
      1. confere a integridade do backup antes de começar (hashes gravados na hora do backup);
      2. com seguranca=True, guarda o que será substituído num backup "antes de restaurar";
      3. depois de copiar cada item, confere se o que está no destino é igual ao do backup.
    Retorna (quantos_ok, [erros]).
    """
    ok, erros = 0, []
    faltando = [p["pasta"] for p in plano
                if p.get("destino") and not os.path.exists(lp(os.path.join(run["pasta_jogo"], p["pasta"])))]
    if faltando:
        return 0, [T("Restauração cancelada: este backup não existe mais (pode ter sido apagado pelo limite de backups "
                     "ou substituído). Atualize a lista e escolha outro.")] + faltando[:8]
    if verificar_antes is None:
        verificar_antes = load_settings().get("verificar_antes_restaurar", True)
    if verificar_antes:
        v = verificar_backup(run)
        if v["problemas"]:
            return 0, [T("Restauração cancelada: o backup foi alterado ou está corrompido:")] + v["problemas"][:8]
    if seguranca:
        existentes = [(run["jogo"], run["appid"], p["destino"]) for p in plano
                      if p["destino"] and _existe(p["destino"])]
        if existentes:
            n, errs, _ = fazer_backup(existentes, rotulo="antes de restaurar")
            if errs or n < len(existentes):
                return 0, [T("Restauração cancelada: não consegui fazer a cópia de segurança do que já existe.")] + errs
    for p in plano:
        if not p["destino"]:
            erros.append(f"{p['pasta']}: {p['situacao']}")
            continue
        origem = os.path.join(run["pasta_jogo"], p["pasta"])
        try:
            if not _pasta_item_segura(p["pasta"]):
                raise PermissionError(T('destino bloqueado por segurança: {0}', p["pasta"]))
            if p.get("tipo") == "reg":
                for bloq in (validar_chave_registro(p["destino"]), validar_reg_arquivo(origem, p["destino"])):
                    if not bloq[0]:
                        raise PermissionError(T('destino bloqueado por segurança: {0}', bloq[1]))
                reg_import(origem)
                if reg_info(p["destino"]) is None:
                    raise OSError(T("a chave não apareceu no registro depois de importar"))
            else:
                bloq = validar_destino_arquivo(p["destino"])
                if not bloq[0]:
                    raise PermissionError(T('destino bloqueado por segurança: {0}', bloq[1]))
                ro, rd = lp(origem), lp(p["destino"])
                if os.path.isdir(ro):
                    os.makedirs(rd, exist_ok=True)
                    shutil.copytree(ro, rd, dirs_exist_ok=True)
                else:
                    os.makedirs(lp(os.path.dirname(p["destino"]) or "."), exist_ok=True)
                    shutil.copy2(ro, rd)
                problema = _verificar_restauracao(ro, rd)
                if problema:
                    raise OSError(T('o que foi restaurado não confere com o backup ({0})', problema))
            ok += 1
        except Exception as e:  # noqa: BLE001
            erros.append(f"{p['destino']}: {type(e).__name__}: {e}")
            log_error(f"restauração falhou: {p['destino']}: {type(e).__name__}: {e}")
    log_info(f"restauração de {run['jogo']} ({run['data']}): {ok} item(ns), {len(erros)} erro(s)")
    return ok, erros


ORIGEM_SALVO = "Backup salvo"   # caminho conhecido por um backup já feito
ORIGEM_VIGIADO = "Vigiado"       # caminho de um jogo vigiado


def periodicos_para_substituir(sessao, runs=None):
    """
    Backups periódicos da mesma sessão de jogo que ficaram para trás: todos menos o mais novo.
    Só backups com rótulo "periódico" E a mesma sessão entram; manuais e "ao fechar" nunca.
    """
    if not sessao:
        return []
    runs = listar_backups() if runs is None else runs
    da_sessao = [r for r in runs if r.get("rotulo") == "periódico" and r.get("sessao") == sessao]
    da_sessao.sort(key=lambda r: r["id"])
    return da_sessao[:-1]


ROTULOS_AUTO = ("ao fechar", "periódico")  # só estes entram no limite; manuais e "antes de restaurar" nunca


def chave_jogo_backup(pasta_jogo):
    """Identifica o jogo no limite de backups: o nome da pasta dele em "Meus Saves"."""
    return os.path.basename(os.path.normpath(pasta_jogo or ""))


def pasta_backup_do_jogo(jogo, appid, base=None):
    """Pasta onde fazer_backup guarda os backups deste jogo."""
    return os.path.join(base or backup_base(), _safe_name(_titulo(jogo, appid)))


def _inteiro(v, padrao=0):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return padrao
    return n if n >= 0 else padrao


def limite_do_jogo(chave, cfg=None):
    """
    Quantos backups automáticos manter deste jogo (0 = todos).
    A escolha do jogo (limites_jogo) vale mais que a geral (limitar_auto + limite_auto).
    """
    cfg = load_settings() if cfg is None else cfg
    por_jogo = cfg.get("limites_jogo")
    if isinstance(por_jogo, dict) and chave in por_jogo:
        return _inteiro(por_jogo[chave])
    return _inteiro(cfg.get("limite_auto"), 5) if cfg.get("limitar_auto") else 0


def automaticos_alem_do_limite(pasta_jogo, limite, runs=None):
    """Backups automáticos deste jogo que passam do limite: os mais antigos. Manuais nunca entram."""
    if not limite or limite <= 0:
        return []
    runs = listar_backups() if runs is None else runs
    alvo = os.path.normcase(os.path.normpath(pasta_jogo))
    autos = [r for r in runs if r.get("rotulo") in ROTULOS_AUTO
             and os.path.normcase(os.path.normpath(r.get("pasta_jogo", ""))) == alvo]
    autos.sort(key=lambda r: r["id"], reverse=True)  # o mais novo primeiro
    return autos[limite:]


def backups_alem_do_limite(pastas=None, cfg=None, runs=None):
    """
    Backups automáticos que passam do limite, para as pastas de jogo dadas
    (None = todos os jogos que têm backup). Retorna a lista de backups a apagar.
    """
    cfg = load_settings() if cfg is None else cfg
    runs = listar_backups() if runs is None else runs
    if pastas is None:
        pastas = [r.get("pasta_jogo", "") for r in runs]
    vistos, out = set(), []
    for pj in pastas:
        k = os.path.normcase(os.path.normpath(pj or ""))
        if not pj or k in vistos:
            continue
        vistos.add(k)
        out += automaticos_alem_do_limite(pj, limite_do_jogo(chave_jogo_backup(pj), cfg), runs)
    return out


def aplicar_limite(lista):
    """Apaga os backups da lista (vindos de backups_alem_do_limite). Retorna (apagados, [erros])."""
    apagados, erros = 0, []
    for r in lista:
        if r.get("rotulo") not in ROTULOS_AUTO:  # garantia extra: manual nunca é apagado aqui
            continue
        e = excluir_backup(r)
        erros += e
        apagados += 0 if e else 1
        log_info(f"limite de backups: apagado {r['jogo']} ({r['data']}, {r['rotulo']})" + (f", {len(e)} erro(s)" if e else ""))
    return apagados, erros


def meus_jogos(vigiados=(), runs=None):
    """
    Jogos que o usuário já tem (com backup salvo ou vigiados), no mesmo formato da busca:
    [(jogo, appid, caminho, origem, data, tamanho, aproximado)]. Só caminhos que ainda existem neste PC.
    """
    if runs is None:
        try:
            runs = listar_backups()
        except Exception:  # noqa: BLE001
            log_error("não consegui ler os backups para a lista de jogos", exc=True)
            runs = []
    vistos, out = set(), []

    def adicionar(jogo, appid, caminho, origem):
        if not caminho:
            return
        chave = caminho.replace("/", "\\").lower() if is_reg(caminho) else os.path.normcase(os.path.normpath(caminho))
        if chave in vistos:
            return
        mtime, tam, aprox = path_info(caminho)
        if mtime is None:  # não existe mais neste PC (jogo desinstalado, outra conta...)
            return
        vistos.add(chave)
        out.append((jogo, appid or "", caminho, origem, mtime, tam, aprox))

    for g in vigiados or []:
        for c in g.get("caminhos", []):
            adicionar(g.get("jogo", ""), str(g.get("appid") or ""), c, ORIGEM_VIGIADO)
    for r in sorted(runs, key=lambda r: r.get("id", ""), reverse=True):  # o mais novo primeiro
        for i in r.get("itens", []):
            adicionar(r.get("jogo", ""), str(r.get("appid") or ""), i.get("origem", ""), ORIGEM_SALVO)
    out.sort(key=lambda t: (t[0].lower(), t[2].lower()))
    return out


def excluir_backup(run):
    """Apaga os arquivos de um backup e o registro dele. Retorna a lista de erros."""
    erros = []
    for it in run["itens"]:
        if not _pasta_item_segura(it.get("pasta")):
            erros.append(f"{it.get('pasta')}: item ignorado por segurança")
            continue
        alvo = lp(os.path.join(run["pasta_jogo"], it["pasta"]))
        try:
            shutil.rmtree(alvo) if os.path.isdir(alvo) else os.remove(alvo)
        except FileNotFoundError:
            pass
        except OSError as e:
            erros.append(f"{alvo}: {e}")
    with _TRAVA_REGISTRO:
        try:
            dados = _ler_backups(run["pasta_jogo"], para_gravar=True)
        except RegistroIlegivel as e:
            # os arquivos já saíram; o registro velho só lista itens que não existem mais (a lista os ignora)
            log_error(f"backup excluído, mas o registro não foi atualizado: {e}")
            dados = {}
        if dados:
            dados["backups"] = [b for b in dados.get("backups", []) if b["id"] != run["id"]]
            try:
                if dados["backups"]:
                    _gravar_backups(run["pasta_jogo"], dados)
                else:
                    Path(run["pasta_jogo"], BACKUP_META).unlink(missing_ok=True)
            except OSError as e:
                erros.append(str(e))
    try:
        os.rmdir(run["pasta_jogo"])  # só remove se ficou vazia
    except OSError:
        pass
    log_info(f"backup excluído: {run['jogo']} ({run['data']}), {len(erros)} erro(s)")
    return erros


# --------------------------------------------------------------------------- #
# Jogo aberto? Backup automático ao fechar
# --------------------------------------------------------------------------- #
def processos_em_execucao():
    """Caminhos dos executáveis em execução (normalizados)."""
    try:
        import psutil

        out = []
        for pr in psutil.process_iter(["exe"]):
            exe = pr.info.get("exe")
            if exe:
                out.append(os.path.normcase(exe))
        return out
    except Exception:  # noqa: BLE001  (sem psutil, ou falha: usa o PowerShell)
        pass
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             "Get-Process | Where-Object { $_.Path } | ForEach-Object { $_.Path }"],
            capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW,
        )
        return [os.path.normcase(x.strip()) for x in r.stdout.splitlines() if x.strip()]
    except Exception:  # noqa: BLE001
        return []


def bases_do_jogo(jogo, appid, pasta="", ctx=None):
    """Pastas de instalação conhecidas do jogo (a informada + as achadas nas lojas)."""
    entry = find_entry(cached_index(), jogo, appid)
    ctx = ctx or store_context()
    return [b for b in ([pasta] if pasta else []) + (base_candidates(entry, ctx) if entry else []) if b]


def jogo_em_execucao(bases, procs=None):
    """Executáveis em execução que estão dentro de alguma pasta de instalação do jogo."""
    procs = processos_em_execucao() if procs is None else procs
    achados = []
    for b in bases:
        pref = os.path.normcase(os.path.normpath(b)).rstrip("\\/") + os.sep
        achados += [x for x in procs if x.startswith(pref)]
    return sorted(set(achados))


LAUNCHERS = {
    "steam.exe": "Steam", "steamwebhelper.exe": "Steam", "ubisoftconnect.exe": "Ubisoft Connect", "upc.exe": "Ubisoft Connect",
    "epicgameslauncher.exe": "Epic Games", "galaxyclient.exe": "GOG Galaxy", "battle.net.exe": "Battle.net",
    "eadesktop.exe": "EA app", "origin.exe": "Origin",
}


def launchers_abertos(procs=None):
    """Nomes das lojas/launchers que estão abertos agora (a nuvem deles pode sobrescrever um save restaurado)."""
    procs = processos_em_execucao() if procs is None else procs
    return sorted({LAUNCHERS[os.path.basename(x)] for x in procs if os.path.basename(x) in LAUNCHERS})


def esperar_save_estavel(caminhos, calma=5, maximo=90, cancelar=None, dormir=time.sleep, relogio=time.time):
    """
    Espera o save parar de mudar antes de um backup periódico (o jogo pode estar gravando naquele instante).
    Estável = nada mudou entre duas olhadas seguidas E o arquivo mais novo tem pelo menos 'calma' segundos.
    Retorna True quando estável, False se continuar mudando até 'maximo' segundos (o backup é adiado).
    """
    pastas = [p for p in caminhos if p and not is_reg(p)]
    if not pastas:
        return True
    inicio, anterior = relogio(), None
    while True:
        if cancelar is not None and cancelar():
            return False
        try:
            atual = [assinatura(p) for p in pastas]
            recente = max((latest_mtime(p) or 0) for p in pastas)
        except Exception:  # noqa: BLE001  (arquivo sumindo/sendo trocado no meio da leitura = ainda gravando)
            atual, recente = None, relogio()
        if atual is not None and atual == anterior and relogio() - recente >= calma:
            return True
        if relogio() - inicio >= maximo:
            return False
        anterior = atual
        dormir(calma)


class InstanciaUnica:
    """
    Garante uma só cópia do programa aberta por pasta de instalação (Windows: mutex + evento com nome).
    A segunda cópia avisa a primeira para mostrar a janela e fecha.
    """
    ERRO_JA_EXISTE = 183

    def __init__(self, pasta=None):
        chave = hashlib.sha1(os.path.normcase(os.path.abspath(pasta or app_root())).encode("utf-8")).hexdigest()[:16]
        self.nome_mutex = f"Local\\{APP_SLUG}-{chave}"
        self.nome_evento = f"Local\\{APP_SLUG}-{chave}-mostrar"
        self._mutex = None
        self._evento = None
        self._parar = threading.Event()

    def _k32(self):
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.restype = wintypes.HANDLE
        k.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
        k.CreateEventW.restype = wintypes.HANDLE
        k.CreateEventW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
        k.OpenEventW.restype = wintypes.HANDLE
        k.OpenEventW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
        k.SetEvent.argtypes = (wintypes.HANDLE,)
        k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k.WaitForSingleObject.restype = wintypes.DWORD
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        return ctypes, k

    def adquirir(self):
        """True se esta é a única cópia aberta (ou se não deu para saber: nunca impede o programa de abrir)."""
        if os.name != "nt":
            return True
        try:
            ctypes, k = self._k32()
            h = k.CreateMutexW(None, False, self.nome_mutex)
            erro = ctypes.get_last_error()
            if not h:
                return True
            if erro == self.ERRO_JA_EXISTE:
                k.CloseHandle(h)
                return False
            self._mutex = h
            self._evento = k.CreateEventW(None, False, False, self.nome_evento)  # reset automático
            return True
        except Exception as e:  # noqa: BLE001
            log_error(f"instância única indisponível: {e}")
            return True

    def pedir_para_mostrar(self):
        """Chamado pela segunda cópia: pede à primeira para mostrar a janela."""
        if os.name != "nt":
            return False
        try:
            _ctypes, k = self._k32()
            h = k.OpenEventW(0x0002, False, self.nome_evento)  # EVENT_MODIFY_STATE
            if not h:
                return False
            k.SetEvent(h)
            k.CloseHandle(h)
            return True
        except Exception:  # noqa: BLE001
            return False

    def esperar_pedidos(self, ao_pedir):
        """Na primeira cópia: chama ao_pedir() (em outra thread) sempre que outra cópia tentar abrir."""
        if os.name != "nt" or not self._evento:
            return

        def loop():
            _ctypes, k = self._k32()
            while not self._parar.is_set():
                if k.WaitForSingleObject(self._evento, 1000) == 0:  # WAIT_OBJECT_0
                    try:
                        ao_pedir()
                    except Exception:  # noqa: BLE001
                        log_error("falha ao mostrar a janela a pedido de outra cópia", exc=True)

        threading.Thread(target=loop, daemon=True).start()

    def liberar(self):
        self._parar.set()


class Vigia(threading.Thread):
    """
    Observa os processos. Chama ao_fechar(jogo) quando um jogo vigiado deixa de estar aberto e, se o backup
    periódico estiver ativo para o jogo, ao_periodico(jogo) a cada N minutos enquanto ele está aberto.
    """

    def __init__(self, obter_jogos, ao_fechar, intervalo=15, obter_periodico=None, ao_periodico=None, anterior=None):
        super().__init__(daemon=True)
        self.obter_jogos, self.ao_fechar, self.intervalo = obter_jogos, ao_fechar, intervalo
        self.obter_periodico, self.ao_periodico = obter_periodico, ao_periodico
        self._parar = threading.Event()
        self._estado = {}  # (jogo, appid) -> [estava_aberto, verificações_seguidas_fechado]
        self._ultimo = {}  # (jogo, appid) -> instante do último backup periódico
        self._sessao = {}  # (jogo, appid) -> id da sessão de jogo atual (de quando o jogo abriu até fechar)
        if anterior is not None:  # vigia reiniciado (configurações salvas): continua de onde o anterior parou
            self._estado = {k: list(v) for k, v in anterior._estado.items()}
            self._ultimo = dict(anterior._ultimo)
            self._sessao = dict(anterior._sessao)

    def parar(self):
        self._parar.set()

    def verificar(self, procs=None, ctx=None, agora=None):
        jogos = self.obter_jogos()
        if not jogos:
            return
        procs = processos_em_execucao() if procs is None else procs
        ctx = ctx or store_context()
        agora = time.time() if agora is None else agora
        ativo, minutos = (self.obter_periodico() if self.obter_periodico else (False, 0))
        for g in jogos:
            chave = (g["jogo"], str(g.get("appid") or ""))
            bases = bases_do_jogo(g["jogo"], g.get("appid"), g.get("pasta", ""), ctx)
            if not bases:
                continue
            est = self._estado.setdefault(chave, [False, 0])
            if jogo_em_execucao(bases, procs):
                if not est[0]:
                    self._ultimo[chave] = agora  # acabou de abrir: o 1º periódico vem daqui a N minutos
                    self._sessao[chave] = f"{chave[0]}|{chave[1]}|{datetime.fromtimestamp(agora):%Y-%m-%d_%H-%M-%S}"
                est[0], est[1] = True, 0
                if ativo and g.get("periodico") and self.ao_periodico and agora - self._ultimo.get(chave, agora) >= minutos * 60:
                    self._ultimo[chave] = agora
                    log_info(f"backup periódico: {g['jogo']}")
                    try:
                        self.ao_periodico(dict(g, _sessao=self._sessao.get(chave, "")))
                    except Exception:  # noqa: BLE001
                        log_error("falha no backup periódico", exc=True)
            elif est[0]:
                est[1] += 1
                if est[1] >= 2:  # confirma duas vezes seguidas, para não confundir com uma troca de processo
                    est[0], est[1] = False, 0
                    self._ultimo.pop(chave, None)
                    self._sessao.pop(chave, None)
                    log_info(f"jogo fechado: {g['jogo']}")
                    try:
                        self.ao_fechar(g)
                    except Exception:  # noqa: BLE001
                        log_error("falha no backup automático", exc=True)

    def run(self):
        while not self._parar.is_set():
            try:
                self.verificar()
            except Exception:  # noqa: BLE001
                log_error("falha ao verificar os processos", exc=True)
            self._parar.wait(self.intervalo)


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = APP_SLUG
RUN_NAME_ANTIGO = "LocalizadorDeSaves"  # nome da entrada antes da mudança de nome; é removida ao ligar/desligar


def comando_programa():
    """Linha de comando que abre este programa (script .pyw com pythonw, ou o .exe)."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    exe = sys.executable
    if os.path.basename(exe).lower() == "python.exe":
        pw = os.path.join(os.path.dirname(exe), "pythonw.exe")
        if os.path.exists(pw):
            exe = pw
    return f'"{exe}" "{os.path.join(app_root(), "savefinder_gui.pyw")}"'


def iniciar_com_windows_ativo():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            return bool(winreg.QueryValueEx(k, RUN_NAME)[0])
    except (ImportError, OSError):
        return False


def definir_iniciar_com_windows(ativo):
    """Liga ou desliga a inicialização junto com o Windows (só para o usuário atual). Retorna (ok, mensagem)."""
    try:
        import winreg
    except ImportError:
        return False, T("isso só funciona no Windows")
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            try:
                winreg.DeleteValue(k, RUN_NAME_ANTIGO)
            except OSError:
                pass
            if ativo:
                winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, comando_programa() + " --bandeja")
            else:
                try:
                    winreg.DeleteValue(k, RUN_NAME)
                except FileNotFoundError:
                    pass
        return True, ""
    except OSError as e:
        log_error(f"iniciar com o Windows: {e}")
        return False, str(e)


# --------------------------------------------------------------------------- #
# Instalação (feita pelo instalador.py) e desinstalação
# --------------------------------------------------------------------------- #
_RE_CHAVE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def info_instalacao(pasta=None):
    """Conteúdo do instalacao.json da pasta (None se esta cópia não foi instalada pelo instalador)."""
    try:
        with open(os.path.join(pasta or app_root(), INSTALL_INFO), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def sincronizar_versao_instalada():
    """Depois de atualizar pelo botão, corrige a versão mostrada em Aplicativos instalados."""
    info = info_instalacao()
    if not info or info.get("versao") == APP_VERSION or not getattr(sys, "frozen", False):
        return False
    chave = str(info.get("chave_registro") or "")
    if not _RE_CHAVE.match(chave):
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY + "\\" + chave, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        info["versao"] = APP_VERSION
        arq = os.path.join(app_root(), INSTALL_INFO)
        Path(arq + ".tmp").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(arq + ".tmp", arq)
        log_info(f"versão instalada atualizada para {APP_VERSION}")
        return True
    except (ImportError, OSError) as e:
        log_error(f"não consegui atualizar a versão em Aplicativos instalados: {e}")
        return False


def processos_do_exe(exe, ignorar_pid=None):
    """Quantos processos estão rodando ESTE .exe (pelo caminho). -1 se não deu para saber."""
    if os.name != "nt":
        return 0
    import base64
    q = lambda t: "'" + str(t).replace("'", "''") + "'"
    script = (f"@(Get-Process -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -eq {q(os.path.abspath(exe))}"
              + (f" -and $_.Id -ne {int(ignorar_pid)}" if ignorar_pid else "") + " }).Count")
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand",
                            base64.b64encode(script.encode("utf-16-le")).decode("ascii")],
                           creationflags=NO_WINDOW, capture_output=True, text=True, timeout=30)
        return int((r.stdout or "").strip().splitlines()[-1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return -1


def _item_simples(nome):
    """Só aceita nomes diretos da pasta do programa (sem barras, dois-pontos ou "..")."""
    nome = str(nome or "")
    return bool(nome) and nome not in (".", "..") and not re.search(r'[\\/:*?"<>|]', nome) \
        and nome not in USER_FILES and nome != BACKUP_DIR_NAME and nome != INSTALL_INFO


def apagar_backups(pasta):
    """Apaga só as pastas de jogos que têm backups.json (as que o programa criou) e a pasta, se ficar vazia."""
    apagadas = 0
    try:
        nomes = os.listdir(pasta)
    except OSError:
        return 0
    for n in nomes:
        p = os.path.join(pasta, n)
        if os.path.isdir(p) and not os.path.islink(p) and os.path.isfile(os.path.join(p, "backups.json")):
            shutil.rmtree(p, ignore_errors=True)
            apagadas += 1
    try:
        os.rmdir(pasta)
    except OSError:
        pass
    return apagadas


def montar_script_desinstalacao(pasta, itens, apagar_dados, pid):
    """Texto do .bat que espera o desinstalador fechar e apaga os arquivos do programa (e se pedido, os dados)."""
    q = lambda p: f'"{_bat_q(p)}"'
    L = ["@echo off", "chcp 65001 >nul", "set /a N=0", ":espera",
         f'tasklist /FI "PID eq {pid}" /FO CSV /NH > "%TEMP%\\{APP_SLUG}-desinstalar-pid.txt" 2>nul',
         f'find ",""{pid}"","  "%TEMP%\\{APP_SLUG}-desinstalar-pid.txt" >nul 2>nul',
         "if errorlevel 1 goto pronto", "set /a N+=1", "if %N% GEQ 60 goto pronto",
         "timeout /t 1 /nobreak >nul", "goto espera", ":pronto", "timeout /t 1 /nobreak >nul",
         f'del /f /q "%TEMP%\\{APP_SLUG}-desinstalar-pid.txt" >nul 2>nul']
    for n in itens:
        alvo = os.path.join(pasta, n)
        # pasta: o rmdir apaga; arquivo: o rmdir falha em silêncio e o del apaga
        L += [f"rmdir /s /q {q(alvo)} >nul 2>nul", f"del /f /q {q(alvo)} >nul 2>nul"]
    extras = [INSTALL_INFO] + (list(USER_FILES) + [f + ".tmp" for f in USER_FILES] if apagar_dados else [])
    for n in extras:
        L.append(f"del /f /q {q(os.path.join(pasta, n))} >nul 2>nul")
    L += [f"rd {q(os.path.join(pasta, BACKUP_DIR_NAME))} >nul 2>nul", f"rd {q(pasta)} >nul 2>nul",
          '(goto) 2>nul & del /f /q "%~f0"']
    return "\r\n".join(L) + "\r\n"


def desinstalar(pasta=None, apagar_dados=False):
    """
    Remove atalhos, a entrada em Aplicativos instalados e a inicialização com o Windows; com apagar_dados também os
    backups (só as pastas que o programa criou) e as configurações. Os arquivos do programa são apagados por um .bat
    depois que este processo fecha. O chamador precisa FECHAR o programa em seguida.
    """
    if os.name != "nt":
        raise RuntimeError(T("isso só funciona no Windows"))
    pasta = os.path.abspath(pasta or app_root())
    info = info_instalacao(pasta)
    if not info:
        raise RuntimeError(T("Esta cópia não foi instalada pelo instalador. Para removê-la, basta apagar a pasta {0}.", pasta))
    pasta_bk = ""
    if apagar_dados:
        try:
            with open(os.path.join(pasta, "configuracoes.json"), encoding="utf-8") as f:
                pasta_bk = str(json.load(f).get("pasta_backups") or "").strip()
        except (OSError, ValueError, AttributeError):
            pasta_bk = ""
        pasta_bk = pasta_bk or os.path.join(pasta, BACKUP_DIR_NAME)
    for lnk in info.get("atalhos", []):
        lnk = str(lnk)
        if lnk.lower().endswith(".lnk") and os.path.isfile(lnk):
            try:
                os.remove(lnk)
            except OSError as e:
                log_error(f"atalho {lnk}: {e}")
    chave = str(info.get("chave_registro") or "")
    if _RE_CHAVE.match(chave):
        try:
            import winreg
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY + "\\" + chave)
        except (ImportError, OSError):
            pass
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            cmd = str(winreg.QueryValueEx(k, RUN_NAME)[0])
        if os.path.normcase(pasta) in os.path.normcase(cmd):
            definir_iniciar_com_windows(False)
    except (ImportError, OSError):
        pass
    if apagar_dados:
        n = apagar_backups(pasta_bk)
        log_info(f"desinstalação: {n} pasta(s) de backup apagada(s) em {pasta_bk}")
    itens = [n for n in info.get("arquivos", []) if _item_simples(n)]
    logging.shutdown()  # solta o savefinder.log para o .bat poder apagá-lo
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    bat = CACHE_DIR / "desinstalar.bat"
    bat.write_text(montar_script_desinstalacao(pasta, itens, apagar_dados, os.getpid()), encoding="utf-8", newline="")
    subprocess.Popen(["cmd.exe", "/c", str(bat)], creationflags=NO_WINDOW | 0x00000200,
                     close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


# --------------------------------------------------------------------------- #
# Diagnóstico e autoteste
# --------------------------------------------------------------------------- #
def _gravavel(pasta):
    try:
        os.makedirs(lp(pasta), exist_ok=True)
        arq = os.path.join(pasta, f".teste_{os.getpid()}.tmp")
        with open(lp(arq), "w") as f:
            f.write("x")
        os.remove(lp(arq))
        return True
    except OSError:
        return False


# --------------------------------------------------------------------------- #
# Atualização do próprio programa (GitHub Releases)
# --------------------------------------------------------------------------- #
UPDATE_DIR = CACHE_DIR / "atualizacao"
CODE_FILES = ("savefinder.py", "savefinder_gui.pyw", "idiomas.py", EMBEDDED_NAME, ICONE_NOME)  # o que a versão em Python substitui
USER_FILES = ("configuracoes.json", "jogos_personalizados.json", "savefinder.log")  # nunca são tocados
INSTALL_INFO = "instalacao.json"  # criado pelo instalador: o que foi instalado (para desinstalar e atualizar a versão)
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
UPDATE_HOSTS = ("api.github.com", "github.com", "codeload.github.com")


def _update_url_ok(url):
    """Só aceita https e os servidores do GitHub (inclui o armazenamento dos arquivos das releases)."""
    u = urllib.parse.urlparse(url)
    h = (u.hostname or "").lower()
    return u.scheme == "https" and (h in UPDATE_HOSTS or h.endswith(".githubusercontent.com"))


def _version_tuple(v):
    nums = [int(n) for n in re.findall(r"\d+", str(v))[:4]]
    return tuple(nums + [0] * (4 - len(nums)))


# --------------------------------------------------------------------------- #
# Assinatura digital das atualizações (Ed25519, RFC 8032) - sem depender de bibliotecas externas
# A chave privada fica só com o autor; o programa guarda apenas a chave pública (CHAVE_PUBLICA_UPDATE).
# --------------------------------------------------------------------------- #
_ED_P = 2 ** 255 - 19
_ED_Q = 2 ** 252 + 27742317777372353535851937790883648493
_ED_D = -121665 * pow(121666, _ED_P - 2, _ED_P) % _ED_P
_ED_I = pow(2, (_ED_P - 1) // 4, _ED_P)


def _ed_inv(x):
    return pow(x, _ED_P - 2, _ED_P)


def _ed_xrecover(y):
    xx = (y * y - 1) * _ed_inv(_ED_D * y * y + 1) % _ED_P
    x = pow(xx, (_ED_P + 3) // 8, _ED_P)
    if (x * x - xx) % _ED_P:
        x = x * _ED_I % _ED_P
    if (x * x - xx) % _ED_P:
        return None
    return x


def _ed_add(P1, P2):
    (x1, y1, z1, t1), (x2, y2, z2, t2) = P1, P2
    a, b = (y1 - x1) * (y2 - x2) % _ED_P, (y1 + x1) * (y2 + x2) % _ED_P
    c, d = t1 * 2 * _ED_D * t2 % _ED_P, z1 * 2 * z2 % _ED_P
    e, f, g, h = b - a, d - c, d + c, b + a
    return (e * f % _ED_P, g * h % _ED_P, f * g % _ED_P, e * h % _ED_P)


def _ed_mul(k, P):
    Q = (0, 1, 1, 0)
    for bit in bin(k)[2:] if k else "":
        Q = _ed_add(Q, Q)
        if bit == "1":
            Q = _ed_add(Q, P)
    return Q


def _ed_eq(P1, P2):
    return (P1[0] * P2[2] - P2[0] * P1[2]) % _ED_P == 0 and (P1[1] * P2[2] - P2[1] * P1[2]) % _ED_P == 0


def _ed_enc(P):
    zi = _ed_inv(P[2])
    x, y = P[0] * zi % _ED_P, P[1] * zi % _ED_P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _ed_dec(s):
    v = int.from_bytes(s, "little")
    y, sinal = v & ((1 << 255) - 1), v >> 255
    if y >= _ED_P:
        return None
    x = _ed_xrecover(y)
    if x is None or (x == 0 and sinal):
        return None
    if (x & 1) != sinal:
        x = _ED_P - x
    return (x, y, 1, x * y % _ED_P)


_ED_BY = 4 * _ed_inv(5) % _ED_P
_ED_BX = _ed_xrecover(_ED_BY)
_ED_B = ((_ED_BX if _ED_BX % 2 == 0 else _ED_P - _ED_BX), _ED_BY, 1, 0)
_ED_B = (_ED_B[0], _ED_B[1], 1, _ED_B[0] * _ED_B[1] % _ED_P)


def _ed_h(*partes):
    return int.from_bytes(hashlib.sha512(b"".join(partes)).digest(), "little")


def ed25519_chave_publica(seed):
    a = int.from_bytes(hashlib.sha512(seed).digest()[:32], "little")
    a = (a & ((1 << 254) - 8)) | (1 << 254)
    return _ed_enc(_ed_mul(a, _ED_B))


def ed25519_assinar(seed, msg):
    h = hashlib.sha512(seed).digest()
    a = (int.from_bytes(h[:32], "little") & ((1 << 254) - 8)) | (1 << 254)
    pub = _ed_enc(_ed_mul(a, _ED_B))
    r = _ed_h(h[32:], msg) % _ED_Q
    R = _ed_enc(_ed_mul(r, _ED_B))
    S = (r + _ed_h(R, pub, msg) % _ED_Q * a) % _ED_Q
    return R + S.to_bytes(32, "little")


def ed25519_verificar(pub, msg, sig):
    if len(pub) != 32 or len(sig) != 64:
        return False
    A, R = _ed_dec(pub), _ed_dec(sig[:32])
    S = int.from_bytes(sig[32:], "little")
    if A is None or R is None or S >= _ED_Q:
        return False
    h = _ed_h(sig[:32], pub, msg) % _ED_Q
    return _ed_eq(_ed_mul(S, _ED_B), _ed_add(R, _ed_mul(h, A)))


def mensagem_assinatura(versao, nome, sha256):
    """O que o autor assina: versão + nome do arquivo + SHA-256. Amarrar a versão impede reaproveitar uma release antiga."""
    return f"{APP_SLUG}|{versao}|{nome}|{sha256}".encode("utf-8")


def _conferir_assinatura(info, caminho):
    """Confere a assinatura (.sig) do pacote baixado. Retorna "ok" ou "sem_chave"; levanta RuntimeError se não confere."""
    if not CHAVE_PUBLICA_UPDATE:
        return "sem_chave"
    try:
        pub = bytes.fromhex(CHAVE_PUBLICA_UPDATE)
        if len(pub) != 32:
            raise ValueError
    except ValueError:
        raise RuntimeError(T("a chave pública de atualização gravada no programa é inválida")) from None
    if not info.get("sig_url"):
        raise RuntimeError(T('a versão {0} não tem assinatura (.sig); por segurança não instalei', info.get("versao", "")))
    req = urllib.request.Request(info["sig_url"], headers={"User-Agent": "savefinder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        if not _update_url_ok(r.geturl()):
            raise RuntimeError(T("o download foi redirecionado para um endereço inesperado"))
        texto = r.read(2048).decode("ascii", "ignore").strip()
    try:
        sig = bytes.fromhex(texto)
    except ValueError:
        raise RuntimeError(T("a assinatura da atualização está em formato inválido")) from None
    msg = mensagem_assinatura(info.get("versao", ""), info["nome"], _sha256_file(caminho))
    if not ed25519_verificar(pub, msg, sig):
        raise RuntimeError(T("a assinatura digital da atualização não confere; por segurança não instalei"))
    return "ok"


_REPO_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}$")


def url_projeto():
    """Endereço da página do projeto no GitHub, ou "" se GITHUB_REPO não estiver preenchido (ou for inválido)."""
    return f"https://github.com/{GITHUB_REPO}" if _REPO_RE.match(GITHUB_REPO or "") else ""


def autor_projeto():
    """Nome de usuário no GitHub (parte antes da barra de GITHUB_REPO), ou "" se não configurado."""
    return GITHUB_REPO.split("/")[0] if url_projeto() else ""


def check_update():
    """
    Consulta a última release publicada no GitHub. Retorna um dict com 'estado':
    "nova" | "em_dia" | "sem_repo" | "sem_release" | "erro" (+ versao, atual, notas, pagina, url, nome, tamanho, sha256).
    """
    res = {"estado": "erro", "atual": APP_VERSION, "erro": ""}
    if not GITHUB_REPO or "/" not in GITHUB_REPO:
        res["estado"] = "sem_repo"
        return res
    api = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    try:
        req = urllib.request.Request(api, headers={"User-Agent": "savefinder", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            res["estado"] = "sem_release"
        elif e.code in (403, 429):
            res["erro"] = T("o GitHub limitou as consultas por agora; tente de novo daqui a alguns minutos")
        else:
            res["erro"] = T('o GitHub respondeu HTTP {0}', e.code)
        return res
    except Exception as e:  # noqa: BLE001
        res["erro"] = T('sem conexão ou GitHub indisponível ({0})', e)
        return res
    tag = str(data.get("tag_name") or "")
    _mv = re.search(r"\d+(?:\.\d+)+", tag)
    res.update(versao=_mv.group(0) if _mv else tag.lstrip("vV"), notas=(data.get("body") or "").strip()[:1500], pagina=data.get("html_url") or "")
    if _version_tuple(tag) <= _version_tuple(APP_VERSION):
        res["estado"] = "em_dia"
        return res
    assets = [a for a in data.get("assets", []) if str(a.get("name", "")).lower().endswith(".zip")]
    frozen = getattr(sys, "frozen", False)
    if frozen:
        # pacote do Windows: o zip que NÃO é o do código-fonte
        cand = [a for a in assets if not re.search(r"fonte|source|src", a["name"], re.I)]
        cand.sort(key=lambda a: APP_SLUG.lower() not in a["name"].lower().replace(" ", "").replace("_", "").replace("-", ""))
    else:
        cand = [a for a in assets if re.search(r"fonte|source|src", a["name"], re.I)]
    if cand:
        a = cand[0]
        dig = str(a.get("digest") or "")
        sigs = [x for x in data.get("assets", []) if x.get("name") == a["name"] + ".sig"]
        res.update(url=a.get("browser_download_url") or "", nome=a["name"], tamanho=a.get("size") or 0,
                   sha256=dig.split(":", 1)[1].lower() if dig.lower().startswith("sha256:") else "",
                   sig_url=(sigs[0].get("browser_download_url") or "") if sigs else "")
        if CHAVE_PUBLICA_UPDATE and not res["sig_url"]:
            res["erro"] = T('a versão {0} não tem assinatura (.sig); por segurança não instalei', res["versao"])
            return res
        if res["sig_url"] and not _update_url_ok(res["sig_url"]):
            res["erro"] = T("endereço de download inesperado; por segurança não baixei")
            return res
    elif not frozen and data.get("zipball_url") and not CHAVE_PUBLICA_UPDATE:  # código-fonte automático do GitHub (sem assinatura)
        res.update(url=data["zipball_url"], nome=f"fonte-{tag}.zip", tamanho=0, sha256="", sig_url="")
    else:
        res["erro"] = T('a versão {0} não tem o pacote para {1}', tag, 'Windows (.exe)' if frozen else 'baixar')
        return res
    if not _update_url_ok(res["url"]):
        res["erro"] = T("endereço de download inesperado; por segurança não baixei")
        return res
    res["estado"] = "nova"
    return res


def download_update(info, progresso=None):
    """Baixa o pacote da versão nova e confere tamanho/SHA-256 quando o GitHub informa. Retorna o caminho do .zip."""
    if info.get("estado") != "nova" or not info.get("nome"):
        raise RuntimeError(info.get("erro") or T("não há atualização para baixar"))
    UPDATE_DIR.mkdir(parents=True, exist_ok=True)
    nome = re.sub(r"[^\w.\- ]", "_", info["nome"])
    dest = UPDATE_DIR / nome
    part = dest.with_suffix(dest.suffix + ".part")

    def valido(f):
        if not zipfile.is_zipfile(f):
            return False
        if info.get("sha256") and _sha256_file(f) != info["sha256"]:
            return False
        return not info.get("tamanho") or os.path.getsize(f) == info["tamanho"]

    if dest.exists() and valido(dest):  # já baixado antes (a assinatura é conferida de novo)
        try:
            info["assinatura"] = _conferir_assinatura(info, dest)
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        return str(dest)
    req = urllib.request.Request(info["url"], headers={"User-Agent": "savefinder"})
    with urllib.request.urlopen(req, timeout=60) as r:
        if not _update_url_ok(r.geturl()):
            raise RuntimeError(T("o download foi redirecionado para um endereço inesperado"))
        total = int(r.headers.get("Content-Length") or info.get("tamanho") or 0)
        feito = 0
        with open(part, "wb") as f:
            while True:
                bloco = r.read(256 * 1024)
                if not bloco:
                    break
                f.write(bloco)
                feito += len(bloco)
                if progresso and total:
                    progresso(feito, total)
    if not valido(part):
        part.unlink(missing_ok=True)
        raise RuntimeError(T("o arquivo baixado está incompleto ou não confere com o publicado"))
    os.replace(part, dest)
    try:
        info["assinatura"] = _conferir_assinatura(info, dest)
    except Exception:
        dest.unlink(missing_ok=True)  # pacote que não confere nunca fica guardado
        raise
    return str(dest)


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def prepare_update(zip_path):
    """Extrai o pacote com segurança e valida. Retorna a pasta com os arquivos novos, pronta para instalar."""
    pasta = UPDATE_DIR / "novo"
    if pasta.exists():
        shutil.rmtree(pasta, ignore_errors=True)
    pasta.mkdir(parents=True)
    raiz_ok = os.path.realpath(pasta)
    with zipfile.ZipFile(zip_path) as z:
        for m in z.infolist():
            alvo = os.path.realpath(os.path.join(pasta, m.filename))
            if alvo != raiz_ok and not alvo.startswith(raiz_ok + os.sep):
                raise RuntimeError(T("pacote inválido (caminho suspeito dentro do .zip)"))
        z.extractall(pasta)
    frozen = getattr(sys, "frozen", False)
    alvo_nome = os.path.basename(sys.executable) if frozen else "savefinder.py"
    for dirpath, _dirs, files in os.walk(pasta):
        if alvo_nome in files and (frozen or "savefinder_gui.pyw" in files):
            raiz = dirpath
            break
    else:
        raise RuntimeError(T('pacote inválido: não encontrei {0} dentro dele', alvo_nome))
    if not frozen:  # confere a sintaxe antes de substituir qualquer coisa
        for nome in ("savefinder.py", "savefinder_gui.pyw"):
            with open(os.path.join(raiz, nome), encoding="utf-8") as f:
                compile(f.read(), nome, "exec")
    return raiz


def pode_instalar_update():
    """(ok, motivo): confere se esta cópia do programa pode ser atualizada sozinha."""
    if os.name != "nt":
        return False, T("a instalação automática só funciona no Windows")
    if not getattr(sys, "frozen", False) and os.path.isdir(os.path.join(app_root(), ".git")):
        return False, T("esta pasta é um clone do Git; atualize com \"git pull\"")
    if not _gravavel(app_root()):
        return False, T('sem permissão para gravar em {0} (se estiver em Program Files, mova o programa para outra pasta)', app_root())
    return True, ""


def _bat_q(txt):
    return str(txt).replace("%", "%%")


def montar_script_atualizacao(raiz_nova, pid=None):
    """Gera o texto do .bat que espera o programa fechar, troca os arquivos e abre de novo (com volta atrás se falhar)."""
    frozen = getattr(sys, "frozen", False)
    dst = app_root()
    bk = UPDATE_DIR / "anterior"
    pid = pid or os.getpid()
    excl_dirs = [os.path.join(dst, "Meus Saves")]
    try:
        b = backup_base()
        if os.path.normcase(os.path.abspath(b)).startswith(os.path.normcase(os.path.abspath(dst)) + os.sep):
            excl_dirs.append(b)
    except Exception:  # noqa: BLE001
        pass
    xd = " ".join(f'"{_bat_q(d)}"' for d in excl_dirs)
    xf = " ".join(USER_FILES)
    L = ["@echo off", "chcp 65001 >nul", f'set "LOG={_bat_q(UPDATE_DIR / "atualizacao.log")}"',
         'echo [%date% %time%] iniciando a atualizacao > "%LOG%"',
         "set /a N=0", ":espera",
         f'tasklist /FI "PID eq {pid}" /FO CSV /NH > "{_bat_q(UPDATE_DIR / "pid.txt")}" 2>nul',
         f'find ",""{pid}"","  "{_bat_q(UPDATE_DIR / "pid.txt")}" >nul 2>nul',
         "if errorlevel 1 goto pronto", "set /a N+=1", "if %N% GEQ 90 goto falhou_espera",
         "timeout /t 1 /nobreak >nul", "goto espera", ":pronto", "timeout /t 1 /nobreak >nul"]
    if frozen:
        L += [f'if exist "{_bat_q(bk)}" rmdir /s /q "{_bat_q(bk)}"',
              f'robocopy "{_bat_q(dst)}" "{_bat_q(bk)}" /E /XD {xd} /XF {xf} /R:2 /W:1 /NFL /NDL /NJH /NJS >> "%LOG%" 2>&1',
              "if errorlevel 8 goto falhou",
              f'robocopy "{_bat_q(raiz_nova)}" "{_bat_q(dst)}" /E /XF {xf} /R:5 /W:2 /NFL /NDL /NJH /NJS >> "%LOG%" 2>&1',
              "if errorlevel 8 goto desfazer"]
        abrir = f'start "" "{_bat_q(sys.executable)}"'
    else:
        L += [f'if not exist "{_bat_q(UPDATE_DIR / "anterior")}" mkdir "{_bat_q(UPDATE_DIR / "anterior")}"']
        for nome in CODE_FILES:
            L += [f'if exist "{_bat_q(os.path.join(dst, nome))}" copy /y "{_bat_q(os.path.join(dst, nome))}" "{_bat_q(bk)}\\" >nul']
        for nome in CODE_FILES:
            L += [f'if exist "{_bat_q(os.path.join(raiz_nova, nome))}" (copy /y "{_bat_q(os.path.join(raiz_nova, nome))}" "{_bat_q(os.path.join(dst, nome))}" >nul || goto desfazer)']
        py = sys.executable
        pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
        abrir = f'start "" "{_bat_q(pyw if os.path.exists(pyw) else py)}" "{_bat_q(os.path.join(dst, "savefinder_gui.pyw"))}"'
    L += ['echo atualizacao concluida >> "%LOG%"', abrir, "goto fim",
          ":desfazer", 'echo falhou ao copiar; voltando a versao anterior >> "%LOG%"']
    if frozen:
        L.append(f'robocopy "{_bat_q(bk)}" "{_bat_q(dst)}" /E /XF {xf} /R:5 /W:2 /NFL /NDL /NJH /NJS >> "%LOG%" 2>&1')
    else:
        for nome in CODE_FILES:
            L.append(f'if exist "{_bat_q(os.path.join(bk, nome))}" copy /y "{_bat_q(os.path.join(bk, nome))}" "{_bat_q(os.path.join(dst, nome))}" >nul')
    L += [abrir, "goto fim", ":falhou", 'echo nao consegui guardar a versao anterior; nada foi alterado >> "%LOG%"', abrir, "goto fim",
          ":falhou_espera", 'echo o programa nao fechou a tempo; nada foi alterado >> "%LOG%"', ":fim", "exit /b 0"]
    return "\r\n".join(L) + "\r\n"


def aplicar_update(raiz_nova):
    """Grava o .bat e o dispara separado do programa. Depois disso o chamador precisa FECHAR o programa."""
    ok, motivo = pode_instalar_update()
    if not ok:
        raise RuntimeError(motivo)
    UPDATE_DIR.mkdir(parents=True, exist_ok=True)
    bat = UPDATE_DIR / "atualizar.bat"
    bat.write_text(montar_script_atualizacao(raiz_nova), encoding="utf-8", newline="")
    # CREATE_NO_WINDOW + novo grupo de processos. NÃO usar DETACHED_PROCESS: sem console, cada tasklist/find do .bat abre uma janela preta.
    subprocess.Popen(["cmd.exe", "/c", str(bat)], creationflags=NO_WINDOW | 0x00000200,
                     close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    log_info(f"atualização iniciada a partir de {raiz_nova}")


def reiniciar_programa():
    """Abre o programa de novo daqui a 2 segundos (o chamador precisa FECHAR o programa em seguida)."""
    if os.name != "nt":
        raise RuntimeError(T("isso só funciona no Windows"))
    UPDATE_DIR.mkdir(parents=True, exist_ok=True)
    if getattr(sys, "frozen", False):
        abrir = f'start "" "{_bat_q(sys.executable)}"'
    else:
        py = sys.executable
        pyw = os.path.join(os.path.dirname(py), "pythonw.exe")
        abrir = f'start "" "{_bat_q(pyw if os.path.exists(pyw) else py)}" "{_bat_q(os.path.join(app_root(), "savefinder_gui.pyw"))}"'
    bat = UPDATE_DIR / "reiniciar.bat"
    bat.write_text("@echo off\r\ntimeout /t 2 /nobreak >nul\r\n" + abrir + "\r\nexit /b 0\r\n", encoding="utf-8", newline="")
    subprocess.Popen(["cmd.exe", "/c", str(bat)], creationflags=NO_WINDOW | 0x00000008 | 0x00000200,
                     close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def diagnostico():
    """Relatório do que o programa enxerga neste PC (para conferir e para me mandar, se algo não funcionar)."""
    out = []

    def add(estado, texto):
        out.append(f"[{ {True: 'OK', False: 'FALHA', None: 'AVISO'}[estado] }] {texto}")

    out.append(T('{0} {1} — diagnóstico de {2:%d/%m/%Y %H:%M:%S}', APP_NAME, APP_VERSION, datetime.now()))
    out.append("")
    add(True, T('Sistema: {0} | Python {1} ({2})', platform.platform(), platform.python_version(), '.exe' if getattr(sys, 'frozen', False) else 'script'))
    add(os.name == "nt", T("Windows detectado") if os.name == "nt" else T("Este não é o Windows: várias funções (registro, lojas) não funcionam"))
    add(_gravavel(app_root()), T('Pasta do programa gravável: {0}', app_root()))
    base = backup_base()
    gravavel = _gravavel(base)
    try:
        livre = shutil.disk_usage(base if os.path.isdir(base) else os.path.dirname(base) or ".").free
        livre_txt = T(', espaço livre {0}', fmt_size(livre))
    except OSError:
        livre_txt = ""
    add(gravavel, T('Pasta dos backups gravável: {0}{1}', base, livre_txt))
    out.append("")
    for nome, mod in ((T("pyyaml (manifesto do Ludusavi)"), "yaml"), (T("psutil (detecção de jogos abertos, opcional)"), "psutil"),
                      (T("pystray (ícone da bandeja)"), "pystray"), (T("Pillow (ícone da bandeja)"), "PIL"),
                      (T("customtkinter (visual da janela)"), "customtkinter")):
        try:
            __import__(mod)
            add(True, T('{0}: instalado', nome))
        except ImportError:
            add(None if mod in ("psutil", "pystray", "PIL") else False, T('{0}: NÃO instalado', nome))
    out.append("")
    src = manifest_source()
    man = src["jogos"]
    dl, _m = _downloaded()
    em, _e = _embedded()
    add(bool(man), T('Manifesto do Ludusavi em uso: {0} jogos ({1})', len(man), src['texto']) if man else T("Manifesto do Ludusavi: nenhum — use \"Atualizar manifesto\""))
    add(None if not em else True, T('Manifesto embutido: {0} jogos', len(em)) + (f" ({_e.get('last_modified') or T('sem data do servidor')})" if em else T(" — ausente nesta cópia")))
    add(None if not dl else True, T('Manifesto baixado: {0} jogos', len(dl)) if dl else T("Manifesto baixado: ainda não há (ou está inválido; o embutido cobre)"))
    add(True, T('Jogos personalizados: {0}', len(load_custom_games())))
    try:
        ctx = store_context()
        add(bool(steam_roots()), f"Steam: {', '.join(steam_roots()) or T('não encontrada')}")
        add(None if not ubisoft_roots() else True, T('Ubisoft Connect: {0}', ', '.join(ubisoft_roots()) or T('não encontrado')))
        add(True, T('Pastas onde jogos são instalados: {0} | instalações registradas (Epic, GOG, EA, Battle.net...): {1}', len(ctx['dirs']), len(ctx['by_name'])))
        for d in ctx["dirs"][:8]:
            out.append(f"       - {d}")
        contas = contas_locais()
        add(True, T('Contas encontradas: {0}', ', '.join((rotulo_conta(c) for c in contas)) or T('nenhuma')))
    except Exception as e:  # noqa: BLE001
        add(False, T('Não consegui listar as lojas: {0}: {1}', type(e).__name__, e))
    out.append("")
    try:
        import winreg  # noqa: F401
        add(True, T("Registro do Windows acessível"))
    except ImportError:
        add(False, T("Registro do Windows indisponível"))
    add(bool(shutil.which("reg")), T("reg.exe (exportar/importar chaves do registro)") + ("" if shutil.which("reg") else T(": não encontrado")))
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as k:
                habilitado = winreg.QueryValueEx(k, "LongPathsEnabled")[0]
            add(True, T('Caminhos longos no Windows: {0}', T('habilitados') if habilitado else T('desabilitados (o programa usa o prefixo especial para contornar)')))
        except OSError:
            add(None, T("Caminhos longos no Windows: não consegui ler a configuração"))
    add(bool(load_settings().get("caminhos_longos", True)), T('Suporte a caminhos longos do programa: {0}', T('ligado') if load_settings().get('caminhos_longos', True) else T('desligado')))
    t0 = time.time()
    procs = processos_em_execucao()
    add(bool(procs), T('Lista de processos: {0} executáveis detectados em {1:.1f}s', len(procs), time.time() - t0))
    add(True, T('Iniciar com o Windows: {0} | bandeja: {1}', T('ativo') if iniciar_com_windows_ativo() else T('inativo'), T('ligada') if load_settings().get('bandeja') else T('desligada')))
    add(True, T('Backup automático: {0} | periódico: {1} | jogos vigiados: {2}', T('ligado') if load_settings().get('backup_automatico') else T('desligado'), T('ligado, a cada ') + str(load_settings().get('intervalo_min')) + ' min' if load_settings().get('periodico_ativo') else T('desligado'), len(load_settings().get('vigiados', []))))
    add(True if CHAVE_PUBLICA_UPDATE else None,
        T("Assinatura digital das atualizações: conferida com a chave do programa") if CHAVE_PUBLICA_UPDATE
        else T("Assinatura digital das atualizações: desligada (nenhuma chave configurada; só o SHA-256 é conferido)"))
    add(True, T('Arquivo de log: {0}', LOG_FILE))
    return out


def autoteste():
    """
    Ciclo completo com um jogo falso, numa pasta temporária: backup, conferência, detecção de save igual,
    restauração no local original, restauração em outro lugar e tudo isso com um caminho de mais de 260
    caracteres e um arquivo de 0 B. Retorna [(nome_do_passo, passou, detalhe)].
    """
    res = []

    def passo(nome, cond, detalhe=""):
        res.append((nome, bool(cond), detalhe))
        return bool(cond)

    raiz = tempfile.mkdtemp(prefix="savefinder_teste_")
    try:
        profundo = os.path.join(raiz, "jogo", *[f"pasta_bem_comprida_{i:02d}_" + "x" * 22 for i in range(7)])
        arquivos = {"progresso.sav": "dados do progresso", "vazio.txt": "", "configuração.ini": "acentuação ç ã é",
                    os.path.join("sub", "slot2.sav"): "slot 2"}

        def criar():
            for rel, txt in arquivos.items():
                alvo = lp(os.path.join(profundo, rel))
                os.makedirs(os.path.dirname(alvo), exist_ok=True)
                with open(alvo, "w", encoding="utf-8") as f:
                    f.write(txt)

        def confere(pasta):
            for rel, txt in arquivos.items():
                try:
                    with open(lp(os.path.join(pasta, rel)), encoding="utf-8") as f:
                        if f.read() != txt:
                            return T('conteúdo diferente em {0}', rel)
                except OSError:
                    return T('não encontrei {0}', rel)
            return ""

        criar()
        passo(T("Caminho de teste com mais de 260 caracteres"), len(profundo) > 260, f"{len(profundo)} caracteres")
        items, bk = [("Jogo de Teste", "", profundo)], os.path.join(raiz, "backups")
        n, erros, _ = fazer_backup(items, base=bk, verificar=True)
        passo(T("Backup com conferência da cópia"), n == 1 and not erros, "; ".join(erros))
        runs = listar_backups(bk)
        run = runs[0] if runs else None
        if not passo(T("Backup registrado"), run is not None):
            return res
        passo(T("Selo de integridade gravado"), bool(run["itens"][0].get("hashes")))
        v = verificar_backup(run)
        passo(T("Integridade do backup confere"), not v["problemas"], "; ".join(v["problemas"][:3]))
        passo(T("Detecta save igual ao último backup"), bool(backups_iguais(items, bk)))
        with open(lp(os.path.join(profundo, "progresso.sav")), "w", encoding="utf-8") as f:
            f.write("progresso NOVO, mais longo que o original")
        passo(T("Detecta que o save mudou"), not backups_iguais(items, bk))
        shutil.rmtree(lp(profundo))  # "perde" o save
        plano = planejar_restauracao(run)
        passo(T("Destino calculado é o caminho original"), plano and plano[0]["destino"] == os.path.normpath(profundo),
              plano[0]["destino"] if plano else "")
        r_ok, r_err = restaurar(run, plano, seguranca=False, verificar_antes=True)
        passo(T("Restauração no local original"), r_ok == 1 and not r_err, "; ".join(r_err))
        passo(T("Arquivos restaurados iguais aos do backup (inclui o de 0 B e os acentos)"), not confere(profundo), confere(profundo))
        outro = os.path.join(raiz, "outro disco", "jogo reinstalado")
        plano2 = planejar_restauracao(run, manuais={0: outro})
        r_ok, r_err = restaurar(run, plano2, seguranca=False, verificar_antes=True)
        passo(T("Restauração em outra pasta (jogo reinstalado em outro lugar)"), r_ok == 1 and not r_err and not confere(outro),
              "; ".join(r_err) or confere(outro))
        # o backup alterado de propósito deve ser recusado
        alvo = os.path.join(run["pasta_jogo"], run["itens"][0]["pasta"], "progresso.sav")
        with open(lp(alvo), "a", encoding="utf-8") as f:
            f.write("corrompido")
        r_ok, r_err = restaurar(run, plano2, seguranca=False, verificar_antes=True)
        passo(T("Backup adulterado é recusado antes de restaurar"), r_ok == 0 and r_err)
    except Exception as e:  # noqa: BLE001
        passo(T("Erro inesperado durante o teste"), False, f"{type(e).__name__}: {e}")
        log_error("autoteste falhou", exc=True)
    finally:
        shutil.rmtree(lp(raiz), ignore_errors=True)
    log_info("autoteste: " + ", ".join(f"{n}={'ok' if o else 'FALHOU'}" for n, o, _ in res))
    return res


def find(query, modo="auto", nome=None, pastas_jogo=(), atualizar=False, profundo=False,
         filtrar=True, detalhado=False, cancelar=None):
    """
    Função principal, usada pela linha de comando e pela interface gráfica.
    Retorna a lista de caminhos; com detalhado=True, retorna [(caminho, origem)], onde origem é
    "Manifesto", "Personalizado", "Varredura" ou "PowerShell".
    filtrar=True esconde resultados improváveis (atalhos .lnk, logs, caches, pastas da NVIDIA...).
    cancelar = função que devolve True quando o usuário cancelou.
    """
    query = query.strip()
    appid = query if query.isdigit() else None
    names = {nome} if nome else set()
    if not appid:
        names.add(query)

    results, origem, entries, origens = [], "", [], {}

    if modo in ("auto", "manifesto"):
        pares, entries = by_manifest(query, atualizar, True)
        ids = {str(e["steam_id"]) for e in entries if e["steam_id"]}
        if not appid and len(ids) == 1:
            appid = ids.pop()
        if appid:
            names |= {e["name"] for e in entries}
        results, origens, origem = [p for p, _ in pares], dict(pares), "Manifesto"
    _checar(cancelar)

    if not results and not appid and not entries:  # jogo desconhecido: tenta o AppID público da Steam
        hit = resolve_appid_online(query)
        if hit:
            names.add(hit[0])
            appid = str(hit[1])
            if modo in ("auto", "manifesto"):
                pares, _ = by_manifest(appid, False, True)
                results, origens = [p for p, _ in pares], dict(pares)
    _checar(cancelar)

    if not results and modo in ("auto", "varredura"):
        results = by_scan(appid, names, pastas_jogo, filtrar, cancelar)
        origem = "Varredura"

    if not results and modo in ("auto", "powershell"):
        results = by_powershell(appid, pastas_jogo, profundo, cancelar)
        if filtrar:
            results = [p for p in results if not path_has_noise(p)]
        origem = "PowerShell"

    return [(p, origens.get(p, origem)) for p in results] if detalhado else results


def main():
    ap = argparse.ArgumentParser(description="Mostra apenas o caminho do save de um jogo.")
    ap.add_argument("jogo", nargs="?", help="AppID do Steam (ex.: 3357650) ou nome do jogo")
    ap.add_argument("--todos", action="store_true", help="lista os saves de todos os jogos encontrados no PC")
    ap.add_argument(
        "--modo",
        choices=["auto", "manifesto", "varredura", "powershell"],
        default="auto",
    )
    ap.add_argument("--nome", help="nome do jogo, útil quando você passa só o AppID")
    ap.add_argument("--pasta-jogo", action="append", default=[], help="pasta de instalação do jogo")
    ap.add_argument("--atualizar", action="store_true", help="verifica se há manifesto novo e atualiza")
    ap.add_argument("--gerar-embutido", nargs="?", const="", metavar="ARQUIVO",
                    help="gera o manifesto embutido (manifesto_embutido.json) para a compilação")
    ap.add_argument("--versao", action="store_true", help="mostra a versão do programa")
    ap.add_argument("--chave-update", action="store_true", help="mostra se a chave de assinatura das atualizações está configurada")
    ap.add_argument("--profundo", action="store_true", help="powershell varre todos os discos")
    ap.add_argument("--tudo", action="store_true", help="não esconde resultados improváveis (atalhos, logs, caches, pastas vazias...)")
    args = ap.parse_args()

    try:
        sys.stdout.reconfigure(errors="replace")
    except Exception:
        pass

    if args.versao:
        print(f"{APP_NAME} {APP_VERSION}")
        return 0
    if args.chave_update:
        print(CHAVE_PUBLICA_UPDATE or "NENHUMA")
        return 0 if CHAVE_PUBLICA_UPDATE else 1
    if args.gerar_embutido is not None:
        try:
            caminho, total, origem = gerar_manifesto_embutido(args.gerar_embutido or None)
        except Exception as e:  # noqa: BLE001
            log(f"falhou: {e}")
            return 1
        log(T('manifesto embutido gerado: {0} jogos ({1})', total, origem))
        print(caminho)
        return 0

    if args.atualizar:
        res = update_manifest()
        log({"atualizado": T("manifesto atualizado"), "em_dia": T("manifesto já estava atualizado")}.get(
            res["estado"], T("não consegui atualizar o manifesto: ") + res["erro"]))
        args.atualizar = False

    if args.todos:
        rows = scan_all(extra_dirs=args.pasta_jogo, update=args.atualizar, filtrar=not args.tudo)
        if not args.tudo:  # pastas vazias são resultados improváveis
            rows = [r for r in rows if not vazia_improvavel(r[2], r[3])]
        for _, _, path, _ in rows:
            print(path)
        return 0 if rows else 1
    if not args.jogo:
        ap.error(T("informe o AppID/nome do jogo ou use --todos"))

    results = find(
        args.jogo,
        modo=args.modo,
        nome=args.nome,
        pastas_jogo=args.pasta_jogo,
        atualizar=args.atualizar,
        profundo=args.profundo,
        filtrar=not args.tudo,
        detalhado=True,
    )
    if not args.tudo:
        results = [(p, o) for p, o in results if not vazia_improvavel(p, o)]
    for p, _ in results:
        print(p)
    return 0 if results else 1


if __name__ == "__main__":
    sys.exit(main())
