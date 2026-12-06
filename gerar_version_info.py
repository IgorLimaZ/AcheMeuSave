#!/usr/bin/env python3
"""Cria version_info.txt (metadados de versão do .exe) a partir de APP_VERSION. Usado pelo build.bat e pelo GitHub Actions."""
import sys
from pathlib import Path

import savefinder as sf


def versao_info():
    v = [int(x) for x in sf.APP_VERSION.split(".")] + [0]
    t = tuple(v[:4])
    txt = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={t}, prodvers={t}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', '{sf.APP_NAME}'),
      StringStruct('FileDescription', '{sf.APP_NAME} - localizador e backup de saves de jogos'),
      StringStruct('FileVersion', '{sf.APP_VERSION}'),
      StringStruct('InternalName', '{sf.APP_SLUG}'),
      StringStruct('OriginalFilename', '{sf.APP_SLUG}.exe'),
      StringStruct('ProductName', '{sf.APP_NAME}'),
      StringStruct('ProductVersion', '{sf.APP_VERSION}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
    Path("version_info.txt").write_text(txt, encoding="utf-8")
    print("version_info.txt criado (versão", sf.APP_VERSION + ")")


if __name__ == "__main__":
    versao_info()
