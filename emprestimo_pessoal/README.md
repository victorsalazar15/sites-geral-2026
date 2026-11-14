# Emprestimo Pessoal

Sistema web de emprestimos pessoais em tres partes:

- **Landing page publica** (`/`) com simulador de parcelas que leva o visitante
  para a criacao da conta.
- **Portal do cliente** (`/conta`) onde ele solicita o credito, acompanha a
  analise, le e assina o contrato, recebe o valor como saldo, cadastra sua chave
  PIX ou conta bancaria e saca.
- **Painel administrativo** (`/painel`) para analisar propostas, cadastrar
  clientes, lancar emprestimos com tabela de amortizacao automatica, dar baixa
  em parcelas, processar saques e acompanhar a inadimplencia.

## Como o credito flui

1. O visitante simula valor e prazo na landing e clica em **Continuar**.
2. Cria a conta com nome, CPF, nascimento, telefone, e-mail e senha (ou entra,
   se ja tiver conta). Nenhum dado bancario e pedido nesta etapa.
3. Ja logado, envia a proposta com o valor, o prazo e a finalidade.
4. O operador analisa em `/solicitacoes` e, ao aprovar, o sistema cria o cliente
   (quando ainda nao existir), o emprestimo, as parcelas e o contrato.
5. O cliente le o contrato no portal e assina eletronicamente. **So neste
   momento** o valor e creditado no saldo da conta dele.
6. O cliente cadastra sua chave PIX ou conta bancaria e pede o saque. O valor
   sai do saldo na hora, para nao ser sacado duas vezes.
7. O operador confere em `/saques` e marca como pago. Se recusar, o valor volta
   integralmente para o saldo do cliente.

Para emprestimos fechados fora do site, o operador registra o aceite pelo botao
**Registrar assinatura presencial** na tela do emprestimo, o que tambem libera o
credito no saldo.

Stack: FastAPI + SQLAlchemy 2 + MySQL + Jinja2 (interface renderizada no servidor,
sem build de frontend).

## Requisitos

- Python 3.10 ou superior
- MySQL ou MariaDB rodando (o XAMPP ja atende)

## Instalacao

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

As dependencias ficam dentro de `.venv`. Sempre rode o projeto com o Python
desse ambiente, nunca com o Python global -- caso contrario aparece
`ModuleNotFoundError: No module named 'pydantic_settings'`.

Copie `.env.example` para `.env` e ajuste as credenciais do banco:

```
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASSWORD=
DB_NAME=emprestimo_pessoal
SECRET_KEY=troque-esta-chave-em-producao
ADMIN_EMAIL=admin@local
ADMIN_SENHA=admin123
```

Nao e preciso criar o banco na mao: no primeiro start a aplicacao cria o schema,
as tabelas e o usuario administrador definido no `.env`.

## Execucao

Basta dar dois cliques em `iniciar.bat` (ele cria o ambiente e instala as
dependencias na primeira vez). Pelo terminal:

```bash
.venv\Scripts\python.exe run.py
```

Se o ambiente virtual estiver ativado (`.venv\Scripts\activate`), `python run.py`
tambem funciona.

- Site publico: http://127.0.0.1:8000
- Portal do cliente: http://127.0.0.1:8000/conta
- Painel: http://127.0.0.1:8000/painel (redireciona para o login)

Entre com o e-mail e a senha do administrador definidos no `.env`.
**Troque a senha padrao antes de usar com dados reais.**

Para carregar dados de exemplo (tres clientes e tres emprestimos em situacoes
diferentes):

```bash
.venv\Scripts\python.exe seed.py
```

## Usuarios de acesso

Para criar um usuario novo ou trocar a senha de um existente:

```bash
.venv\Scripts\python.exe criar_usuario.py
```

O script pergunta e-mail, senha e nome (a senha nao aparece na tela). Se o
e-mail ja estiver cadastrado, a senha e atualizada. As senhas sao gravadas com
hash bcrypt -- o texto puro nunca fica no banco.

## Testes

```bash
.venv\Scripts\python.exe -m pytest
```

## Personalizar a landing page

Nome da empresa, contatos e as condicoes exibidas no site vem do `.env`, sem
mexer no codigo:

```
EMPRESA_NOME=Credito Pessoal
EMPRESA_SLOGAN=Credito rapido, com regras claras
EMPRESA_TELEFONE=(11) 90000-0000
EMPRESA_WHATSAPP=5511900000000
EMPRESA_EMAIL=contato@exemplo.com
TAXA_PADRAO=2.5
VALOR_MINIMO=500
VALOR_MAXIMO=50000
PARCELAS_MAXIMO=24
```

