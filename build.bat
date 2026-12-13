@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo ============================================================
echo  Ache meu Save - gerar versao compilada (.exe)
echo ============================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERRO] Python nao encontrado. Instale o Python 3.10+ e marque "Add to PATH".
    goto :fim
)

echo [1/3] Instalando as dependencias...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERRO] Nao consegui instalar as dependencias.
    goto :fim
)

echo.
echo [2/3] Atualizando o manifesto embutido (precisa de internet)...
python savefinder.py --gerar-embutido manifesto_embutido.json
if errorlevel 1 (
    if exist manifesto_embutido.json (
        echo [AVISO] Nao consegui baixar um manifesto novo. Vou usar o manifesto_embutido.json que ja esta na pasta.
    ) else (
        echo [ERRO] Nao ha manifesto embutido e nao consegui baixar um. Conecte-se a internet e tente de novo.
        goto :fim
    )
)

python savefinder.py --chave-update >nul 2>nul
if errorlevel 1 (
    echo [AVISO] CHAVE_PUBLICA_UPDATE esta vazia: as atualizacoes NAO serao conferidas por assinatura.
    echo         Rode "python ferramentas_release.py gerar-chaves" e cole a chave publica no savefinder.py.
)

echo [3/3] Compilando com o PyInstaller...
python gerar_version_info.py
python -m PyInstaller --noconfirm --onedir --windowed --noupx --name AcheMeuSave ^
  --version-file version_info.txt ^
  --collect-all customtkinter ^
  --hidden-import pystray._win32 --hidden-import yaml --hidden-import idiomas ^
  --add-data "manifesto_embutido.json;." ^
  --icon icone.ico --add-data "icone.ico;." ^
  savefinder_gui.pyw
if errorlevel 1 (
    echo [ERRO] A compilacao falhou.
    goto :fim
)

echo.
echo Pronto! O programa esta em: dist\AcheMeuSave\AcheMeuSave.exe
echo Para preparar a release (zip + assinatura + instalador + sha256), rode na mesma pasta:
echo   python ferramentas_release.py preparar    (ou a opcao 4 do menu)

:fim
echo.
pause
