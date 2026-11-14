# Acompanhamento de Solicitacao de Registro

Sistema local (Python / Flask) com duas telas:

- **Consulta publica** por numero de protocolo, com uma barra de progresso
  (stepper) que liga uma etapa a outra e um status geral no topo.
- **Painel admin** para marcar o progresso e o status de cada solicitacao. O
  que o admin altera aparece automaticamente para quem esta consultando.

## Telas

| Rota                         | Descricao                                  |
|------------------------------|--------------------------------------------|
| `/`                          | Consulta por protocolo                     |
| `/acompanhar?protocolo=...`  | Tela de progresso da solicitacao           |
| `/admin`                     | Painel de controle (lista de solicitacoes) |
| `/admin/editar/<protocolo>`  | Marcar progresso e status                  |
| `/admin/novo`                | Nova solicitacao                           |
| `/admin/login`               | Acesso ao painel (protegido por senha)     |

O painel admin e protegido por senha fixa (ambiente local). A senha fica
definida em `app.py` na constante `ADMIN_SENHA` e pode ser alterada tambem pela
variavel de ambiente ao rodar. Todas as rotas `/admin` exigem login.

## Progresso (etapas)

O progresso liga ponto a ponto: horizontal no desktop (esquerda para a direita)
e vertical no mobile (de cima para baixo). As etapas sao neutras - mostram
concluido / atual / pendente, sem depender do resultado final.

1. Solicitacao recebida
2. Em conferencia pelo orgao competente
3. Em analise
4. Documentacao enviada a universidade  (penultima)
5. Conclusao  (ultima)

## Status geral

Aparece uma unica vez, no topo da pagina de consulta. E separado do progresso:

- **Em Analise** - ambar
- **Deferido** - verde
- **Indeferido** - vermelho

## Como rodar

```bash
pip install -r requirements.txt
python app.py
```

- Consulta: http://127.0.0.1:7788/
- Admin:    http://127.0.0.1:7788/admin

## Protocolos de demonstracao

| Protocolo      | Situacao                          |
|----------------|-----------------------------------|
| PR1005502026   | Em analise (etapa 3)              |
| PR1004412026   | Deferido (concluido)              |
| PR1003092026   | Indeferido (concluido)            |

Os registros ficam em um banco **SQLite** (`registros.db`), criado
automaticamente na primeira execucao e populado com os exemplos. Novos
registros criados no painel admin sao gravados nesse banco. Para restaurar os
dados de exemplo, apague `registros.db` e rode novamente.

Cada registro guarda, alem do controle (status / etapa): profissional, CPF, RG
e UF, data de nascimento, curso, data de conclusao do curso, cab, Crea
responsavel, tipo e data da solicitacao.