`EMPRESA_WHATSAPP` usa o formato internacional sem simbolos (55 + DDD + numero).
`TAXA_PADRAO` alimenta o simulador do site e ja vem preenchida na tela de
aprovacao da proposta.

## Funcionalidades

### Site publico

**Landing page** - apresentacao do servico, simulador com sliders de valor e
prazo (calculo Price no navegador, com a mesma formula do servidor), secoes de
como funciona, condicoes e duvidas frequentes. O botao Continuar carrega a
simulacao para o cadastro, que ja abre com o valor e o prazo escolhidos.

### Portal do cliente

**Cadastro e acesso** - nome completo, CPF (com digito verificador conferido),
data de nascimento, telefone, e-mail e senha. Recusa menores de 18 anos. Se o
CPF ja existir no sistema sem acesso online, o cadastro ativa o acesso em vez de
duplicar o cliente.

**Proposta** - enviada de dentro da conta, ja vinculada ao cadastro. Bloqueia uma
segunda proposta enquanto houver outra em analise.

**Contrato** - documento completo com partes, condicoes, cronograma de todas as
parcelas e oito clausulas. A assinatura eletronica registra data, hora, IP e
agente do navegador. Tem folha de estilo de impressao, entao o botao imprimir
gera um PDF limpo, sem menus.

**Saldo e extrato** - o saldo e a soma do extrato, nunca um campo guardado a
parte, o que evita divergencia. Creditos entram positivos e debitos negativos.

**Dados de recebimento** - chave PIX (CPF, e-mail, telefone ou aleatoria) ou
conta bancaria, sempre em nome do proprio cliente. A chave do tipo CPF e
comparada com o CPF do titular e recusada se for diferente.

**Saque** - debita o saldo no momento do pedido. Se o operador recusar, o valor
e estornado por lancamento proprio no extrato, mantendo o historico auditavel.

### Painel administrativo

**Propostas** - fila das solicitacoes recebidas com filtro por status (nova, em
analise, aprovada, recusada), parecer interno e previa da parcela na taxa
padrao, incluindo o percentual de comprometimento da renda informada. O botao
"Aprovar e lancar emprestimo" cadastra o cliente (ou reaproveita o cadastro
existente pelo CPF) e cria o emprestimo em uma unica acao, sem permitir
conversao duplicada.

**Painel** - capital emprestado, valor recebido, valor a receber, total em
atraso, parcelas atrasadas, propostas novas e proximos vencimentos.

**Clientes** - cadastro com validacao de CPF (digito verificador), busca por
nome, CPF ou telefone, e visao consolidada dos emprestimos e do saldo em aberto
de cada um.

**Emprestimos** - lancamento informando valor, taxa mensal, prazo, sistema de
amortizacao e datas. A tabela de parcelas e gerada na hora, com juros,
amortizacao e saldo devedor de cada periodo. Suporta cancelamento e exclusao.

**Parcelas e pagamentos** - baixa total ou parcial de cada parcela, historico de
pagamentos com estorno, e marcacao automatica de atraso. Quando todas as
parcelas sao quitadas o emprestimo passa para "quitado" sozinho.

**Cobrancas** - lista de tudo que esta vencido (com dias de atraso e telefone do
cliente) e do que vence nos proximos 30 dias, com baixa direta na tela.

**Simulador** - tabela de amortizacao completa sem gravar nada no banco, util
para negociar antes de lancar o emprestimo.

## Calculo de juros

Os dois sistemas usam juros compostos sobre o saldo devedor, com a taxa
informada ao mes.

**Price** - prestacao fixa:

```
PMT = PV * i * (1+i)^n / ((1+i)^n - 1)
```

**SAC** - amortizacao constante (`PV / n`) e parcela decrescente, ja que os
juros incidem sobre um saldo que cai a cada mes.

Em ambos, cada parcela e arredondada para centavos e a ultima absorve a
diferenca de arredondamento, garantindo que a soma das amortizacoes feche
exatamente o valor principal.

## Estrutura

