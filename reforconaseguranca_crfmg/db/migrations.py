"""Migracao automatica e incremental de colunas.

`schema.sql` usa `CREATE TABLE IF NOT EXISTS`, entao um banco novo sempre
nasce com o schema atual completo. Mas se o banco JA existir de uma versao
anterior (por exemplo, apos um `git pull` que mudou `schema.sql`), o
`CREATE TABLE IF NOT EXISTS` nao adiciona as colunas novas -- ele so cria a
tabela se ela nao existir.

Este modulo cobre esse caso: para cada tabela, compara as colunas que
deveriam existir com as que existem de fato (`PRAGMA table_info`) e roda
`ALTER TABLE ... ADD COLUMN` para as que faltarem, sem apagar nada.

As definicoes aqui sao propositalmente simples (sem CHECK/UNIQUE/REFERENCES,
que o SQLite nao aceita de forma confiavel em ADD COLUMN em todas as
versoes) -- a validacao de valores permitidos continua sendo feita pelo
proprio codigo da aplicacao (`inscricao/forms.py`) antes de gravar.
"""

COLUNAS_ESPERADAS = {
    "inscricoes": {
        "draft_uid": "TEXT",
        "cpf": "TEXT",
        "tipo_inscricao": "TEXT",
        "nome": "TEXT",
        "data_nascimento": "TEXT",
        "sexo": "TEXT",
        "nacionalidade": "TEXT",
        "uf_naturalidade": "TEXT",
        "naturalidade": "TEXT",
        "passaporte": "TEXT",
        "pais_origem": "TEXT",
        "naturalidade_estrangeira": "TEXT",
        "identidade_rg": "TEXT",
        "identidade_data_emissao": "TEXT",
        "uf_identidade": "TEXT",
        "orgao_emissor": "TEXT",
        "estado_civil": "TEXT",
        "tipo_sanguineo": "TEXT",
        "certificado_militar": "TEXT",
        "titulo_eleitoral": "TEXT",
        "titulo_eleitoral_zona": "TEXT",
        "titulo_eleitoral_secao": "TEXT",
        "uf_titulo_eleitoral": "TEXT",
        "nome_mae": "TEXT",
        "nome_pai": "TEXT",
        "email": "TEXT",
        "celular": "TEXT",
        "telefone": "TEXT",
        "senha_hash": "TEXT",
        "passo_atual": "INTEGER NOT NULL DEFAULT 1",
        "concluida": "INTEGER NOT NULL DEFAULT 0",
        "situacao": "TEXT NOT NULL DEFAULT 'pendente'",
        "protocolo": "TEXT",
        "prazo_estimado_dias": "INTEGER NOT NULL DEFAULT 5",
        "inscricao_crfmg": "TEXT",
        "criada_em": "TEXT",
        "atualizada_em": "TEXT",
        "concluida_em": "TEXT",
    },
    "enderecos": {
        "inscricao_id": "INTEGER",
        "cep": "TEXT",
        "logradouro": "TEXT",
        "numero": "TEXT",
        "complemento": "TEXT",
        "bairro": "TEXT",
        "cidade": "TEXT",
        "uf": "TEXT",
    },
    "dados_inscricao": {
        "inscricao_id": "INTEGER",
        "forma_ingresso": "TEXT",
    },
    "escolaridade": {
        "inscricao_id": "INTEGER",
        "instituicao": "TEXT",
        "data_colacao_grau": "TEXT",
        "uf_instituicao": "TEXT",
        "cidade_instituicao": "TEXT",
    },
    "termos_aceite": {
        "inscricao_id": "INTEGER",
        "aceite_veracidade": "INTEGER NOT NULL DEFAULT 0",
        "aceite_responsabilidade": "INTEGER NOT NULL DEFAULT 0",
        "aceito_em": "TEXT",
        "ip_origem": "TEXT",
    },
    "uploads": {
        "inscricao_id": "INTEGER",
        "tipo_documento": "TEXT",
        "nome_original": "TEXT",
        "nome_armazenado": "TEXT",
        "content_type": "TEXT",
        "tamanho_bytes": "INTEGER",
        "criado_em": "TEXT",
    },
}


def aplica_colunas_faltando(conn):
    for tabela, colunas in COLUNAS_ESPERADAS.items():
        linhas = conn.execute(f"PRAGMA table_info({tabela})").fetchall()
        if not linhas:
            continue  # tabela nao existe ainda -- schema.sql cuida disso
        existentes = {linha[1] for linha in linhas}  # PRAGMA table_info: (cid, name, type, ...)
        for nome_coluna, definicao in colunas.items():
            if nome_coluna not in existentes:
                conn.execute(f"ALTER TABLE {tabela} ADD COLUMN {nome_coluna} {definicao}")


