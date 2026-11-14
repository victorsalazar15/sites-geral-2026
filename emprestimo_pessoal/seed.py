"""Popula o banco com dados de exemplo.

    python seed.py

Nao remove nada: apenas insere clientes/emprestimos que ainda nao existem.
"""

from datetime import date
from decimal import Decimal

from dateutil.relativedelta import relativedelta
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Cliente, SistemaAmortizacao
from app.services.emprestimo_service import criar_emprestimo, registrar_pagamento

CLIENTES = [
    ("Ana Paula Moreira", "529.982.247-25", "(11) 98877-1122", "ana.moreira@exemplo.com"),
    ("Bruno Carvalho Lima", "111.444.777-35", "(21) 99654-3300", "bruno.lima@exemplo.com"),
    ("Carla Souza Nunes", "390.533.447-05", "(31) 98123-4567", "carla.nunes@exemplo.com"),
]


def main() -> None:
    hoje = date.today()

    with SessionLocal() as db:
        criados = []
        for nome, cpf, telefone, email in CLIENTES:
            cliente = db.scalar(select(Cliente).where(Cliente.cpf == cpf))
            if cliente is None:
                cliente = Cliente(nome=nome, cpf=cpf, telefone=telefone, email=email)
                db.add(cliente)
                db.commit()
                db.refresh(cliente)
                criados.append(cliente)
                print(f"Cliente criado: {nome}")
            else:
                print(f"Cliente ja existia: {nome}")

        if not criados:
            print("Nada a fazer: os clientes de exemplo ja estao cadastrados.")
            return

        # Emprestimo 1: Price, ja com 3 meses corridos e 2 parcelas pagas.
        emp1 = criar_emprestimo(
            db,
            cliente_id=criados[0].id,
            valor_principal=Decimal("10000.00"),
            taxa_juros_mensal=Decimal("2.5"),
            num_parcelas=12,
            sistema=SistemaAmortizacao.PRICE,
            data_liberacao=hoje - relativedelta(months=3),
            data_primeiro_vencimento=hoje - relativedelta(months=2),
            observacoes="Emprestimo de exemplo com pagamentos em dia.",
        )
        for parcela in emp1.parcelas[:2]:
            registrar_pagamento(
                db,
                parcela_id=parcela.id,
                valor=parcela.valor_previsto,
                data_pagamento=parcela.vencimento,
                forma="PIX",
            )
        print(f"Emprestimo #{emp1.id} criado com 2 parcelas pagas.")

        # Emprestimo 2: SAC, com a primeira parcela em atraso.
        if len(criados) > 1:
            emp2 = criar_emprestimo(
                db,
                cliente_id=criados[1].id,
                valor_principal=Decimal("6000.00"),
                taxa_juros_mensal=Decimal("3.0"),
                num_parcelas=10,
                sistema=SistemaAmortizacao.SAC,
                data_liberacao=hoje - relativedelta(months=2),
                data_primeiro_vencimento=hoje - relativedelta(months=1),
                observacoes="Exemplo de carteira com inadimplencia.",
            )
            print(f"Emprestimo #{emp2.id} criado com parcela em atraso.")

        # Emprestimo 3: sem juros, tudo a vencer.
        if len(criados) > 2:
            emp3 = criar_emprestimo(
                db,
                cliente_id=criados[2].id,
                valor_principal=Decimal("2400.00"),
                taxa_juros_mensal=Decimal("0"),
                num_parcelas=6,
                sistema=SistemaAmortizacao.PRICE,
                data_liberacao=hoje,
                data_primeiro_vencimento=hoje + relativedelta(months=1),
                observacoes="Emprestimo sem juros para familiar.",
            )
            print(f"Emprestimo #{emp3.id} criado sem juros.")

    print("Dados de exemplo prontos.")


if __name__ == "__main__":
    main()