```
emprestimo_pessoal/
├── app/
│   ├── main.py                 aplicacao FastAPI, middleware e startup
│   ├── config.py               leitura do .env
│   ├── database.py             engine, sessao e criacao do schema
│   ├── security.py             hash de senha (bcrypt)
│   ├── dependencies.py         sessoes, flash e filtros Jinja
│   ├── migracoes.py            colunas adicionadas apos o primeiro deploy
│   ├── models/                 Cliente, Emprestimo, Parcela, Pagamento,
│   │                           Solicitacao, Contrato, ContaBancaria,
│   │                           Movimentacao, Saque, Usuario
│   ├── services/
│   │   ├── amortizacao.py      tabelas Price e SAC
│   │   ├── emprestimo_service.py regras de negocio do credito
│   │   ├── conta_service.py    saldo, extrato e saques
│   │   ├── contrato_service.py geracao e aceite do contrato
│   │   └── validadores.py      CPF, telefone, data e valor
│   ├── routers/
│   │   ├── publico.py          landing page
│   │   ├── conta.py            portal do cliente
│   │   ├── auth.py             login e logout do painel
│   │   ├── dashboard.py        painel
│   │   ├── solicitacoes.py     analise e conversao de propostas
│   │   ├── saques.py           processamento de saques
│   │   ├── clientes.py         cadastro de clientes
│   │   ├── emprestimos.py      lancamento de emprestimos
│   │   ├── parcelas.py         cobrancas e pagamentos
│   │   └── simulador.py        simulador interno
│   ├── templates/
│   │   ├── publico/            landing page
│   │   ├── conta/              portal do cliente e contrato
│   │   └── ...                 telas do painel
│   └── static/
│       ├── css/estilo.css      painel administrativo
│       ├── css/publico.css     site publico
│       ├── css/conta.css       portal do cliente
│       ├── js/mascaras.js      mascaras e olho da senha
│       └── js/simulador-publico.js
├── tests/                      testes da amortizacao
├── run.py                      ponto de entrada
├── seed.py                     dados de exemplo
├── criar_usuario.py            criacao e troca de senha de usuarios
├── iniciar.bat                 atalho de execucao no Windows
└── requirements.txt
```

## Rotas

| Rota | Acesso | O que faz |
| --- | --- | --- |
| `/` | publico | Landing page com simulador |
| `/conta/criar` | publico | Cadastro do cliente |
| `/conta/entrar` | publico | Acesso do cliente |
| `/conta` | cliente | Saldo, propostas e emprestimos |
| `/conta/solicitar` | cliente | Envio da proposta |
| `/conta/emprestimos/{id}/contrato` | cliente | Leitura e assinatura do contrato |
| `/conta/recebimento` | cliente | Chave PIX e conta bancaria |
| `/conta/sacar` | cliente | Pedido de saque |
| `/conta/extrato` | cliente | Lancamentos e saques |
| `/login` | publico | Acesso ao painel |
| `/painel` | operador | Indicadores e pendencias |
| `/solicitacoes` | operador | Fila de propostas |
| `/saques` | operador | Saques a pagar |
| `/clientes` | operador | Cadastro de clientes |
| `/emprestimos` | operador | Emprestimos e parcelas |
| `/cobrancas` | operador | Atrasos e proximos vencimentos |
| `/simulador` | operador | Tabela de amortizacao interna |

As sessoes sao separadas: `cliente_id` para o portal e `usuario_id` para o
painel. Uma nao da acesso a outra.

## Mascaras e campos

`app/static/js/mascaras.js` aplica mascara por atributo, sem codigo por tela:

```html
<input data-mascara="cpf">        <!-- 000.000.000-00   -->
<input data-mascara="telefone">   <!-- (00) 00000-0000  -->
<input data-mascara="data">       <!-- dd/mm/aaaa       -->
<input data-mascara="moeda">      <!-- 1.234,56         -->
<input data-mascara="cep">        <!-- 00000-000        -->
```

Para o campo de senha ganhar o olho de mostrar e ocultar, basta envolver o input
em uma div com a classe `campo-senha`. O botao e montado por script, com rotulo
acessivel que alterna junto.

O servidor nunca confia na mascara: `parse_data_br` e `parse_valor_br` em
`app/services/validadores.py` aceitam tanto o texto mascarado quanto o cru.

## Alteracoes de schema

`Base.metadata.create_all` cria tabelas novas, mas nunca altera as que ja
existem. As colunas adicionadas depois do primeiro deploy ficam em
`app/migracoes.py`, que roda a cada start e consulta o `information_schema`
antes de cada `ALTER`, entao repetir a execucao nao causa efeito.

Para acrescentar uma coluna, adicione a linha na lista `COLUNAS` e reinicie.
Se o projeto crescer, vale trocar isso por Alembic.

## Notas para producao

- Gere um `SECRET_KEY` aleatorio e mantenha o `.env` fora do controle de versao.
- Use `DEBUG=False` para desativar o reload e a documentacao em `/api/docs`.
- Crie um usuario MySQL dedicado em vez de usar `root` sem senha.
- Sirva atras de HTTPS e ative `https_only=True` no `SessionMiddleware`
  (`app/main.py`). Sem isso o cookie de sessao trafega em texto claro.
- `/conta/criar` e `/conta/entrar` nao tem limite de tentativas. Antes de expor
  na internet, coloque rate limit por IP nessas duas rotas.
- O saque debita o saldo no pedido, mas a transferencia em si e manual. Confira
  a titularidade da conta ou chave antes de marcar como pago.
