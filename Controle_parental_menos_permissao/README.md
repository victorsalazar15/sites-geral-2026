# Controle Parental — versão "menos permissão" (só redirect)

Versão enxuta do app Android que faz **apenas o filtro/redirecionamento de
sites**, sem nenhuma coleta de dados. Deriva de
`../App_de_controle_parental/android`, mantendo só o mecanismo de bloqueio.

Usa o mesmo backend (`https://controle.confiaro.com`), o mesmo login e as
mesmas regras (`SiteRule`/`GlobalSiteRule`) do app original — a diferença é
só o que roda no aparelho.

## O que mudou em relação ao app original

Permissões, de 6 + 2 acessos especiais para 4 permissões e 1 acesso:

| Antes (app original) | Agora (esta versão) |
|---|---|
| Acessibilidade (redirect) | Mantido — é o motor do filtro |
| INTERNET, ACCESS_NETWORK_STATE | Mantidos |
| RECEIVE_BOOT_COMPLETED | Mantido (religa após reiniciar) |
| REQUEST_IGNORE_BATTERY_OPTIMIZATIONS | Mantido, opcional |
| READ_SMS, RECEIVE_SMS | Removidos |
| READ_CONTACTS | Removido |
| Leitor de Notificações | Removido |
| Nome "Google Security" | Agora "Controle Parental" |

Código removido: `sms/`, `notifications/`, `logs/` (contatos/SMS/notificações),
todo o fluxo de assinatura (`signature/`, `Signature*Activity`, `SignatureView`),
`BlankActivity`, e os tutoriais em vídeo (dependência Glide).

Código mantido: `accessibility/SiteAccessibilityService` (redirect),
`rules/` (busca e cache das regras), `auth/` + `net/` (login e sessão JWT),
`boot/BootReceiver` e `sync/SyncWorker` (atualiza regras a cada ~15 min),
`status/PermissionStatus` (só acessibilidade + bateria).

## Identidade do app

- Nome exibido: **Controle Parental**
- `applicationId`: `com.confiaro.controleparental` (próprio e honesto)
- `namespace` / pacote de código: `com.scorpion.controleparental` (inalterado)

## Como gerar o APK

Precisa do Android SDK (já apontado em `android/local.properties`) e de acesso
à internet na primeira vez (baixa Gradle e as dependências).

```bash
cd android
./gradlew assembleRelease
```

APK gerado em `android/app/build/outputs/apk/release/`. A assinatura usa o
mesmo keystore do projeto original (`android/keystore/`, configurado em
`keystore.properties`). Para um teste rápido sem assinatura de release, use
`./gradlew assembleDebug`.

## Observação sobre antivírus

Esta versão remove justamente o que fazia os antivírus sinalizarem o app
original (imitação do "Google Security" + leitura de SMS + leitor de
notificações). Ainda usa o Serviço de Acessibilidade — inevitável para
redirecionar sites no Android sem VPN — mas agora ele se declara de forma
honesta e é o único acesso sensível.
