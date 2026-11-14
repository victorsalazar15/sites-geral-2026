#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gerador_seeds.py - Gerador e validador em massa de seeds Bitcoin.

O que faz:
  1) Gera seeds aleatorias de 12 palavras (lista BIP39, 2048 palavras).
  2) Valida CADA seed em dois padroes:
       - BIP39  (checksum SHA-256 embutido)
       - Electrum (HMAC-SHA512 "Seed version")
  3) Para PROVAR que funciona, planta a seed conhecida do usuario
     em uma posicao aleatoria do lote. Quando o validador a encontra,
     mostra na tela com destaque.
  4) Imprime estatisticas em tempo real a cada 10 segundos.

Uso:
    pip install bip-utils
    python gerador_seeds.py                  # modo padrao: 100.000 seeds
    python gerador_seeds.py 500000           # gerar/testar 500 mil seeds
    python gerador_seeds.py 0               # loop infinito (Ctrl+C para parar)

A seed nunca sai da maquina. Nenhuma consulta de rede e feita aqui.
"""

import sys
import time
import hmac
import hashlib
import unicodedata
import random
import os

from bip_utils import Bip39MnemonicValidator

# ----------------------------------------------------------------------
# Configuracao
SEED_CONHECIDA = "hybrid divorce theory mandate hidden trophy adjust tribe unusual cruise tuna crop"
TOTAL_PADRAO = 100_000       # seeds a gerar (0 = infinito)
INTERVALO_STATS = 10         # segundos entre impressoes de estatisticas
# ----------------------------------------------------------------------

# Carrega a wordlist BIP39 (2048 palavras) direto do pacote
import bip_utils as _bu
_wl_path = os.path.join(os.path.dirname(_bu.__file__), "bip", "bip39", "wordlist", "english.txt")
with open(_wl_path, encoding="utf-8") as _f:
    WORDLIST = [linha.strip() for linha in _f if linha.strip()]
assert len(WORDLIST) == 2048, "Wordlist BIP39 deveria ter 2048 palavras, tem {}".format(len(WORDLIST))


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).lower()
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.split())


def valida_bip39(frase: str) -> bool:
    try:
        return Bip39MnemonicValidator().IsValid(frase)
    except Exception:
        return False


def tipo_electrum(frase: str):
    h = hmac.new(b"Seed version", norm(frase).encode("utf-8"), hashlib.sha512).hexdigest()
    prefixos = {"100": "segwit", "01": "standard", "101": "2fa", "102": "2fa_segwit"}
    for p, nome in prefixos.items():
        if h.startswith(p):
            return nome
    return None


def gera_seed_aleatoria() -> str:
    """Gera 12 palavras aleatorias da wordlist BIP39 (sem checksum -- maioria invalida)."""
    return " ".join(random.choice(WORDLIST) for _ in range(12))


def main():
    total = int(sys.argv[1]) if len(sys.argv) > 1 else TOTAL_PADRAO
    infinito = (total == 0)

    # Posicao aleatoria onde plantar a seed conhecida (prova de funcionamento)
    if infinito:
        pos_plantada = random.randint(500, 5000)
    else:
        pos_plantada = random.randint(int(total * 0.3), int(total * 0.7))

    print("=" * 70)
    print("GERADOR E VALIDADOR DE SEEDS BITCOIN")
    print("=" * 70)
    print("Wordlist         : BIP39 English (2048 palavras)")
    print("Seeds a gerar    : {}".format("INFINITO (Ctrl+C)" if infinito else "{:,}".format(total)))
    print("Validacao        : BIP39 checksum + Electrum HMAC-SHA512")
    print("Seed de prova    : plantada na posicao #{:,}".format(pos_plantada))
    print("=" * 70)
    print()

    stats = {
        "geradas": 0,
        "bip39_validas": 0,
        "electrum_validas": 0,
        "plantada_encontrada": False,
    }

    t_inicio = time.perf_counter()
    t_ultimo_stats = t_inicio
    i = 0

    try:
        while infinito or i < total:
            # Gera a seed (ou planta a conhecida)
            if i == pos_plantada:
                frase = SEED_CONHECIDA
            else:
                frase = gera_seed_aleatoria()

            # Valida BIP39
            eh_bip39 = valida_bip39(frase)

            # Valida Electrum
            tipo_elec = tipo_electrum(frase)

            stats["geradas"] += 1

            if eh_bip39:
                stats["bip39_validas"] += 1

            if tipo_elec:
                stats["electrum_validas"] += 1

            # Mostra qualquer seed valida encontrada
            if eh_bip39 or tipo_elec:
                marcador = ""
                if frase == SEED_CONHECIDA:
                    stats["plantada_encontrada"] = True
                    marcador = "  <<<< SEED CONHECIDA ENCONTRADA!"

                formatos = []
                if eh_bip39:
                    formatos.append("BIP39")
                if tipo_elec:
                    formatos.append("Electrum-{}".format(tipo_elec))

                print("[#{:>10,}] VALIDA ({})  {}{}".format(
                    i + 1, " + ".join(formatos), frase, marcador))

            # Estatisticas periodicas
            agora = time.perf_counter()
            if agora - t_ultimo_stats >= INTERVALO_STATS:
                dt = agora - t_inicio
                taxa = stats["geradas"] / dt
                print("--- {:,.0f} seeds em {:.1f}s | {:.0f} seeds/s | "
                      "BIP39 validas: {:,} | Electrum validas: {:,} ---".format(
                    stats["geradas"], dt, taxa,
                    stats["bip39_validas"], stats["electrum_validas"]))
                t_ultimo_stats = agora

            i += 1

    except KeyboardInterrupt:
        print("\n\n[Interrompido pelo usuario]")

    # Resultado final
    dt_total = time.perf_counter() - t_inicio
    taxa = stats["geradas"] / dt_total if dt_total > 0 else 0

    print()
    print("=" * 70)
    print("RESULTADO FINAL")
    print("=" * 70)
    print("Seeds geradas/testadas : {:,}".format(stats["geradas"]))
    print("Tempo total            : {:.2f} s".format(dt_total))
    print("Velocidade media       : {:,.0f} seeds/s".format(taxa))
    print("-" * 70)
    print("BIP39 validas          : {:,}  ({:.4f}%)".format(
        stats["bip39_validas"],
        stats["bip39_validas"] / stats["geradas"] * 100 if stats["geradas"] else 0))
    print("Electrum validas       : {:,}  ({:.6f}%)".format(
        stats["electrum_validas"],
        stats["electrum_validas"] / stats["geradas"] * 100 if stats["geradas"] else 0))
    print("Seed conhecida achada  : {}".format(
        "SIM (posicao #{:,})".format(pos_plantada + 1) if stats["plantada_encontrada"]
        else "NAO (nao chegou la)"))
    print("-" * 70)

    # A licao
    ratio_bip39 = stats["bip39_validas"] / stats["geradas"] * 100 if stats["geradas"] else 0
    print()
    print("OBSERVACAO:")
    print("  De {:,} seeds aleatorias, apenas {:,} ({:.4f}%) tinham checksum BIP39 valido.".format(
        stats["geradas"], stats["bip39_validas"], ratio_bip39))
    print("  Isso porque so 1 em cada 256 combinacoes de 12 palavras passa no checksum.")
    print("  Mesmo assim, {:,.0f} seeds validas por segundo nao e nada".format(taxa / 256))
    print("  contra 3.4 x 10^38 seeds possiveis.")
    print("=" * 70)


if __name__ == "__main__":
    main()
