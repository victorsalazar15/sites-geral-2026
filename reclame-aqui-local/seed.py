"""Popula o banco com dados de exemplo para desenvolvimento.

Uso: python seed.py
Apaga o banco existente e recria tudo do zero.
"""
import os
import sqlite3

from werkzeug.security import generate_password_hash

from app import DATABASE, init_db

SENHA_PADRAO = "123456"  # senha de todos os usuários de exemplo


def main():
    if os.path.exists(DATABASE):
        os.remove(DATABASE)
    init_db()

    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    senha = generate_password_hash(SENHA_PADRAO)

    consumidores = [
        ("Ana Souza", "ana@exemplo.com"),
        ("Bruno Lima", "bruno@exemplo.com"),
        ("Carla Mendes", "carla@exemplo.com"),
    ]
    ids_consumidores = []
    for nome, email in consumidores:
        cur = db.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, tipo) VALUES (?, ?, ?, 'consumidor')",
            (nome, email, senha),
        )
        ids_consumidores.append(cur.lastrowid)

    empresas = [
        ("Padaria Pão Dourado", "padaria@exemplo.com", "Alimentação", "Centro",
         "Padaria artesanal com pães, bolos e salgados feitos diariamente."),
        ("TecnoCell Assistência", "tecnocell@exemplo.com", "Tecnologia", "Centro",
         "Assistência técnica de celulares e notebooks."),
        ("Mercado Bom Preço", "mercado@exemplo.com", "Comércio", "Bairro Norte",
         "Mercado de bairro com hortifrúti e açougue."),
        ("Oficina do Carlão", "oficina@exemplo.com", "Serviços", "Bairro Sul",
         "Oficina mecânica especializada em carros nacionais."),
    ]
    ids_empresas = []
    for nome, email, categoria, cidade, descricao in empresas:
        cur = db.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, tipo) VALUES (?, ?, ?, 'empresa')",
            (nome, email, senha),
        )
        cur2 = db.execute(
            """
            INSERT INTO empresas (usuario_id, nome, categoria, cidade, descricao)
            VALUES (?, ?, ?, ?, ?)
            """,
            (cur.lastrowid, nome, categoria, cidade, descricao),
        )
        ids_empresas.append(cur2.lastrowid)

    # (consumidor, empresa, titulo, descricao, status, nota)
    reclamacoes = [
        (0, 0, "Bolo de aniversário entregue errado",
         "Encomendei um bolo de chocolate para sábado e recebi um bolo de "
         "cenoura sem cobertura. A festa ficou comprometida e ninguém resolveu na hora.",
         "resolvida", 4),
        (1, 1, "Celular voltou com a tela manchada",
         "Deixei o celular para trocar a bateria e quando busquei a tela estava "
         "com uma mancha escura no canto. Disseram que já estava assim, mas não estava.",
         "respondida", None),
        (2, 2, "Produto vencido na prateleira",
         "Comprei um iogurte que estava vencido há mais de uma semana. Só percebi "
         "em casa. Quero a troca e mais atenção com a validade dos produtos.",
         "aberta", None),
        (0, 3, "Orçamento não foi respeitado",
         "O orçamento da revisão foi de 450 reais e na retirada cobraram 780 "
         "sem me avisar de nenhum serviço extra. Me senti enganado.",
         "nao_resolvida", 1),
        (1, 0, "Atendimento demorado no balcão",
         "Esperei mais de 30 minutos para ser atendido em um dia de semana "
         "normal. Faltou organização na fila e funcionários no caixa.",
         "aberta", None),
    ]
    ids_reclamacoes = []
    for c, e, titulo, descricao, status, nota in reclamacoes:
        cur = db.execute(
            """
            INSERT INTO reclamacoes (consumidor_id, empresa_id, titulo, descricao, status, nota)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (ids_consumidores[c], ids_empresas[e], titulo, descricao, status, nota),
        )
        ids_reclamacoes.append(cur.lastrowid)

    # usuário da empresa = usuario_id da tabela empresas
    def usuario_da_empresa(idx):
        return db.execute(
            "SELECT usuario_id FROM empresas WHERE id = ?", (ids_empresas[idx],)
        ).fetchone()[0]

    respostas = [
        (0, usuario_da_empresa(0),
         "Olá Ana, pedimos desculpas pelo transtorno. Houve uma troca de etiquetas "
         "nos pedidos. Devolvemos o valor e enviamos o bolo correto sem custo."),
        (0, ids_consumidores[0],
         "A padaria me reembolsou e entregou o bolo certo no dia seguinte. Resolvido."),
        (1, usuario_da_empresa(1),
         "Bruno, analisamos as fotos do check-in do aparelho. Vamos trocar a tela "
         "sem custo como cortesia. Pode trazer o aparelho esta semana."),
        (3, usuario_da_empresa(3),
         "Os serviços extras foram necessários para a segurança do veículo. "
         "O valor cobrado está correto."),
        (3, ids_consumidores[0],
         "Nenhum serviço extra foi autorizado por mim. Não aceito a justificativa."),
    ]
    for rec_idx, autor_id, texto in respostas:
        db.execute(
            "INSERT INTO respostas (reclamacao_id, autor_id, texto) VALUES (?, ?, ?)",
            (ids_reclamacoes[rec_idx], autor_id, texto),
        )

    db.commit()
    db.close()
    print("Banco de dados criado com dados de exemplo.")
    print("Contas de teste (senha de todas: " + SENHA_PADRAO + ")")
    print("  Consumidores: ana@exemplo.com, bruno@exemplo.com, carla@exemplo.com")
    print("  Empresas: padaria@exemplo.com, tecnocell@exemplo.com, "
          "mercado@exemplo.com, oficina@exemplo.com")


if __name__ == "__main__":
    main()
