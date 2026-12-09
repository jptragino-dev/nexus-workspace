"""Tabela de planos de demonstração (fonte única para seed e sincronização)."""

from decimal import Decimal

PLANS: list[tuple[str, str, Decimal]] = [
    ("Estação de Trabalho - Diária", "Utilização diária", Decimal("60.00")),
    ("Estação de Trabalho - Semanal", "Utilização semanal", Decimal("200.00")),
    ("Estação de Trabalho - Mensal", "Utilização mensal", Decimal("700.00")),
    ("Sala Privativa - Diária", "Utilização diária", Decimal("120.00")),
    ("Sala Privativa - Mensal (4 horas)", "Plano mensal de 4 horas", Decimal("650.00")),
    ("Sala Privativa - Mensal (8 horas)", "Plano mensal de 8 horas", Decimal("900.00")),
    ("Sala de Reunião - 2 horas", "Reserva de 2 horas", Decimal("120.00")),
    ("Sala de Reunião - 4 horas", "Reserva de 4 horas", Decimal("200.00")),
    ("Sala de Reunião - 8 horas", "Reserva de 8 horas", Decimal("380.00")),
    ("Sala de Treinamento - 2 horas", "Reserva de 2 horas", Decimal("60.00")),
    ("Sala de Treinamento - 4 horas", "Reserva de 4 horas", Decimal("200.00")),
    ("Sala de Treinamento - 8 horas", "Reserva de 8 horas", Decimal("700.00")),
    ("Endereço Fiscal - Caixa Postal", "Serviço mensal de caixa postal", Decimal("105.00")),
]
