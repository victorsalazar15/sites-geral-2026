# AçaíBank

Protótipo de banco digital para testes locais: API em FastAPI (Python) + app Android nativo em Kotlin/Jetpack Compose, com um painel administrativo simples para ajuste manual de saldo (sem integração real com Banco Central/PIX ainda).

## Estrutura

- `backend/` — API REST (FastAPI + SQLAlchemy + SQLite), autenticação JWT, transferências atômicas, painel admin em `/admin`.
- `android/` — app Android nativo (Kotlin, Jetpack Compose, Retrofit) que consome a API.

## Backend

```bash
cd backend
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
cp .env.example .env   # ajuste SECRET_KEY, ADMIN_USERNAME e ADMIN_PASSWORD
./.venv/Scripts/python.exe -m alembic upgrade head
./.venv/Scripts/python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 5545
```

- Testes: `./.venv/Scripts/python.exe -m pytest`
- Painel admin: `http://localhost:5545/admin` (HTTP Basic com `ADMIN_USERNAME`/`ADMIN_PASSWORD`)

## Android

Abra a pasta `android/` no Android Studio, ou pela linha de comando:

```bash
cd android
./gradlew testDebugUnitTest   # testes unitários de ViewModel
./gradlew assembleDebug       # gera o APK debug
```

A URL da API é configurada em `app/build.gradle.kts` (`BuildConfig.BASE_URL`). Para testar num aparelho físico conectado por USB, use `adb reverse tcp:<porta> tcp:<porta>` e aponte o app para `http://127.0.0.1:<porta>/` — evita problemas de firewall/VPN na rede local.
