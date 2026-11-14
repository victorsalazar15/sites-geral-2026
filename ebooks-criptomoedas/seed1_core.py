# -*- coding: utf-8 -*-
"""
seed1_core.py - Nucleo do gerador/varredor "seed1".

Objetivos:
- Dois modos de gerador: BIP39 (caca-niquel de palavras, com checksum correto)
  e brainwallet (texto -> SHA256 -> chave).
- Cobertura COMPLETA de enderecos por candidato, pra nunca perder um acerto:
    * BIP39 -> BIP44 (1...), BIP49 (3...), BIP84 (bc1q), BIP86 (bc1p)
    * brainwallet/chave crua -> P2PKH comprimida E nao-comprimida, P2SH-P2WPKH,
      P2WPKH, P2TR
    * Electrum V2 -> standard (P2PKH) e segwit (P2WPKH)
- Derivacao rapida em C: coincurve (secp256k1) + pycryptodome (RIPEMD160).

Nao faz I/O de rede nem banco: so transforma entrada -> enderecos.
Validado contra bip_utils em valida_seed1.py (0 divergencias esperadas).
"""
import os
import glob
import hmac
import hashlib
import unicodedata

import coincurve
from Crypto.Hash import RIPEMD160

SECP_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
HARD = 0x80000000

# ---------------------------------------------------------------- hashes
def _ripemd160(b):
    h = RIPEMD160.new()
    h.update(b)
    return h.digest()

def _sha256(b):
    return hashlib.sha256(b).digest()

def hash160(b):
    return _ripemd160(_sha256(b))

# ---------------------------------------------------------------- base58check
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"

def b58check(payload):
    chk = _sha256(_sha256(payload))[:4]
    raw = payload + chk
    n = int.from_bytes(raw, "big")
    s = ""
    while n > 0:
        n, r = divmod(n, 58)
        s = _B58[r] + s
    pad = len(raw) - len(raw.lstrip(b"\x00"))
    return "1" * pad + s

# ---------------------------------------------------------------- bech32 / bech32m
_CH = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_GEN = [0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3]

def _polymod(values):
    chk = 1
    for v in values:
        b = chk >> 25
        chk = ((chk & 0x1ffffff) << 5) ^ v
        for i in range(5):
            if (b >> i) & 1:
                chk ^= _GEN[i]
    return chk

def _hrp_expand(hrp):
    return [ord(x) >> 5 for x in hrp] + [0] + [ord(x) & 31 for x in hrp]

def _create_checksum(hrp, data, const):
    values = _hrp_expand(hrp) + data + [0, 0, 0, 0, 0, 0]
    polymod = _polymod(values) ^ const
    return [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]

def _convertbits(data, frombits, tobits, pad=True):
    acc = 0
    bits = 0
    ret = []
    maxv = (1 << tobits) - 1
    for value in data:
        acc = (acc << frombits) | value
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad and bits:
        ret.append((acc << (tobits - bits)) & maxv)
    return ret

def segwit_encode(witver, witprog, hrp="bc"):
    # BIP173 (bech32) para v0, BIP350 (bech32m) para v1+
    const = 1 if witver == 0 else 0x2bc830a3
    data = [witver] + _convertbits(list(witprog), 8, 5)
    return hrp + "1" + "".join(_CH[d] for d in data + _create_checksum(hrp, data, const))

# ---------------------------------------------------------------- chave publica
def pub_from_priv(priv32, compressed=True):
    return coincurve.PublicKey.from_valid_secret(priv32).format(compressed=compressed)

# ---------------------------------------------------------------- enderecos
def addr_p2pkh(pub):
    """Legacy 1... (funciona com pubkey comprimida OU nao-comprimida)."""
    return b58check(b"\x00" + hash160(pub))

def addr_p2sh_p2wpkh(pub_comp):
    """P2SH-SegWit 3... (sempre pubkey comprimida)."""
    redeem = b"\x00\x14" + hash160(pub_comp)
    return b58check(b"\x05" + hash160(redeem))

def addr_p2wpkh(pub_comp):
    """SegWit nativo bc1q... (sempre pubkey comprimida)."""
    return segwit_encode(0, hash160(pub_comp))

def _tagged_hash(tag, msg):
    t = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(t + t + msg).digest()

def addr_p2tr(pub_comp):
    """Taproot bc1p... (BIP341: tweak da chave interna x-only)."""
    x = pub_comp[1:]                                  # x-only interno
    P = coincurve.PublicKey(b"\x02" + x)              # lift_x: Y par
    t = _tagged_hash("TapTweak", x)
    Q = coincurve.PublicKey.combine_keys(
        [P, coincurve.PublicKey.from_valid_secret(t)])
    return segwit_encode(1, Q.format(compressed=True)[1:])

# ---------------------------------------------------------------- BIP32
def bip32_master(seed):
    I = hmac.new(b"Bitcoin seed", seed, hashlib.sha512).digest()
    return int.from_bytes(I[:32], "big"), I[32:]

