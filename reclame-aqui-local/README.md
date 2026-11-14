# Reclame Aqui Local

Plataforma de reclamacoes para empresas e comercios locais, construida com
Python (Flask) e SQLite.

## Funcionalidades

- Cadastro e login de consumidores e empresas
- Consumidor registra reclamacoes contra empresas cadastradas
- Conversa entre consumidor e empresa dentro da reclamacao
- Consumidor finaliza a reclamacao (resolvida ou nao) e da uma nota de 1 a 5
- Reputacao da empresa calculada automaticamente: percentual de respostas,
  percentual de problemas resolvidos, nota media e selo
  (Otimo, Bom, Regular, Ruim, Em avaliacao, Sem indice)
- Busca de empresas por nome, cidade e categoria
- Painel da empresa com indicadores e filtro de reclamacoes por status

## Como rodar

Requisitos: Python 3.10+ e Flask.

```
pip install flask
python seed.py    # cria o banco com dados de exemplo (opcional)
python app.py     # inicia em http://localhost:5000
```

Sem o seed, o banco e criado vazio na primeira execucao.

## Contas de teste (criadas pelo seed.py)

Senha de todas: `123456`

| Tipo | E-mail |
| --- | --- |
| Consumidor | ana@exemplo.com |
| Consumidor | bruno@exemplo.com |
| Consumidor | carla@exemplo.com |
| Empresa | padaria@exemplo.com |
| Empresa | tecnocell@exemplo.com |
| Empresa | mercado@exemplo.com |
| Empresa | oficina@exemplo.com |

## Estrutura

```
app.py          aplicacao Flask (rotas, autenticacao, reputacao)
schema.sql      esquema do banco SQLite
seed.py         dados de exemplo para desenvolvimento
templates/      paginas HTML (Jinja2)
static/         folha de estilos
reclame_local.db  banco de dados (gerado; nao versionar)
```

## Fluxo de status de uma reclamacao

1. `aberta` - criada pelo consumidor
2. `respondida` - a empresa enviou a primeira resposta
3. `resolvida` ou `nao_resolvida` - o consumidor finaliza e avalia (nota 1 a 5)
