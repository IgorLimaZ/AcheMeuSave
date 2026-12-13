#!/usr/bin/env python3
"""Cria version_info.txt (metadados de versão do .exe) a partir de APP_VERSION. Usado pelo build.bat e pelo GitHub Actions."""
import sys
from pathlib import Path

import savefinder as sf


def versao_info(setup=False):
    v = [int(x) for x in sf.APP_VERSION.split(".")] + [0]
    t = tuple(v[:4])
    descricao = (f"Instalador do {sf.APP_NAME}" if setup else f"{sf.APP_NAME} - localizador e backup de saves de jogos")
    arquivo = f"{sf.APP_SLUG}-Setup-{sf.APP_VERSION}.exe" if setup else f"{sf.APP_SLUG}.exe"
    txt = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', '{sf.APP_NAME}'),
      StringStruct('FileDescription', '{descricao}'),
      StringStruct('FileVersion', '{sf.APP_VERSION}'),
      StringStruct('InternalName', '{sf.APP_SLUG}'),
      StringStruct('OriginalFilename', '{arquivo}'),
      StringStruct('ProductName', '{sf.APP_NAME}'),
      StringStruct('ProductVersion', '{sf.APP_VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    nome = "version_info_setup.txt" if setup else "version_info.txt"
    Path(nome).write_text(txt, encoding="utf-8")
    print(nome, "criado (versão", sf.APP_VERSION + ")")


if __name__ == "__main__":
    versao_info(setup="--setup" in sys.argv)