def bip32_ckd(k, c, idx):
    if idx & HARD:
        data = b"\x00" + k.to_bytes(32, "big") + idx.to_bytes(4, "big")
    else:
        data = pub_from_priv(k.to_bytes(32, "big"), True) + idx.to_bytes(4, "big")
    I = hmac.new(c, data, hashlib.sha512).digest()
    return (int.from_bytes(I[:32], "big") + k) % SECP_N, I[32:]

def bip32_derive_priv(seed, path):
    k, c = bip32_master(seed)
    for idx in path:
        k, c = bip32_ckd(k, c, idx)
    return k.to_bytes(32, "big")

PATH44 = [HARD + 44, HARD, HARD, 0, 0]
PATH49 = [HARD + 49, HARD, HARD, 0, 0]
PATH84 = [HARD + 84, HARD, HARD, 0, 0]
PATH86 = [HARD + 86, HARD, HARD, 0, 0]

# ---------------------------------------------------------------- BIP39
_WORDS = None

def wordlist():
    global _WORDS
    if _WORDS is None:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bip39_english.txt")
        _WORDS = open(p, encoding="utf-8").read().split()
        if len(_WORDS) != 2048:
            raise RuntimeError("wordlist BIP39 deveria ter 2048, tem %d" % len(_WORDS))
    return _WORDS

def bip39_seed(mnemonic, passphrase=""):
    return hashlib.pbkdf2_hmac(
        "sha512", mnemonic.encode("utf-8"),
        ("mnemonic" + passphrase).encode("utf-8"), 2048, 64)

def addrs_from_bip39(mnemonic, passphrase=""):
    """Os 4 enderecos padrao de uma seed BIP39."""
    seed = bip39_seed(mnemonic, passphrase)
    return {
        "bip44_p2pkh": addr_p2pkh(pub_from_priv(bip32_derive_priv(seed, PATH44), True)),
        "bip49_p2sh":  addr_p2sh_p2wpkh(pub_from_priv(bip32_derive_priv(seed, PATH49), True)),
        "bip84_p2wpkh": addr_p2wpkh(pub_from_priv(bip32_derive_priv(seed, PATH84), True)),
        "bip86_p2tr":  addr_p2tr(pub_from_priv(bip32_derive_priv(seed, PATH86), True)),
    }

def gen_bip39_mnemonic():
    """Gera uma seed BIP39 de 12 palavras JA com checksum valido (caca-niquel:
    11 palavras livres + a 12a que fecha a trava). Todo giro sai valido."""
    ent = os.urandom(16)                     # 128 bits
    h = hashlib.sha256(ent).digest()
    bits = (int.from_bytes(ent, "big") << 4) | (h[0] >> 4)   # 132 bits
    w = wordlist()
    return " ".join(w[(bits >> (11 * (11 - i))) & 2047] for i in range(12))

# ---------------------------------------------------------------- chave crua / brainwallet
def addrs_from_priv(priv32):
    """Cobertura completa de UMA chave privada crua (brainwallet/WIF/hex)."""
    pc = pub_from_priv(priv32, True)
    pu = pub_from_priv(priv32, False)
    return {
        "p2pkh_comp":   addr_p2pkh(pc),
        "p2pkh_uncomp": addr_p2pkh(pu),
        "p2sh_p2wpkh":  addr_p2sh_p2wpkh(pc),
        "p2wpkh":       addr_p2wpkh(pc),
        "p2tr":         addr_p2tr(pc),
    }

def brainwallet_priv(text):
    """Brainwallet classica: chave privada = SHA256(texto)."""
    return hashlib.sha256(text.encode("utf-8")).digest()

# ---------------------------------------------------------------- Electrum V2
def electrum_v2_is_valid(mnemonic):
    """Electrum valida pelo prefixo de versao (HMAC 'Seed version')."""
    h = hmac.new(b"Seed version", mnemonic.encode("utf-8"), hashlib.sha512).hexdigest()
    return h.startswith(("01", "100", "101"))

def electrum_v2_seed(mnemonic, passphrase=""):
    return hashlib.pbkdf2_hmac(
        "sha512", mnemonic.encode("utf-8"),
        ("electrum" + passphrase).encode("utf-8"), 2048, 64)

def addrs_from_electrum_v2(mnemonic, passphrase=""):
    """Primeiro endereco de recebimento Electrum V2: standard (P2PKH, m/0/0)
    e segwit (P2WPKH, m/0'/0/0)."""
    seed = electrum_v2_seed(mnemonic, passphrase)
    std = bip32_derive_priv(seed, [0, 0])
    seg = bip32_derive_priv(seed, [HARD + 0, 0, 0])
    return {
        "electrum_std_p2pkh": addr_p2pkh(pub_from_priv(std, True)),
        "electrum_seg_p2wpkh": addr_p2wpkh(pub_from_priv(seg, True)),
    }


