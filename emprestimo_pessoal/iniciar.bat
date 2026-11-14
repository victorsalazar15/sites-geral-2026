@echo off
REM Inicia o sistema usando o Python do ambiente virtual do projeto.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Ambiente virtual nao encontrado. Criando...
    python -m venv .venv || goto :erro
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\python.exe -m pip install -r requirements.txt || goto :erro
)

echo Servidor em http://127.0.0.1:8000
.venv\Scripts\python.exe run.py
goto :fim

:erro
echo.
echo Falha ao preparar o ambiente.
pause

:fim
