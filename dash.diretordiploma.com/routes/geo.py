# routes/geo.py
import os, re, requests
from flask import Blueprint, request, jsonify

bp = Blueprint("geo", __name__)

# Config só para o módulo de CEP (cada um com seu default)
VIACEP_URL      = os.environ.get("VIACEP_URL", "https://viacep.com.br/ws")
BRASILAPI_URL   = os.environ.get("BRASILAPI_URL", "https://brasilapi.com.br/api/cep/v1")
ZIPPOP_URL      = os.environ.get("ZIPPOP_URL", "https://api.zippopotam.us")
NOMINATIM_URL   = os.environ.get("NOMINATIM_URL", "https://nominatim.openstreetmap.org/search")
GEOCODE_TIMEOUT = float(os.environ.get("GEOCODE_TIMEOUT", "8.0"))

def _http_json(url, headers=None):
    try:
        r = requests.get(url, headers=headers or {}, timeout=GEOCODE_TIMEOUT)
        if r.status_code != 200: return None
        return r.json()
    except Exception:
        return None

def lookup_br(cep: str):
    cep = re.sub(r"\D", "", cep or "")
    if not re.fullmatch(r"\d{8}", cep): 
        return None

    # 1) ViaCEP
    j = _http_json(f"{VIACEP_URL}/{cep}/json/")
    if j and not j.get("erro"):
        return {
            "countryCode": "BR",
            "postal": cep,
            "state": j.get("uf"),
            "city": j.get("localidade"),
            "district": j.get("bairro"),
            "street": j.get("logradouro"),
            "provider": "viacep"
        }

    # 2) BrasilAPI (fallback)
    j = _http_json(f"{BRASILAPI_URL}/{cep}")
    if j and not j.get("errors"):
        return {
            "countryCode": "BR",
            "postal": cep,
            "state": j.get("state"),
            "city": j.get("city"),
            "district": j.get("neighborhood"),
            "street": j.get("street"),
            "provider": "brasilapi"
        }
    return None

def lookup_us(postal: str):
    j = _http_json(f"{ZIPPOP_URL}/us/{postal}")
    if not j: return None
    place = (j.get("places") or [{}])[0]
    return {
        "countryCode": "US",
        "postal": j.get("post code") or postal,
        "state": place.get("state abbreviation") or place.get("state"),
        "city": place.get("place name"),
        "provider": "zippopotam"
    }

def lookup_pt(postal: str):
    # normaliza 1234-567
    pc = str(postal or "").replace(" ", "")
    if re.fullmatch(r"\d{7}", pc): pc = f"{pc[:4]}-{pc[4:]}"
    if not re.fullmatch(r"\d{4}-\d{3}", pc): return None
    # Nominatim como fallback universal
    params = f"?format=json&addressdetails=1&countrycodes=pt&postalcode={pc}"
    j = _http_json(f"{NOMINATIM_URL}{params}", headers={"User-Agent":"coletor/1.0"})
    if not j: return None
    addr = (j[0] or {}).get("address", {})
    return {
        "countryCode": "PT",
        "postal": pc,
        "state": addr.get("state") or addr.get("region"),
        "city": addr.get("town") or addr.get("city") or addr.get("village"),
        "provider": "nominatim"
    }

def lookup_es(postal: str):
    if not re.fullmatch(r"\d{5}", str(postal or "")): return None
    params = f"?format=json&addressdetails=1&countrycodes=es&postalcode={postal}"
    j = _http_json(f"{NOMINATIM_URL}{params}", headers={"User-Agent":"coletor/1.0"})
    if not j: return None
    addr = (j[0] or {}).get("address", {})
    return {
        "countryCode": "ES",
        "postal": postal,
        "state": addr.get("state"),
        "city": addr.get("city") or addr.get("town") or addr.get("village"),
        "provider": "nominatim"
    }

def lookup_generic(country_code: str, postal: str):
    # último recurso: Zippopotam (cobre vários países) -> Nominatim
    j = _http_json(f"{ZIPPOP_URL}/{country_code.lower()}/{postal}")
    if j:
        place = (j.get("places") or [{}])[0]
        return {
            "countryCode": country_code.upper(),
            "postal": j.get("post code") or postal,
            "state": place.get("state"),
            "city": place.get("place name"),
            "provider": "zippopotam"
        }
    params = f"?format=json&addressdetails=1&countrycodes={country_code.lower()}&postalcode={postal}"
    j = _http_json(f"{NOMINATIM_URL}{params}", headers={"User-Agent":"coletor/1.0"})
    if j:
        addr = (j[0] or {}).get("address", {})
        return {
            "countryCode": country_code.upper(),
            "postal": postal,
            "state": addr.get("state") or addr.get("region"),
            "city": addr.get("city") or addr.get("town") or addr.get("village"),
            "provider": "nominatim"
        }
    return None

@bp.post("/postal")
def postal():
    """
    Body JSON: { "pais": "BR|PT|ES|US|...", "postal": "CEP/Código" }
    Retorna: { ok, countryCode, postal, state, city, district?, street?, provider }
    """
    if not request.is_json:
        return jsonify(ok=False, error="expected application/json"), 415
    data = request.get_json(silent=True) or {}
    pais = (data.get("pais") or "").upper()
    postal = (data.get("postal") or "").strip()

    if not pais or not postal:
        return jsonify(ok=False, error="pais e postal obrigatórios"), 400

    res = None
    if pais == "BR":
        res = lookup_br(postal)
    elif pais == "US":
        res = lookup_us(postal)
    elif pais == "PT":
        res = lookup_pt(postal)
    elif pais == "ES":
        res = lookup_es(postal)
    else:
        res = lookup_generic(pais, postal)

    if not res:
        return jsonify(ok=False, error="não encontrado"), 404
    return jsonify(ok=True, **res)

@bp.get("/ping")
def ping():
    return jsonify(ok=True)