# ---------------------------------------------------------------- itens p/ deteccao (addr + hash160)
# Cada item = (tipo, endereco, hash160_ou_None). O hash160 serve pro bloom de
# SALDO (funded_p2wpkh, indexado por hash160); endereco serve pro bloom de
# ATIVIDADE (indexado pela string). None = tipo que o bloom de saldo nao cobre
# (P2SH/Taproot/Electrum) - nesses a confirmacao de saldo vem do no.
def itens_priv(priv32):
    pc = pub_from_priv(priv32, True)
    pu = pub_from_priv(priv32, False)
    hc = hash160(pc)
    hu = hash160(pu)
    return [
        ("p2pkh_comp",   b58check(b"\x00" + hc), hc),
        ("p2pkh_uncomp", b58check(b"\x00" + hu), hu),
        ("p2sh_p2wpkh",  addr_p2sh_p2wpkh(pc),   None),
        ("p2wpkh",       segwit_encode(0, hc),   hc),
        ("p2tr",         addr_p2tr(pc),          None),
    ]

def itens_bip39(mnemonic, passphrase=""):
    seed = bip39_seed(mnemonic, passphrase)
    pc44 = pub_from_priv(bip32_derive_priv(seed, PATH44), True)
    h44 = hash160(pc44)
    pc49 = pub_from_priv(bip32_derive_priv(seed, PATH49), True)
    pc84 = pub_from_priv(bip32_derive_priv(seed, PATH84), True)
    h84 = hash160(pc84)
    pc86 = pub_from_priv(bip32_derive_priv(seed, PATH86), True)
    itens = [
        ("bip44_p2pkh",  b58check(b"\x00" + h44), h44),
        ("bip49_p2sh",   addr_p2sh_p2wpkh(pc49),  None),
        ("bip84_p2wpkh", segwit_encode(0, h84),   h84),
        ("bip86_p2tr",   addr_p2tr(pc86),         None),
    ]
    if electrum_v2_is_valid(mnemonic):
        for tipo, a in addrs_from_electrum_v2(mnemonic).items():
            itens.append((tipo, a, None))
    return itens


# ---------------------------------------------------------------- WIF (pra importar na Electrum)
def wif(priv32, compressed=True):
    return b58check(b"\x80" + priv32 + (b"\x01" if compressed else b""))

def wif_do_achado(modo, entrada, tipo):
    """Chave privada em WIF daquele achado (comprimida/nao-comprimida conforme o tipo)."""
    try:
        if modo == "brainwallet":
            return wif(brainwallet_priv(entrada), tipo != "p2pkh_uncomp")
        seed = bip39_seed(entrada)
        paths = {"bip44_p2pkh": PATH44, "bip49_p2sh": PATH49,
                 "bip84_p2wpkh": PATH84, "bip86_p2tr": PATH86}
        if tipo in paths:
            return wif(bip32_derive_priv(seed, paths[tipo]), True)
        if tipo.startswith("electrum_std"):
            return wif(bip32_derive_priv(electrum_v2_seed(entrada), [0, 0]), True)
        if tipo.startswith("electrum_seg"):
            return wif(bip32_derive_priv(electrum_v2_seed(entrada), [HARD + 0, 0, 0]), True)
    except Exception:
        return None
    return None


# ---------------------------------------------------------------- dicionario (brainwallet PT)
_SUFIXOS = ("123", "1", "2024", "2025", "10")

def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))

def mutacoes(frase):
    """Formas que uma pessoa realmente digitaria a MESMA ideia (cada uma gera
    um endereco diferente). Testar varias cobre o jeito que a pessoa escreveu."""
    base = frase.strip()
    if not base:
        return []
    out = []
    visto = set()
    low = base.lower()
    cru = [base, low, low.replace(" ", ""), base.replace(" ", ""),
           base.title(), base.capitalize()]
    for v in cru + [sem_acento(x) for x in cru]:
        if v and v not in visto:
            visto.add(v)
            out.append(v)
    compact = sem_acento(low.replace(" ", ""))
    for suf in _SUFIXOS:
        c = compact + suf
        if c not in visto:
            visto.add(c)
            out.append(c)
    return out

def iter_fontes(dir_fontes):
    """Le TODOS os .txt da pasta, uma linha por vez (streaming, escala)."""
    for arq in sorted(glob.glob(os.path.join(dir_fontes, "*.txt"))):
        try:
            with open(arq, encoding="utf-8", errors="ignore") as f:
                for linha in f:
                    linha = linha.rstrip("\n").rstrip("\r")
                    if linha:
                        yield linha
        except Exception:
            continue

def candidatos_brain(dir_fontes):
    """Cada linha das fontes vira varios candidatos (as mutacoes), em ordem,
    sem repetir. Metodico e resumivel por indice."""
    for linha in iter_fontes(dir_fontes):
        for m in mutacoes(linha):
            yield m


if __name__ == "__main__":
    # Fumaca rapida
    m = gen_bip39_mnemonic()
    print("seed gerada:", m)
    for k, v in addrs_from_bip39(m).items():
        print("  ", k, v)
    print("brainwallet 'Lucas Silva':")
    for k, v in addrs_from_priv(brainwallet_priv("Lucas Silva")).items():
        print("  ", k, v)