# Migracao pontual: adiciona 'regular' as opcoes permitidas de `situacao`.
# SQLite nao suporta ALTER TABLE pra mudar um CHECK ja gravado na tabela --
# so da pra recriar a tabela inteira. Isso aqui e uma foto do schema no
# momento desta migracao (nao precisa ficar em sincronia com schema.sql pra
# sempre -- e so rodada uma vez por banco, verificada via sqlite_master).
_CREATE_INSCRICOES_COM_SITUACAO_REGULAR = """
CREATE TABLE inscricoes (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    draft_uid           TEXT NOT NULL UNIQUE,
    cpf                 TEXT NOT NULL,
    tipo_inscricao      TEXT NOT NULL CHECK (tipo_inscricao IN ('farmaceutico', 'tecnico')),
    nome                TEXT,
    data_nascimento     TEXT,
    sexo                TEXT CHECK (sexo IN ('F', 'M', 'O') OR sexo IS NULL),
    nacionalidade       TEXT CHECK (nacionalidade IN ('brasileira', 'naturalizado', 'estrangeira') OR nacionalidade IS NULL),
    uf_naturalidade     TEXT,
    naturalidade        TEXT,
    passaporte          TEXT,
    pais_origem         TEXT,
    naturalidade_estrangeira TEXT,
    identidade_rg       TEXT,
    identidade_data_emissao TEXT,
    uf_identidade       TEXT,
    orgao_emissor       TEXT,
    estado_civil        TEXT,
    tipo_sanguineo      TEXT,
    certificado_militar TEXT,
    titulo_eleitoral    TEXT,
    titulo_eleitoral_zona TEXT,
    titulo_eleitoral_secao TEXT,
    uf_titulo_eleitoral TEXT,
    nome_mae            TEXT,
    nome_pai            TEXT,
    email               TEXT,
    celular             TEXT,
    telefone            TEXT,
    senha_hash          TEXT,
    passo_atual         INTEGER NOT NULL DEFAULT 1,
    concluida           INTEGER NOT NULL DEFAULT 0,
    situacao            TEXT NOT NULL DEFAULT 'pendente' CHECK (situacao IN ('pendente', 'deferido', 'indeferido', 'regular')),
    protocolo            TEXT,
    prazo_estimado_dias  INTEGER NOT NULL DEFAULT 5,
    inscricao_crfmg      TEXT,
    criada_em           TEXT NOT NULL DEFAULT (datetime('now')),
    atualizada_em       TEXT NOT NULL DEFAULT (datetime('now')),
    concluida_em        TEXT
)
"""


def _situacao_ja_aceita_regular(conn):
    linha = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'inscricoes'"
    ).fetchone()
    return linha is not None and linha[0] is not None and "'regular'" in linha[0]


def migra_situacao_regular(conn):
    """Recria `inscricoes` com 'regular' no CHECK de `situacao`, preservando
    todos os dados e colunas (inclusive as que `aplica_colunas_faltando` ja
    tiver adicionado -- por isso essa funcao deve rodar DEPOIS dela).

    IMPORTANTE: `enderecos`/`escolaridade`/`andamentos`/etc tem FK com
    ON DELETE CASCADE pra `inscricoes`. Um simples `ALTER TABLE inscricoes
    RENAME TO x` faz o SQLite reescrever essas FKs pra apontar pra `x`
    automaticamente (com foreign_keys=ON); dar DROP em `x` depois disso
    dispara o CASCADE e apaga as linhas filhas -- sim, isso ja aconteceu
    aqui e derrubou dados de teste. Por isso seguimos a receita oficial do
    SQLite (https://www.sqlite.org/lang_altertable.html#otheralter): desliga
    foreign_keys, cria a tabela nova com nome temporario, copia os dados,
    DROPA a antiga, so DEPOIS renomeia a nova pro lugar (nunca o contrario),
    confere com PRAGMA foreign_key_check e religa foreign_keys no final."""
    if _situacao_ja_aceita_regular(conn):
        return

    colunas = [linha[1] for linha in conn.execute("PRAGMA table_info(inscricoes)").fetchall()]
    lista_colunas = ", ".join(colunas)
    # criada_em/atualizada_em foram adicionadas em algum momento via ADD COLUMN
    # sem DEFAULT (ver COLUNAS_ESPERADAS) -- linhas ja existentes na epoca
    # ficaram com elas NULL. A tabela nova declara as duas como NOT NULL, entao
    # o COALESCE evita quebrar a migracao nessas linhas antigas.
    origem = ", ".join(
        f"COALESCE({col}, datetime('now'))" if col in ("criada_em", "atualizada_em") else col
        for col in colunas
    )

    # PRAGMA foreign_keys so pode ser alterado fora de uma transacao aberta.
    conn.commit()
    fk_estava_ligado = bool(conn.execute("PRAGMA foreign_keys").fetchone()[0])
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.execute(
            _CREATE_INSCRICOES_COM_SITUACAO_REGULAR.replace(
                "CREATE TABLE inscricoes", "CREATE TABLE inscricoes_nova_situacao_regular"
            )
        )
        conn.execute(
            f"INSERT INTO inscricoes_nova_situacao_regular ({lista_colunas}) "
            f"SELECT {origem} FROM inscricoes"
        )
        conn.execute("DROP TABLE inscricoes")
        conn.execute("ALTER TABLE inscricoes_nova_situacao_regular RENAME TO inscricoes")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_inscricoes_cpf ON inscricoes (cpf)")

        problemas = conn.execute("PRAGMA foreign_key_check").fetchall()
        if problemas:
            conn.rollback()
            raise RuntimeError(f"migra_situacao_regular deixou FKs invalidas, revertido: {problemas}")

        conn.commit()
    finally:
        if fk_estava_ligado:
            conn.execute("PRAGMA foreign_keys = ON")
