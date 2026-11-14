# CRBM — Sistema de Serviços Online

Sistema web desenvolvido em Python (Flask) para o Conselho Regional de Biomedicina.

---

## ⚡ Como rodar em 3 passos

### 1. Instalar dependências
```bash
pip install -r requirements.txt
```

### 2. Iniciar o servidor
```bash
python app.py
```

### 3. Acessar no navegador
```
http://localhost:5000
```

As tabelas são criadas **automaticamente** na primeira execução.

---

## 🗄️ Banco de Dados

Banco: **SQLite** (`crbm.db`) — criado automaticamente, sem necessidade de configuração.

### Tabelas (prefixo `CRBM_`)

| Tabela                    | Descrição                              |
|---------------------------|----------------------------------------|
| `CRBM_categorias`         | Categorias profissionais do conselho   |
| `CRBM_usuarios`           | Contas de acesso (PF e PJ)             |
| `CRBM_profissionais`      | Dados do profissional vinculado        |
| `CRBM_empresas`           | Dados da empresa vinculada             |
| `CRBM_tentativas_login`   | Auditoria de tentativas de login       |
| `CRBM_recuperacao_senha`  | Tokens de recuperação de senha         |
| `CRBM_sessoes`            | Controle de sessões ativas             |
| `CRBM_logs_sistema`       | Log de ações do sistema                |

---

## 📁 Estrutura do Projeto

```
crbm_sistema/
├── app.py                  # Ponto de entrada
├── config.py               # Configurações
├── requirements.txt        # Dependências
├── crbm.db                 # Banco SQLite (gerado automaticamente)
│
├── models/
│   ├── __init__.py
│   └── database.py         # Todos os modelos com prefixo CRBM_
│
├── routes/
│   ├── __init__.py
│   ├── auth.py             # Login, cadastro, logout, recuperar senha
│   └── main.py             # Dashboard e rotas internas
│
├── templates/
│   ├── index.html          # Página principal (login + primeiro acesso + serviços)
│   └── dashboard.html      # Área logada
│
└── static/
    ├── css/style.css       # Estilos completos
    └── js/main.js          # Máscaras, validações, interações
```

---

## 🔧 Variáveis de Ambiente (opcional)

| Variável       | Padrão                   | Descrição              |
|----------------|--------------------------|------------------------|
| `SECRET_KEY`   | valor padrão interno     | Chave de sessão Flask  |
| `DATABASE_URL` | `sqlite:///crbm.db`      | URL do banco de dados  |

Para produção com PostgreSQL:
```bash
export DATABASE_URL="postgresql://user:senha@host/crbm"
```

---

## 🚀 Tecnologias

- **Backend**: Python 3.10+ / Flask 3.0
- **ORM**: SQLAlchemy (criação automática de tabelas)
- **Banco**: SQLite (dev) / PostgreSQL (prod)
- **Frontend**: HTML5, CSS3 (sem frameworks externos), JavaScript puro
- **Fontes**: Nunito + Raleway (Google Fonts)
