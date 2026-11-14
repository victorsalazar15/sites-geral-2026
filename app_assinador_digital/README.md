# Assinador Digital (app instalador)

App em Kotlin + Jetpack Compose (Material 3) cuja única função é:

1. Verificar se o módulo de assinatura digital (um segundo app, publicado separadamente) já está instalado — e, se estiver, se a versão instalada é a mais recente.
2. Se não estiver instalado (ou estiver desatualizado), pedir a permissão `REQUEST_INSTALL_PACKAGES` (uma única vez) e baixar o APK do módulo direto do servidor.
3. Instalar/atualizar o módulo via `PackageInstaller` (API do sistema) e, uma vez instalado, abrir esse módulo com um botão.

Este projeto **não** contém a lógica de assinatura digital em si — ele só baixa, instala, atualiza e abre o outro app.

## Configuração necessária antes de publicar

Há dois valores placeholder em [app/build.gradle.kts](app/build.gradle.kts), dentro de `defaultConfig`:

```kotlin
buildConfigField("String", "SIGNER_MODULE_PACKAGE", "\"com.confiaro.assinaturadigital\"")
buildConfigField("String", "SIGNER_MODULE_VERSION_URL", "\"https://controle.confiaro.com/api/module-version/\"")
```

- **`SIGNER_MODULE_PACKAGE`**: troque pelo `applicationId` real do módulo de assinatura digital. É usado para verificar se ele já está instalado (`PackageManager`) e para abri-lo.
- **`SIGNER_MODULE_VERSION_URL`**: endpoint do backend que responde `{"version_code": N, "version_name": "...", "download_url": "..."}` com a versão mais recente publicada. Esse valor é editável pelo admin do Django (`SignerModuleVersion`) toda vez que uma nova versão do módulo é publicada — não precisa mexer no app instalador pra isso.

O `applicationId` deste app instalador é `com.confiaro.assinador` (em [app/build.gradle.kts](app/build.gradle.kts)) — ajuste se preferir outro pacote.

## Como funciona o fluxo de permissão

O Android exige que o usuário aprove manualmente a permissão "instalar apps desconhecidos" **uma única vez**, na primeira tentativa de instalação. Depois de aprovada para este app, as instalações seguintes do módulo de assinatura não pedem esse aviso de novo — é exatamente o comportamento pedido.

Fluxo implementado em [SignerModuleRepository.kt](app/src/main/java/com/confiaro/assinador/data/SignerModuleRepository.kt) e [MainViewModel.kt](app/src/main/java/com/confiaro/assinador/MainViewModel.kt):

- `Checking` → se não instalado: `NeedsPermission` (se a permissão ainda não foi concedida) ou `NotInstalled`. Se já instalado: consulta `SIGNER_MODULE_VERSION_URL` e compara `version_code` — mais novo no servidor → `UpdateAvailable`; senão → `Installed`.
- Tela `NeedsPermission` abre `Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES` direto na tela de aprovação para este app.
- Telas `NotInstalled` e `UpdateAvailable` baixam o APK (OkHttp, com progresso, usando a `download_url` retornada pelo endpoint) e instalam via `PackageInstaller.Session` (fluxo oficial recomendado pelo Android, assíncrono via `BroadcastReceiver` — o mesmo mecanismo instala e atualiza).
- Tela `Installed` abre o módulo com `PackageManager.getLaunchIntentForPackage`.

Se o endpoint de versão estiver fora do ar quando o módulo já está instalado, o app não bloqueia quem já tem o módulo — cai de volta pro estado `Installed` normalmente.

## Build

```bash
./gradlew assembleDebug
```

O APK sai em `app/build/outputs/apk/debug/app-debug.apk`. Já testado nesta sessão: compila limpo e a tela de permissão renderiza corretamente em um aparelho físico.

O fluxo de download/instalação em si **ainda não foi testado de ponta a ponta** porque o APK do módulo ainda não foi publicado no servidor (`controle.confiaro.com`). Assim que ele estiver no ar, atualize a URL acima e teste o botão "Baixar e instalar" em um aparelho real.

## Estrutura

```
app/src/main/java/com/confiaro/assinador/
├── AssinadorApp.kt          # Application class
├── MainActivity.kt          # Activity única, hospeda o Compose
├── MainViewModel.kt         # Estado da tela + orquestra o repositório
├── UiState.kt               # Estados possíveis da tela
├── data/
│   ├── SignerModuleRepository.kt  # Download, instalação, checagem de permissão/instalação
│   └── InstallOutcome.kt
└── ui/
    ├── MainScreen.kt         # Composables da tela única, responsiva
    └── theme/                # Cores, tipografia, Material 3 (claro/escuro + dynamic color)
```
