"""
FNE API Routes - Facturation électronique DGI
"""

import asyncio
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List, Optional, Any, Dict
from datetime import datetime
from io import BytesIO
from pydantic import BaseModel, Field

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User
from app.models.fne import ConfigFNE, CertificationFNE, LogFNE
from app.models.document import Document
from app.schemas.fne import *
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/fne", tags=["FNE Certification"])


@router.get("/config", response_model=ConfigFNEResponse)
async def get_config_fne(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Configuration FNE utilisateur"""
    config = db.query(ConfigFNE).filter(
        ConfigFNE.user_id == current_user.id
    ).first()
    
    if not config:
        raise HTTPException(status_code=404, detail="Configuration FNE non trouvée")
    
    return config


@router.post("/config", response_model=ConfigFNEResponse, status_code=status.HTTP_201_CREATED)
async def create_config_fne(
    config_data: ConfigFNECreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Créer configuration FNE"""
    existing = db.query(ConfigFNE).filter(
        ConfigFNE.user_id == current_user.id
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Configuration FNE existe déjà")
    
    new_config = ConfigFNE(
        user_id=current_user.id,
        **config_data.dict()
    )
    
    db.add(new_config)
    db.commit()
    db.refresh(new_config)
    
    return new_config


@router.put("/config", response_model=ConfigFNEResponse)
async def update_config_fne(
    config_update: ConfigFNEUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Modifier configuration FNE"""
    config = db.query(ConfigFNE).filter(
        ConfigFNE.user_id == current_user.id
    ).first()
    
    if not config:
        raise HTTPException(status_code=404, detail="Configuration FNE non trouvée")
    
    update_data = config_update.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(config, field, value)
    
    db.commit()
    db.refresh(config)
    
    return config


# ── FNE Payload helpers (parité SageToFneConverter Windows) ──────────────────

def _fne_clean_phone(phone: str, fallback: str = "0700000000") -> str:
    import re as _re
    d = _re.sub(r'\D', '', str(phone or ''))
    if len(d) == 8:   d = '225' + d
    elif len(d) == 10 and d.startswith('0'): d = '225' + d[1:]
    return (d[:12] if d else fallback) or fallback


def _fne_tva_code(rate, zero_code: str = "TVAC") -> str:
    """Map TVA rate (%) to DGI code (FNE.txt Annexe 1)."""
    r = float(rate or 0)
    if r >= 18:  return "TVA"
    if r >= 9:   return "TVAB"
    if r > 0:    return "TVAB"
    return zero_code or "TVAC"


def _fne_resolve_payment(raw_method: str, payment_map: Optional[Dict] = None) -> str:
    """Map Sage/Windows payment label to DGI paymentMethod value."""
    # Windows fne_converter.py PAYMENT_METHOD_MAPPING
    _DEFAULT_MAP: Dict[str, str] = {
        "especes":       "cash",         "espèces":       "cash",
        "cash":          "cash",         "liquide":       "cash",
        "mobile":        "mobile-money", "mobile money":  "mobile-money",
        "wave":          "mobile-money", "orange money":  "mobile-money",
        "mtn":           "mobile-money", "moov":          "mobile-money",
        "airtel":        "mobile-money", "flooz":         "mobile-money",
        "cb":            "card",         "carte":         "card",
        "card":          "card",         "visa":          "card",
        "mastercard":    "card",         "carte bancaire":"card",
        "cheque":        "check",        "chèque":        "check",
        "check":         "check",
        "virement":      "transfer",     "transfer":      "transfer",
        "vif":           "transfer",     "virement bancaire":"transfer",
        "terme":         "deferred",     "à terme":       "deferred",
        "credit":        "deferred",     "crédit":        "deferred",
        "deferred":      "deferred",
    }
    merged = {**_DEFAULT_MAP, **(payment_map or {})}
    key = str(raw_method or '').strip().lower()
    if key in merged:
        return merged[key]
    # Prefix match
    for k, v in merged.items():
        if key.startswith(k) or k.startswith(key):
            return v
    return raw_method or "cash"


def _fne_detect_template(client_name: str, ncc: str, config: Any) -> str:
    """Auto-detect B2B / B2C / B2G / B2F — parité Windows determine_template()."""
    import json as _json
    name_up = str(client_name or '').upper()
    # B2G: government keywords
    raw_kw = getattr(config, 'gov_keywords', None) or "MINISTERE,ETAT,GOUVERNEMENT,DGBF,DGI,TRESOR"
    try:
        gov_kw = [k.strip().upper() for k in str(raw_kw).split(',') if k.strip()]
    except Exception:
        gov_kw = ["MINISTERE", "ETAT", "GOUVERNEMENT"]
    for kw in gov_kw:
        if kw and kw in name_up:
            return "B2G"
    # B2F: financial institution keywords
    fi_kw = ["BANQUE", "SGBCI", "BICICI", "NSIA", "CORIS", "ORABANK", "UBA",
              "ECOBANK", "ACCESS BANK", "ASSURANCE", "MICROFINANCE", "SIB"]
    for kw in fi_kw:
        if kw in name_up:
            return "B2F"
    # B2B: has NCC
    if ncc and str(ncc).strip():
        return "B2B"
    # B2C: fallback
    return "B2C"


def _fne_load_payment_map(config: Any) -> Dict[str, str]:
    import json as _json
    raw = getattr(config, 'payment_map_json', None) or ''
    if raw:
        try:
            return _json.loads(raw) if isinstance(raw, str) else dict(raw)
        except Exception:
            pass
    return {}


def _build_dgi_payload(document: Any, config: Any, items: Optional[List[Dict]] = None) -> Dict[str, Any]:
    """
    Construit le payload DGI complet selon la spec officielle FNE.
    Parité avec SageToFneConverter.convert_invoice_to_fne() Windows (fne_converter.py).
    Inclut: template auto-detection, gov_keywords B2G, payment map, TVA codes, fallbacks.
    """
    zero_code = getattr(config, 'zero_vat_default_code', None) or "TVAC"
    fb_name  = getattr(config, 'client_fallback_name',  None) or "CLIENT"
    fb_phone = getattr(config, 'client_fallback_phone', None) or "0700000000"
    fb_email = getattr(config, 'client_fallback_email', None) or ""
    pay_map  = _fne_load_payment_map(config)

    nom_tiers   = (getattr(document, 'code_tiers',   None) or "").strip() or fb_name
    ncc_tiers   = (getattr(document, 'ncc_tiers',    None) or "").strip()
    tel_tiers   = (getattr(document, 'telephone_tiers', None) or "").strip()
    email_tiers = (getattr(document, 'email_tiers',  None) or "").strip()
    raw_pay     = (getattr(document, 'mode_reglement', None) or "").strip()

    # Template
    force_tpl = getattr(config, 'default_template', None) or ""
    template  = force_tpl if force_tpl in ("B2B", "B2C", "B2G", "B2F") else _fne_detect_template(nom_tiers, ncc_tiers, config)

    # Payment method
    raw_default_pay = getattr(config, 'default_payment_method', None) or "cash"
    payment_method  = _fne_resolve_payment(raw_pay or raw_default_pay, pay_map)

    # Establishment
    establishment = (getattr(config, 'establishment', None) or
                     getattr(config, 'nom_entreprise', None) or "SAGEPLUS")
    pdv = getattr(config, 'point_of_sale', None) or "01"

    payload: Dict[str, Any] = {
        "invoiceType":       "sale",
        "paymentMethod":     payment_method,
        "template":          template,
        "isRne":             False,
        "clientCompanyName": nom_tiers,
        "clientPhone":       _fne_clean_phone(tel_tiers or fb_phone, fb_phone),
        "clientEmail":       email_tiers or fb_email,
        "pointOfSale":       pdv,
        "establishment":     establishment,
        "commercialMessage": "Facture certifiée via SAGEPLUS",
        "footer":            "Merci pour votre confiance",
        "foreignCurrency":   "",
        "foreignCurrencyRate": 0,
        "discount":          0,
        "items":             [],
    }

    # B2B/B2G require NCC
    if template in ("B2B", "B2G") and ncc_tiers:
        payload["clientNcc"] = ncc_tiers

    # Build items
    if items:
        rnd_q = int(getattr(config, 'rounding_qty_decimals', None) or 3)
        rnd_a = int(getattr(config, 'rounding_amount_decimals', None) or 2)
        for i, item in enumerate(items):
            qty    = round(float(item.get('quantite',     item.get('quantity', 1)) or 1), rnd_q)
            amount = round(float(item.get('prix_unitaire', item.get('amount', 0)) or 0), rnd_a)
            disc   = float(item.get('remise',   item.get('discount', 0)) or 0)
            tva_r  = float(item.get('tva_taux', item.get('taux_tva', 18)) or 18)
            tva_c  = _fne_tva_code(tva_r, zero_code)
            unit   = (item.get('unite') or item.get('measurementUnit') or item.get('conditionnement') or 'U')
            payload['items'].append({
                "reference":       item.get('reference', f"ART{i+1:03d}") or f"ART{i+1:03d}",
                "description":     item.get('designation', item.get('description', f"Article {i+1}")),
                "quantity":        qty,
                "amount":          amount,
                "discount":        disc,
                "measurementUnit": unit,
                "taxes":           [tva_c],
                "customTaxes":     [],
            })
    else:
        montant_ht = float(getattr(document, 'total_ht', 0) or 0)
        payload['items'].append({
            "reference":       f"FA-{getattr(document, 'numero_piece', '')}",
            "description":     f"Facture {getattr(document, 'numero_piece', '')}",
            "quantity":        1,
            "amount":          montant_ht,
            "discount":        0,
            "measurementUnit": "U",
            "taxes":           ["TVA"],
            "customTaxes":     [],
        })

    return payload


@router.post("/config/import-from-bridge", response_model=ConfigFNEResponse)
async def import_config_from_bridge(
    body: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Importe la configuration FNE depuis le bridge Windows (SQLite local).
    body: { "company_id": "slug_societe" }
    Mappe les champs Windows (ncc, company_name, …) vers le modèle API.
    """
    from app.services.bridge_relay_service import get_bridge_relay
    # Utiliser company_id du body, ou celui de l'utilisateur courant, ou "1" par défaut
    company_id = body.get("company_id") or str(getattr(current_user, 'company_id', None) or 1)
    relay = get_bridge_relay()
    if not relay.is_bridge_connected(str(company_id)):
        raise HTTPException(status_code=503, detail="Bridge Windows non connecté")

    try:
        win_cfg = await relay.send_request_to_bridge(
            company_id=str(company_id),
            endpoint="local/fne/config",
            params={},
            timeout=15,
        )
        # Bridge returns {"success": True, "items": [row], "total": 1}
        # or {"data": {...}} depending on the handler type.
        _resp = win_cfg if isinstance(win_cfg, dict) else {}
        _items = _resp.get("items", _resp.get("data"))
        if isinstance(_items, list) and _items:
            data = _items[0]  # First (and only) fne_config row
        elif isinstance(_items, dict):
            data = _items
        else:
            data = _resp  # Fallback: use root dict
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Erreur bridge: {exc}")

    # Mapping Windows → API (complet)
    # Résoudre l'URL API : url_prod si env=prod, sinon url_test
    env = data.get("environment", "test")
    api_url = (data.get("url_prod") or data.get("api_url")) if env == "prod" else (data.get("url_test") or data.get("api_url"))
    mode_test = env != "prod"

    mapping = {
        # Identification
        "ifu":                        data.get("ncc") or data.get("ifu"),
        "nom_entreprise":             data.get("company_name") or data.get("nom_entreprise"),
        # Infos entreprise
        "establishment":              data.get("establishment"),
        "rccm":                       data.get("rccm"),
        "bank_refs":                  data.get("bank_refs"),
        "address":                    data.get("address") or data.get("adresse"),
        "tel":                        data.get("tel") or data.get("telephone"),
        "mail":                       data.get("mail") or data.get("email"),
        "regime_imposition":          data.get("regime_imposition"),
        "centre_impots":              data.get("centre_impots"),
        "point_of_sale":              data.get("point_of_sale"),
        # API DGI  (api_key from bridge = Kimosiris VPS key, not DGI token → skip)
        "api_url":                    api_url or None,
        "url_test":                   data.get("url_test"),
        "url_prod":                   data.get("url_prod"),
        "mode_test":                  mode_test,
        # Logos (chemins Windows)
        "logo_path":                  data.get("logo_path"),
        "fne_logo_path":              data.get("fne_logo_path"),
        # Comportement
        "default_payment_method":     data.get("default_payment_method"),
        "default_template":           data.get("force_template") or data.get("default_template"),
        # Options avancées
        "zero_vat_default_code":      data.get("zero_vat_default_code"),
        "gov_keywords":               data.get("gov_keywords"),
        "client_fallback_name":       data.get("client_fallback_name"),
        "client_fallback_phone":      data.get("client_fallback_phone"),
        "client_fallback_email":      data.get("client_fallback_email"),
        "auto_currency_from_db":      bool(data.get("auto_currency_from_db", False)) if data.get("auto_currency_from_db") is not None else None,
        "currency_map_json":          data.get("currency_map_json"),
        "payment_map_json":           data.get("payment_map_json"),
        "show_sage_reference":        bool(data.get("show_sage_reference", True)) if data.get("show_sage_reference") is not None else None,
        "rounding_qty_decimals":      data.get("rounding_qty_decimals"),
        "rounding_amount_decimals":   data.get("rounding_amount_decimals"),
        "enable_line_fallback_types": bool(data.get("enable_line_fallback_types", True)) if data.get("enable_line_fallback_types") is not None else None,
        # Compteurs
        "nb_factures_certifiees":     data.get("balance_sticker") or data.get("nb_factures_certifiees"),
    }

    # Try to fetch logo file content from bridge and store as URL
    for logo_key, logo_path_key in [("logo_url", "logo_path"), ("fne_logo_url", "fne_logo_path")]:
        logo_path = data.get(logo_path_key)
        if logo_path:
            try:
                logo_raw = await relay.send_request_to_bridge(
                    company_id=str(company_id),
                    endpoint="local/fne/logo",
                    params={"path": logo_path},
                    timeout=10,
                )
                # Bridge wraps handler result in {"success": True, "items": <handler_return>}
                _lr = logo_raw or {}
                logo_resp = _lr.get("items") if isinstance(_lr.get("items"), dict) else _lr
                b64 = logo_resp.get("content_b64")
                ext = logo_resp.get("ext", "png")
                if b64:
                    import base64, os
                    uploads_dir = "/app/uploads/logos"
                    os.makedirs(uploads_dir, exist_ok=True)
                    fname = f"user_{current_user.id}_{logo_key}.{ext}"
                    fpath = os.path.join(uploads_dir, fname)
                    with open(fpath, "wb") as f:
                        f.write(base64.b64decode(b64))
                    mapping[logo_key] = f"/uploads/logos/{fname}"
            except Exception as exc:
                logger.warning(f"[FNE] Logo fetch from bridge failed ({logo_path_key}): {exc}")
    update_data = {k: v for k, v in mapping.items() if v is not None}
    if not update_data:
        raise HTTPException(status_code=422, detail="Aucune donnée récupérée depuis le bridge")

    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if config:
        for field, value in update_data.items():
            setattr(config, field, value)
        db.commit()
        db.refresh(config)
        return config
    else:
        # Créer si inexistante
        if not update_data.get("ifu") or not update_data.get("nom_entreprise"):
            raise HTTPException(status_code=422, detail="ifu et nom_entreprise requis pour créer la config")
        new_config = ConfigFNE(user_id=current_user.id, **update_data)
        db.add(new_config)
        db.commit()
        db.refresh(new_config)
        return new_config


def _call_dgi_api(payload: Dict, config: Any) -> Dict[str, Any]:
    """
    Appel HTTP réel vers l'API DGI MECeF.
    URL : config.api_url ou http://54.247.95.108/ws (test).
    Endpoint : /external/invoices/sign
    """
    try:
        import requests as _requests
        mode_test = getattr(config, 'mode_test', True)
        url_prod  = getattr(config, 'url_prod',  None) or ''
        url_test  = getattr(config, 'url_test',  None) or 'http://54.247.95.108/ws'
        api_url   = getattr(config, 'api_url',   None) or ''
        base = ((url_prod if (not mode_test and url_prod) else url_test) or api_url or 'http://54.247.95.108/ws').rstrip('/')
        api_token = getattr(config, 'api_token', None) or ''
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json'}
        if api_token:
            headers['Authorization'] = f'Bearer {api_token}'
        resp = _requests.post(f"{base}/external/invoices/sign", json=payload, headers=headers, timeout=30)
        if resp.status_code == 200:
            data = resp.json()
            return {'success': True, 'data': data, 'reference': data.get('reference'), 'token': data.get('token'), 'code_mecef': data.get('nim') or data.get('code_mecef') or data.get('reference')}
        else:
            return {'success': False, 'error': f'HTTP {resp.status_code}', 'message': resp.text[:500]}
    except Exception as exc:
        return {'success': False, 'error': 'Erreur réseau', 'message': str(exc)}


@router.post("/certify", response_model=CertificationResponse)
async def certify_facture(
    cert_request: CertificationRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Certifier facture auprès DGI. Accepte document_id (int) ou do_piece (str) + paramètres DGI optionnels."""
    config = db.query(ConfigFNE).filter(
        ConfigFNE.user_id == current_user.id
    ).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configuration FNE requise")

    # Résolution du document : par document_id ou par do_piece (numéro de pièce Sage)
    if cert_request.document_id is not None:
        document = db.query(Document).filter(
            Document.id == cert_request.document_id,
            Document.user_id == current_user.id,
        ).first()
    elif cert_request.do_piece:
        document = db.query(Document).filter(
            Document.numero_piece == cert_request.do_piece,
            Document.user_id == current_user.id,
        ).first()
    else:
        raise HTTPException(status_code=400, detail="document_id ou do_piece requis")

    if not document:
        raise HTTPException(status_code=404, detail="Facture non trouvée")

    # Vérifier si déjà certifiée
    existing_cert = db.query(CertificationFNE).filter(
        CertificationFNE.document_id == document.id,
        CertificationFNE.statut == "certifiee"
    ).first()
    if existing_cert and not cert_request.force_recertify:
        return existing_cert

    # Construire le payload DGI de base
    dgi_payload = _build_dgi_payload(document, config)
    # Surcharge avec les paramètres fournis par l'appelant
    if cert_request.template:
        dgi_payload['template'] = cert_request.template
    if cert_request.payment_method:
        dgi_payload['paymentMethod'] = cert_request.payment_method
    if cert_request.is_purchase:
        dgi_payload['invoiceType'] = 'purchase'
        for it in dgi_payload.get('items', []):
            it.pop('taxes', None)
    if cert_request.is_rne is not None:
        dgi_payload['isRne'] = cert_request.is_rne
    if cert_request.rne_number:
        dgi_payload['rneNumber'] = cert_request.rne_number
    if cert_request.foreign_currency:
        dgi_payload['foreignCurrency'] = cert_request.foreign_currency
    if cert_request.commercial_message:
        dgi_payload['commercialMessage'] = cert_request.commercial_message
    if cert_request.footer:
        dgi_payload['footer'] = cert_request.footer

    # Créer certification
    new_cert = CertificationFNE(
        user_id=current_user.id,
        document_id=document.id,
        numero_facture=document.numero_piece,
        data_envoyee=dgi_payload,
        statut="en_attente",
        nb_tentatives=1,
        derniere_tentative=datetime.now()
    )

    # Appel DGI réel si token présent, sinon simulation
    if getattr(config, 'api_token', None):
        dgi_result = _call_dgi_api(dgi_payload, config)
        if dgi_result.get('success'):
            new_cert.statut = "certifiee"
            new_cert.date_certification = datetime.now()
            new_cert.code_mecef = dgi_result.get('code_mecef') or dgi_result.get('reference')
            raw = dgi_result.get('data', {})
            verify_url = raw.get('qr') or raw.get('url') or f"https://verify.dgi.ci/{new_cert.code_mecef}"
            new_cert.qr_code_data = verify_url
        else:
            new_cert.statut = "erreur"
            new_cert.message_erreur = dgi_result.get('message') or dgi_result.get('error')
    else:
        # Mode simulation (pas de token)
        new_cert.statut = "certifiee"
        new_cert.date_certification = datetime.now()
        new_cert.code_mecef = f"MECeF-{document.numero_piece}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        new_cert.qr_code_data = f"https://verify.dgi.ci/{new_cert.code_mecef}"
    
    db.add(new_cert)
    
    if new_cert.statut == "certifiee":
        config.nb_factures_certifiees += 1
        config.derniere_certification = datetime.now()
    
    db.commit()
    db.refresh(new_cert)
    
    return new_cert


@router.post("/certify-from-bridge")
async def certify_from_bridge(
    body: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Certifie une facture Sage directement depuis le bridge Windows.
    Conforme FNE.txt : NCC client réel, lignes articles réelles, codes TVA DGI.
    Corps: { do_piece, template?, payment_method?, commercial_message?, footer?,
             is_rne?, rne_number?, force_recertify?, company_id? }
    """
    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configuration FNE requise")

    do_piece = (body.get("do_piece") or body.get("numero_piece") or "").strip()
    if not do_piece:
        raise HTTPException(status_code=400, detail="do_piece requis")

    company_id = body.get("company_id") or str(getattr(current_user, "company_id", None) or 1)
    from app.services.bridge_relay_service import get_bridge_relay
    relay = get_bridge_relay()
    if not relay.is_bridge_connected(str(company_id)):
        raise HTTPException(status_code=503, detail="Bridge Windows non connecté")

    # Fetch document + client info + lines in one bridge call
    try:
        raw = await relay.send_request_to_bridge(
            company_id=str(company_id),
            endpoint="sage/fne_doc",
            params={"piece": do_piece},
            timeout=15,
        )
        _r = raw if isinstance(raw, dict) else {}
        _items = _r.get("items", _r.get("data"))
        if isinstance(_items, list) and _items:
            doc = _items[0]
        elif isinstance(_items, dict):
            doc = _items
        else:
            raise HTTPException(status_code=404, detail=f"Document {do_piece} introuvable dans Sage")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Erreur bridge: {exc}")

    if not doc:
        raise HTTPException(status_code=404, detail=f"Document {do_piece} introuvable")

    zero_code  = getattr(config, 'zero_vat_default_code', None) or "TVAC"
    fb_name    = getattr(config, 'client_fallback_name',  None) or "CLIENT"
    fb_phone   = getattr(config, 'client_fallback_phone', None) or "0700000000"
    fb_email   = getattr(config, 'client_fallback_email', None) or ""
    pay_map    = _fne_load_payment_map(config)
    rnd_q      = int(getattr(config, 'rounding_qty_decimals',    None) or 3)
    rnd_a      = int(getattr(config, 'rounding_amount_decimals', None) or 2)

    nom_tiers   = (doc.get("nom_tiers")       or doc.get("code_tiers")  or "").strip() or fb_name
    ncc_tiers   = (doc.get("ncc_tiers")        or "").strip()
    tel_tiers   = (doc.get("telephone_tiers")  or "").strip()
    email_tiers = (doc.get("email_tiers")      or "").strip()
    raw_pay     = (doc.get("mode_reglement")   or "").strip()

    # Template: override from body > config default > auto-detect
    force_tpl  = body.get("template") or getattr(config, "default_template", None) or ""
    template   = force_tpl if force_tpl in ("B2B", "B2C", "B2G", "B2F") else _fne_detect_template(nom_tiers, ncc_tiers, config)

    # Payment method: body > doc mode_reglement > config default (all resolved via map)
    raw_pay_body = body.get("payment_method") or ""
    payment_method = _fne_resolve_payment(raw_pay_body or raw_pay or getattr(config, "default_payment_method", None) or "cash", pay_map)

    # Build DGI items from real Sage lines
    lines = doc.get("lines") or []
    if lines:
        dgi_items = []
        for ln in lines:
            qty = float(ln.get("quantite") or 0)
            if qty == 0:
                continue  # ignore comment / totalisator lines
            tva_c     = _fne_tva_code(ln.get("tva_taux", 18), zero_code)
            taxe2_v   = float(ln.get("taxe2_taux") or 0)
            code_t1   = (ln.get("code_taxe1") or "").strip()
            code_t2   = (ln.get("code_taxe2") or "").strip()
            unit      = (ln.get("unite") or ln.get("conditionnement") or "U")
            # customTaxes : taxe2 depuis DL_Taxe2/DL_CodeTaxe1|2 (ex: GRA 5%, AIRSI 2%)
            custom_taxes = []
            if taxe2_v > 0:
                tax_name = code_t2 or code_t1 or "TAXE2"
                custom_taxes = [{"name": tax_name, "amount": taxe2_v}]
            dgi_items.append({
                "reference":       ln.get("reference") or "",
                "description":     ln.get("designation") or ln.get("description") or "Article",
                "quantity":        round(qty, rnd_q),
                "amount":          round(float(ln.get("prix_unitaire") or 0), rnd_a),
                "discount":        float(ln.get("remise") or 0),
                "measurementUnit": unit,
                "taxes":           [tva_c],
                "customTaxes":     custom_taxes,
            })
    else:
        dgi_items = [{
            "reference":       f"FA-{do_piece}",
            "description":     f"Facture {do_piece}",
            "quantity":        1,
            "amount":          float(doc.get("total_ht") or 0),
            "discount":        0,
            "measurementUnit": "U",
            "taxes":           ["TVA"],
            "customTaxes":     [],
        }]

    establishment = (getattr(config, "establishment", None) or
                     getattr(config, "nom_entreprise", None) or "SAGEPLUS")

    dgi_payload: Dict[str, Any] = {
        "invoiceType":       "sale",
        "paymentMethod":     payment_method,
        "template":          template,
        "isRne":             bool(body.get("is_rne", False)),
        "clientCompanyName": nom_tiers,
        "clientPhone":       _fne_clean_phone(tel_tiers or fb_phone, fb_phone),
        "clientEmail":       email_tiers or fb_email,
        "pointOfSale":       getattr(config, "point_of_sale", None) or "01",
        "establishment":     establishment,
        "commercialMessage": body.get("commercial_message") or "Facture certifiée via SAGEPLUS",
        "footer":            body.get("footer") or "Merci pour votre confiance",
        "foreignCurrency":   "",
        "foreignCurrencyRate": 0,
        "discount":          0,
        "items":             dgi_items,
    }
    if ncc_tiers and template in ("B2B", "B2G"):
        dgi_payload["clientNcc"] = ncc_tiers
    if body.get("rne_number"):
        dgi_payload["rne"] = body["rne_number"]

    # Skip if already certified (unless force)
    existing = db.query(CertificationFNE).filter(
        CertificationFNE.user_id == current_user.id,
        CertificationFNE.numero_facture == do_piece,
        CertificationFNE.statut == "certifiee",
    ).first()
    if existing and not body.get("force_recertify"):
        return {"success": True, "already_certified": True, "code_mecef": existing.code_mecef, "qr_code_data": existing.qr_code_data, "cert_id": existing.id}

    new_cert = CertificationFNE(
        user_id=current_user.id,
        numero_facture=do_piece,
        data_envoyee=dgi_payload,
        statut="en_attente",
        nb_tentatives=1,
        derniere_tentative=datetime.now(),
    )

    if getattr(config, "api_token", None):
        dgi_result = _call_dgi_api(dgi_payload, config)
        if dgi_result.get("success"):
            raw_resp = dgi_result.get("data", {})
            new_cert.statut = "certifiee"
            new_cert.date_certification = datetime.now()
            new_cert.code_mecef = dgi_result.get("code_mecef") or raw_resp.get("reference")
            new_cert.qr_code_data = raw_resp.get("token") or raw_resp.get("qr") or f"https://verify.dgi.ci/{new_cert.code_mecef}"
        else:
            new_cert.statut = "erreur"
            new_cert.message_erreur = dgi_result.get("message") or dgi_result.get("error")
    else:
        new_cert.statut = "certifiee"
        new_cert.date_certification = datetime.now()
        new_cert.code_mecef = f"SIM-{do_piece}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        new_cert.qr_code_data = f"https://verify.dgi.ci/{new_cert.code_mecef}"

    db.add(new_cert)
    if new_cert.statut == "certifiee":
        config.nb_factures_certifiees = (config.nb_factures_certifiees or 0) + 1
        config.derniere_certification = datetime.now()
    db.commit()
    db.refresh(new_cert)

    return {
        "success":        new_cert.statut == "certifiee",
        "statut":         new_cert.statut,
        "code_mecef":     new_cert.code_mecef,
        "qr_code_data":   new_cert.qr_code_data,
        "message_erreur": new_cert.message_erreur,
        "cert_id":        new_cert.id,
        "items_count":    len(dgi_items),
        "client_ncc":     dgi_payload.get("clientNcc"),
    }


@router.post("/certify-direct")
async def certify_direct(
    payload_data: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Certifie directement via un payload DGI complet (B2B/B2C/B2G) sans passer par un Document.
    Utile pour FNEExcel Sage Enhanced et les tests de payload.
    """
    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configuration FNE requise")
    if not getattr(config, 'api_token', None):
        return {"success": False, "message": "Token API DGI non configuré — certification simulée", "code_mecef": f"SIM-{datetime.now().strftime('%Y%m%d%H%M%S')}"}
    result = _call_dgi_api(payload_data, config)
    return result


@router.post("/avoir")
async def certify_avoir(
    payload: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Certifie un avoir DGI depuis un document Sage (do_piece + parent_fne_reference).
    Parité avec FneScreen.js mobile :: doSubmitAvoir().
    """
    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configuration FNE requise")

    do_piece = payload.get('do_piece') or payload.get('numero_piece')
    parent_ref = payload.get('parent_fne_reference') or payload.get('fne_reference')
    template = payload.get('template', 'B2B')
    payment_method = payload.get('payment_method', 'mobile-money')
    commercial_message = payload.get('commercial_message') or payload.get('message')

    if not parent_ref:
        return {"success": False, "message": "parent_fne_reference requis pour un avoir"}

    if not getattr(config, 'api_token', None):
        return {
            "success": True,
            "fne_reference": f"AVOIR-SIM-{do_piece}-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "message": "Avoir simulé (token API DGI non configuré)"
        }

    try:
        import requests as _requests
        base = (getattr(config, 'api_url', None) or '').rstrip('/') or 'http://54.247.95.108/ws'
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'Authorization': f'Bearer {config.api_token}'
        }
        avoir_payload = {
            "template": template,
            "paymentMethod": payment_method,
            "invoiceType": "sale",
            "isRne": False,
        }
        if commercial_message:
            avoir_payload["commercialMessage"] = commercial_message
        resp = _requests.post(
            f"{base}/external/invoices/{parent_ref}/refund",
            json=avoir_payload, headers=headers, timeout=30
        )
        if resp.status_code in (200, 201):
            data = resp.json()
            return {
                "success": True,
                "fne_reference": data.get('reference') or data.get('nim'),
                "token": data.get('token'),
                "data": data
            }
        return {"success": False, "error": f"HTTP {resp.status_code}", "message": resp.text[:500]}
    except Exception as exc:
        return {"success": False, "error": "Erreur réseau", "message": str(exc)}


@router.post("/refund/{original_invoice_id}")
async def certify_refund(
    original_invoice_id: str,
    items: List[Dict[str, Any]],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Certifie un avoir (refund) DGI pour une facture déjà certifiée.
    Parité avec fne_api_service.py :: certify_refund().
    """
    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config or not getattr(config, 'api_token', None):
        return {"success": False, "message": "Token API DGI requis pour les avoirs"}
    try:
        import requests as _requests
        base = (getattr(config, 'api_url', None) or '').rstrip('/') or 'http://54.247.95.108/ws'
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json', 'Authorization': f'Bearer {config.api_token}'}
        payload = {"items": [{"id": it.get('id', ''), "quantity": it.get('quantity', 1)} for it in items]}
        resp = _requests.post(f"{base}/external/invoices/{original_invoice_id}/refund", json=payload, headers=headers, timeout=30)
        if resp.status_code in (200, 201):
            data = resp.json()
            return {"success": True, "reference": data.get('reference'), "token": data.get('token'), "data": data}
        return {"success": False, "error": f"HTTP {resp.status_code}", "message": resp.text[:500]}
    except Exception as exc:
        return {"success": False, "error": "Erreur réseau", "message": str(exc)}


@router.get("/certifications", response_model=List[CertificationResponse])
async def list_certifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste certifications"""
    return db.query(CertificationFNE).filter(
        CertificationFNE.user_id == current_user.id
    ).order_by(CertificationFNE.date_certification.desc()).limit(100).all()


@router.get("/dashboard", response_model=FNEDashboard)
async def get_fne_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Dashboard FNE"""
    total = db.query(func.count(CertificationFNE.id)).filter(
        CertificationFNE.user_id == current_user.id
    ).scalar() or 0
    
    reussies = db.query(func.count(CertificationFNE.id)).filter(
        CertificationFNE.user_id == current_user.id,
        CertificationFNE.statut == "certifiee"
    ).scalar() or 0
    
    erreurs = db.query(func.count(CertificationFNE.id)).filter(
        CertificationFNE.user_id == current_user.id,
        CertificationFNE.statut == "erreur"
    ).scalar() or 0
    
    taux = (reussies / total * 100) if total > 0 else 0
    
    derniere = db.query(func.max(CertificationFNE.date_certification)).filter(
        CertificationFNE.user_id == current_user.id
    ).scalar()
    
    a_certifier = db.query(func.count(Document.id)).filter(
        Document.user_id == current_user.id,
        Document.type_document == 6,
        Document.statut == "valide",
        ~Document.id.in_(
            db.query(CertificationFNE.document_id).filter(
                CertificationFNE.statut == "certifiee"
            )
        )
    ).scalar() or 0
    
    return FNEDashboard(
        total_certifications=total,
        certifications_reussies=reussies,
        certifications_erreur=erreurs,
        taux_reussite=round(taux, 2),
        derniere_certification=derniere,
        factures_a_certifier=a_certifier
    )


@router.post("/retry/{certification_id}", response_model=CertificationResponse)
async def retry_certification(
    certification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Réessayer certification échouée"""
    cert = db.query(CertificationFNE).filter(
        CertificationFNE.id == certification_id,
        CertificationFNE.user_id == current_user.id
    ).first()
    
    if not cert:
        raise HTTPException(status_code=404, detail="Certification non trouvée")
    
    if cert.statut == "certifiee":
        raise HTTPException(status_code=400, detail="Déjà certifiée")
    
    cert.nb_tentatives += 1
    cert.derniere_tentative = datetime.now()
    cert.statut = "en_attente"
    
    # Reconstruire le document pour le payload
    document = db.query(Document).filter(Document.id == cert.document_id).first()
    if document and getattr(config, 'api_token', None):
        dgi_payload = _build_dgi_payload(document, config)
        dgi_result = _call_dgi_api(dgi_payload, config)
        if dgi_result.get('success'):
            cert.statut = "certifiee"
            cert.date_certification = datetime.now()
            cert.code_mecef = dgi_result.get('code_mecef') or dgi_result.get('reference')
            cert.qr_code_data = dgi_result.get('data', {}).get('qr') or f"https://verify.dgi.ci/{cert.code_mecef}"
        else:
            cert.statut = "erreur"
            cert.message_erreur = dgi_result.get('message') or dgi_result.get('error')
    else:
        cert.statut = "certifiee"
        cert.date_certification = datetime.now()
        cert.code_mecef = f"MECeF-RETRY-{cert.numero_facture}-{datetime.now().strftime('%H%M%S')}"
    
    db.commit()
    db.refresh(cert)
    
    return cert


# ── Batch / Mass actions ────────────────────────────────────────────────


class CertifyBatchRequest(BaseModel):
    document_ids: List[int]
    force_recertify: bool = False


@router.post("/certify-batch")
async def certify_batch(
    payload: CertifyBatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Certifier un lot de documents par leurs IDs."""
    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configuration FNE requise")

    results = {"total": len(payload.document_ids), "succes": 0, "erreurs": 0, "details": []}
    for doc_id in payload.document_ids:
        doc = db.query(Document).filter(Document.id == doc_id, Document.user_id == current_user.id).first()
        if not doc:
            results["erreurs"] += 1
            results["details"].append({"document_id": doc_id, "error": "Document introuvable"})
            continue
        existing = db.query(CertificationFNE).filter(
            CertificationFNE.document_id == doc.id, CertificationFNE.statut == "certifiee"
        ).first()
        if existing and not payload.force_recertify:
            results["succes"] += 1
            results["details"].append({"document_id": doc_id, "status": "deja_certifiee", "code_mecef": existing.code_mecef})
            continue
        try:
            dgi_payload = _build_dgi_payload(doc, config)
            new_cert = CertificationFNE(
                user_id=current_user.id, document_id=doc.id,
                numero_facture=doc.numero_piece, data_envoyee=dgi_payload,
                statut="en_attente", nb_tentatives=1, derniere_tentative=datetime.now(),
            )
            if getattr(config, 'api_token', None):
                dgi_result = _call_dgi_api(dgi_payload, config)
                if dgi_result.get('success'):
                    new_cert.statut = "certifiee"
                    new_cert.date_certification = datetime.now()
                    new_cert.code_mecef = dgi_result.get('code_mecef') or dgi_result.get('reference')
                    new_cert.qr_code_data = dgi_result.get('data', {}).get('qr') or f"https://verify.dgi.ci/{new_cert.code_mecef}"
                else:
                    new_cert.statut = "erreur"
                    new_cert.message_erreur = dgi_result.get('message') or dgi_result.get('error')
            else:
                new_cert.statut = "certifiee"
                new_cert.date_certification = datetime.now()
                new_cert.code_mecef = f"MECeF-{doc.numero_piece}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                new_cert.qr_code_data = f"https://verify.dgi.ci/{new_cert.code_mecef}"
            db.add(new_cert)
            if new_cert.statut == "certifiee":
                config.nb_factures_certifiees += 1
                results["succes"] += 1
                results["details"].append({"document_id": doc_id, "status": "certifiee", "code_mecef": new_cert.code_mecef})
            else:
                results["erreurs"] += 1
                results["details"].append({"document_id": doc_id, "status": "erreur", "error": new_cert.message_erreur})
        except Exception as e:
            results["erreurs"] += 1
            results["details"].append({"document_id": doc_id, "error": str(e)})

    db.commit()
    return results


@router.post("/retry-all-errors")
async def retry_all_errors(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retry toutes les certifications en erreur de l'utilisateur."""
    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configuration FNE requise")

    certs_err = db.query(CertificationFNE).filter(
        CertificationFNE.user_id == current_user.id,
        CertificationFNE.statut == "erreur",
    ).all()

    total = len(certs_err)
    succes = 0
    erreurs = 0

    for cert in certs_err:
        cert.nb_tentatives += 1
        cert.derniere_tentative = datetime.now()
        doc = db.query(Document).filter(Document.id == cert.document_id).first()
        if doc and getattr(config, 'api_token', None):
            dgi_payload = _build_dgi_payload(doc, config)
            dgi_result = _call_dgi_api(dgi_payload, config)
            if dgi_result.get('success'):
                cert.statut = "certifiee"
                cert.date_certification = datetime.now()
                cert.code_mecef = dgi_result.get('code_mecef') or dgi_result.get('reference')
                cert.qr_code_data = dgi_result.get('data', {}).get('qr') or f"https://verify.dgi.ci/{cert.code_mecef}"
                config.nb_factures_certifiees += 1
                succes += 1
            else:
                cert.message_erreur = dgi_result.get('message') or dgi_result.get('error')
                erreurs += 1
        else:
            cert.statut = "certifiee"
            cert.date_certification = datetime.now()
            cert.code_mecef = f"MECeF-RETRY-{cert.numero_facture}-{datetime.now().strftime('%H%M%S')}"
            succes += 1

    db.commit()
    return {"total": total, "succes": succes, "erreurs": erreurs}


@router.post("/annuler/{certification_id}")
async def annuler_certification(
    certification_id: int,
    payload: Optional[Dict[str, Any]] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Annuler une certification (marquer comme rejetée avec motif)."""
    cert = db.query(CertificationFNE).filter(
        CertificationFNE.id == certification_id,
        CertificationFNE.user_id == current_user.id,
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certification non trouvée")
    if cert.statut == "rejetee":
        raise HTTPException(status_code=400, detail="Déjà annulée")

    motif = (payload or {}).get("motif", "Annulation manuelle")
    cert.statut = "rejetee"
    cert.message_erreur = f"ANNULÉ: {motif}"
    db.commit()
    db.refresh(cert)
    return cert


class CertifySageRequest(BaseModel):
    piece: str
    type_doc: int = 6
    domaine: int = 0


@router.post("/certify-sage")
async def certify_sage_piece(
    payload: CertifySageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Certifier une facture Sage directement par son n° de pièce.
    Récupère les données du document via le bridge puis certifie.
    """
    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configuration FNE requise")

    # Chercher d'abord localement
    doc = db.query(Document).filter(
        Document.numero_piece == payload.piece,
        Document.user_id == current_user.id,
    ).first()

    if not doc:
        # Tenter de récupérer depuis le bridge
        from app.services.bridge_relay_service import get_bridge_relay
        relay = get_bridge_relay()
        if relay.is_bridge_connected("1"):
            try:
                resp = await relay.send_request_to_bridge(
                    company_id="1",
                    endpoint="sage/documents",
                    params={"search": payload.piece, "domaine": payload.domaine, "type_doc": payload.type_doc, "limit": 1},
                    timeout=30,
                )
                items = resp.get("items", []) if resp else []
                if items:
                    from datetime import date as _date
                    d = items[0]
                    doc = Document(
                        user_id=current_user.id,
                        type_document=payload.type_doc,
                        domaine=payload.domaine,
                        numero_piece=payload.piece,
                        code_tiers=d.get("tiers", ""),
                        total_ht=float(d.get("total_ht", 0) or 0),
                        total_tva=0,
                        total_ttc=float(d.get("total_ttc", 0) or 0),
                        statut="valide",
                        date_document=_date.today(),
                    )
                    db.add(doc)
                    db.flush()
            except Exception as e:
                logger.error(f"[FNE] Bridge fetch for piece {payload.piece}: {e}")

    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{payload.piece}' introuvable (local et bridge)")

    # Vérifier si déjà certifiée
    existing = db.query(CertificationFNE).filter(
        CertificationFNE.document_id == doc.id, CertificationFNE.statut == "certifiee"
    ).first()
    if existing:
        return {"success": True, "already_certified": True, "code_mecef": existing.code_mecef, "certification_id": existing.id}

    # Certifier
    dgi_payload = _build_dgi_payload(doc, config)
    new_cert = CertificationFNE(
        user_id=current_user.id, document_id=doc.id,
        numero_facture=doc.numero_piece, data_envoyee=dgi_payload,
        statut="en_attente", nb_tentatives=1, derniere_tentative=datetime.now(),
    )
    if getattr(config, 'api_token', None):
        dgi_result = _call_dgi_api(dgi_payload, config)
        if dgi_result.get('success'):
            new_cert.statut = "certifiee"
            new_cert.date_certification = datetime.now()
            new_cert.code_mecef = dgi_result.get('code_mecef') or dgi_result.get('reference')
            new_cert.qr_code_data = dgi_result.get('data', {}).get('qr') or f"https://verify.dgi.ci/{new_cert.code_mecef}"
        else:
            new_cert.statut = "erreur"
            new_cert.message_erreur = dgi_result.get('message') or dgi_result.get('error')
    else:
        new_cert.statut = "certifiee"
        new_cert.date_certification = datetime.now()
        new_cert.code_mecef = f"MECeF-{doc.numero_piece}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        new_cert.qr_code_data = f"https://verify.dgi.ci/{new_cert.code_mecef}"

    db.add(new_cert)
    if new_cert.statut == "certifiee":
        config.nb_factures_certifiees += 1
        config.derniere_certification = datetime.now()
    db.commit()
    db.refresh(new_cert)

    return {
        "success": new_cert.statut == "certifiee",
        "certification_id": new_cert.id,
        "code_mecef": new_cert.code_mecef,
        "statut": new_cert.statut,
        "error": new_cert.message_erreur,
    }


@router.post("/test-connection")
async def test_connection(
    body: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Teste la connexion à l'API DGI avec les paramètres fournis (api_key, url, env).
    Parité avec FneConfigDialog._test_connection() sur Windows.
    """
    api_key = body.get("api_key") or body.get("api_token")
    env = body.get("environment", "test")
    # Resolve URL: explicit url > config url_test/url_prod
    url = body.get("url")
    if not url:
        config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
        if config:
            url = (getattr(config, "url_prod", None) if env == "prod" else getattr(config, "url_test", None)) or getattr(config, "api_url", None)
    if not url:
        url = "http://54.247.95.108/ws"

    if not api_key:
        # Use stored token if not provided
        config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
        api_key = getattr(config, "api_token", None) if config else None
    if not api_key:
        return {"success": False, "message": "API Key manquante"}

    try:
        import requests as _req
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {api_key}",
        }
        base = url.rstrip("/")
        resp = _req.get(f"{base}/external/invoices", headers=headers, timeout=10)
        if resp.status_code in (200, 401, 403, 404, 405):
            return {
                "success": resp.status_code in (200, 404, 405),
                "status_code": resp.status_code,
                "message": "Connexion à l'API DGI réussie" if resp.status_code in (200, 404, 405) else "Authentification refusée",
                "url": url,
                "environment": env,
            }
        return {"success": False, "status_code": resp.status_code, "message": resp.text[:200], "url": url}
    except Exception as exc:
        return {"success": False, "message": str(exc), "url": url}


@router.post("/reset-certifications")
async def reset_certifications(
    body: Optional[Dict[str, Any]] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Réinitialise toutes les certifications FNE de l'utilisateur (logs inclus).
    Conserve la configuration FNE (ifu, token, etc.).
    Parité avec FNEParamView._reset_fne_database() sur Windows.
    """
    confirm = (body or {}).get("confirm")
    if confirm != "REINITIALISER":
        raise HTTPException(status_code=400, detail="Confirmation requise : confirm='REINITIALISER'")

    nb_certs = db.query(CertificationFNE).filter(CertificationFNE.user_id == current_user.id).count()
    nb_logs = db.query(LogFNE).filter(LogFNE.user_id == current_user.id).count()

    db.query(LogFNE).filter(LogFNE.user_id == current_user.id).delete()
    db.query(CertificationFNE).filter(CertificationFNE.user_id == current_user.id).delete()

    # Reset counters on config
    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if config:
        config.nb_factures_certifiees = 0
        config.derniere_certification = None

    db.commit()
    logger.warning(f"[FNE] RESET by user {current_user.id}: {nb_certs} certifications + {nb_logs} logs deleted")
    return {
        "success": True,
        "certifications_supprimees": nb_certs,
        "logs_supprimes": nb_logs,
        "message": f"{nb_certs} certifications et {nb_logs} logs supprimés.",
    }


@router.post("/config/logo")
async def upload_logo(
    file: UploadFile = File(...),
    logo_type: str = "company",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload d'un logo (company ou fne). Stocké sur le VPS.
    logo_type: 'company' (logo principal) | 'fne' (logo FNE côté QR code)
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Fichier requis")
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else "png"
    if ext not in ("png", "jpg", "jpeg", "bmp", "gif", "webp"):
        raise HTTPException(status_code=400, detail="Format image invalide")

    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Fichier trop volumineux (>5 Mo)")

    import os
    uploads_dir = "/app/uploads/logos"
    os.makedirs(uploads_dir, exist_ok=True)
    suffix = "fne_logo" if logo_type == "fne" else "logo"
    fname = f"user_{current_user.id}_{suffix}.{ext}"
    fpath = os.path.join(uploads_dir, fname)
    with open(fpath, "wb") as f:
        f.write(content)

    url_field = "fne_logo_url" if logo_type == "fne" else "logo_url"
    logo_url = f"/uploads/logos/{fname}"

    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if config:
        setattr(config, url_field, logo_url)
        db.commit()

    return {"success": True, "logo_url": logo_url, "logo_type": logo_type}


@router.get("/config/logo")
async def get_logo(
    logo_type: str = "company",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retourne l'URL du logo stocké pour l'utilisateur courant."""
    from fastapi.responses import FileResponse
    import os

    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=404, detail="Configuration FNE introuvable")

    url_field = "fne_logo_url" if logo_type == "fne" else "logo_url"
    logo_url = getattr(config, url_field, None)
    if not logo_url:
        raise HTTPException(status_code=404, detail="Logo non configuré")

    fpath = logo_url.lstrip("/")
    if not os.path.isabs(fpath):
        fpath = "/" + fpath
    if not os.path.exists(fpath):
        raise HTTPException(status_code=404, detail="Fichier logo introuvable sur le serveur")

    return FileResponse(fpath)


@router.post("/config/logo/redownload")
async def redownload_logo_from_bridge(
    body: Dict[str, Any],
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Force re-fetches logo(s) from the Windows bridge and saves to VPS.
    body: { logo_type: 'company'|'fne'|'both', company_id? }
    """
    from app.services.bridge_relay_service import get_bridge_relay
    import base64, os

    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=404, detail="Configuration FNE introuvable")

    logo_type   = body.get("logo_type", "both")
    company_id  = body.get("company_id") or str(getattr(current_user, "company_id", None) or 1)
    relay       = get_bridge_relay()
    if not relay.is_bridge_connected(str(company_id)):
        raise HTTPException(status_code=503, detail="Bridge Windows non connecté")

    targets = []
    if logo_type in ("company", "both"):
        targets.append(("logo_path", "logo_url", "logo"))
    if logo_type in ("fne", "both"):
        targets.append(("fne_logo_path", "fne_logo_url", "fne_logo"))

    results: Dict[str, Any] = {}
    for path_field, url_field, suffix in targets:
        logo_path = getattr(config, path_field, None)
        if not logo_path:
            results[url_field] = {"error": f"Chemin logo ({path_field}) non configuré"}
            continue
        try:
            logo_raw = await relay.send_request_to_bridge(
                company_id=str(company_id),
                endpoint="local/fne/logo",
                params={"path": logo_path},
                timeout=15,
            )
            _lr = logo_raw or {}
            logo_resp = _lr.get("items") if isinstance(_lr.get("items"), dict) else _lr
            b64 = logo_resp.get("content_b64")
            ext = logo_resp.get("ext", "png")
            if not b64:
                results[url_field] = {"error": logo_resp.get("error", "Aucun contenu reçu")}
                continue
            uploads_dir = "/app/uploads/logos"
            os.makedirs(uploads_dir, exist_ok=True)
            fname = f"user_{current_user.id}_{suffix}.{ext}"
            fpath = os.path.join(uploads_dir, fname)
            with open(fpath, "wb") as f:
                f.write(base64.b64decode(b64))
            url = f"/uploads/logos/{fname}"
            setattr(config, url_field, url)
            results[url_field] = {"success": True, "logo_url": url}
            logger.info(f"[FNE] Logo {suffix} re-downloaded for user {current_user.id}: {url}")
        except Exception as exc:
            logger.warning(f"[FNE] Logo re-download failed ({path_field}): {exc}")
            results[url_field] = {"error": str(exc)}

    db.commit()
    db.refresh(config)
    return {"results": results, "logo_url": config.logo_url, "fne_logo_url": config.fne_logo_url}


@router.get("/bridge/sage-pending")
async def get_bridge_sage_pending(
    limit: int = 500,
    date_debut: Optional[str] = None,
    date_fin: Optional[str] = None,
    company_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retourne toutes les factures et avoirs de Sage (F_DOCENTETE) via le bridge.
    - Factures : DO_Type IN (6, 7), DO_Domaine = 0
    - Avoirs   : DO_Type = 5, DO_Domaine = 0
    Cross-référence avec fne_certifications (SQLite local) pour le statut.
    Parité exacte avec FneCertificationDialog Windows.
    """
    from app.services.bridge_relay_service import get_bridge_relay

    cid = company_id or str(getattr(current_user, "company_id", None) or 1)
    relay = get_bridge_relay()
    if not relay.is_bridge_connected(str(cid)):
        return {"connected": False, "factures": [], "avoirs": [], "message": "Bridge non connecté"}

    base_params: Dict[str, Any] = {"domaine": 0, "limit": limit}
    if date_debut:
        base_params["date_debut"] = date_debut
    if date_fin:
        base_params["date_fin"] = date_fin

    try:
        fac6_raw, fac7_raw, av_raw, certs_raw = await asyncio.gather(
            relay.send_request_to_bridge(
                company_id=str(cid),
                endpoint="sage/documents",
                params={**base_params, "type_doc": 6},
                timeout=20,
            ),
            relay.send_request_to_bridge(
                company_id=str(cid),
                endpoint="sage/documents",
                params={**base_params, "type_doc": 7},
                timeout=20,
            ),
            relay.send_request_to_bridge(
                company_id=str(cid),
                endpoint="sage/documents",
                params={**base_params, "type_doc": 5},
                timeout=20,
            ),
            relay.send_request_to_bridge(
                company_id=str(cid),
                endpoint="local/fne/certifications",
                params={"limit": 5000},
                timeout=20,
            ),
            return_exceptions=True,
        )

        def _extract(raw) -> list:
            if isinstance(raw, Exception):
                logger.warning(f"[FNE] bridge/sage-pending partial error: {raw}")
                return []
            if isinstance(raw, dict):
                v = raw.get("items") or raw.get("data") or []
                return v if isinstance(v, list) else []
            return raw if isinstance(raw, list) else []

        fac_items  = _extract(fac6_raw) + _extract(fac7_raw)
        av_items   = _extract(av_raw)
        cert_items = _extract(certs_raw)

        # Build certified piece set from local fne_certifications
        certified_pieces: set = set()
        error_pieces: set = set()
        for c in cert_items:
            piece = (c.get("do_piece") or c.get("numero_facture") or "").strip()
            st = (c.get("status") or c.get("statut") or "").lower()
            if st in ("certified", "certifiee"):
                certified_pieces.add(piece)
            elif st in ("error", "erreur"):
                error_pieces.add(piece)

        def _norm(d: dict, doc_type: str) -> dict:
            piece = (d.get("piece") or d.get("do_piece") or d.get("numero_piece") or "").strip()
            if piece in certified_pieces:
                statut = "certifiee"
            elif piece in error_pieces:
                statut = "erreur"
            else:
                statut = "en_attente"
            _ht  = float(d.get("total_ht")  or 0)
            _ttc = float(d.get("total_ttc") or 0)
            return {
                "numero_piece": piece,
                "do_piece":     piece,
                "date_document": d.get("date") or d.get("date_document") or "",
                "code_tiers": d.get("tiers") or d.get("code_tiers") or "",
                "nom_tiers": d.get("nom_tiers") or d.get("client") or "",
                "total_ht":  _ht,
                "total_tva": round(_ttc - _ht, 2),
                "total_ttc": _ttc,
                "mode_reglement": d.get("mode_reglement") or "",
                "statut": statut,
                "do_type": int(d.get("type_doc") or (6 if doc_type == "facture" else 5)),
            }

        factures = [_norm(d, "facture") for d in fac_items]
        avoirs   = [_norm(d, "avoir")   for d in av_items]

        logger.info(f"[FNE] sage-pending: {len(factures)} factures, {len(avoirs)} avoirs, "
                    f"{len(certified_pieces)} certifiées, {len(error_pieces)} erreurs")

        return {
            "connected": True,
            "factures": factures,
            "avoirs": avoirs,
            "total_factures": len(factures),
            "total_avoirs": len(avoirs),
        }

    except Exception as exc:
        logger.warning(f"[FNE] bridge/sage-pending error: {exc}")
        return {"connected": False, "factures": [], "avoirs": [], "message": str(exc)}


@router.get("/bridge/documents")
async def get_bridge_documents(
    limit: int = 500,
    company_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Retourne tous les documents FNE depuis la SQLite Windows (fne_certifications).
    Chaque document contient: numero_piece, do_type, statut, client, total_ttc, etc.
    Source: bridge_websocket_client._sq_fne_certifications()
    """
    from app.services.bridge_relay_service import get_bridge_relay

    cid = company_id or str(getattr(current_user, "company_id", None) or 1)
    relay = get_bridge_relay()
    if not relay.is_bridge_connected(str(cid)):
        return {"connected": False, "items": [], "message": "Bridge non connecté"}

    try:
        raw = await relay.send_request_to_bridge(
            company_id=str(cid),
            endpoint="local/fne/certifications",
            params={"limit": limit},
            timeout=20,
        )
        items = []
        if isinstance(raw, dict):
            _items = raw.get("items") or raw.get("data") or []
        elif isinstance(raw, list):
            _items = raw
        else:
            _items = []

        if isinstance(_items, list):
            items = _items

        STATUS_MAP = {
            "pending":   "en_attente",
            "certified": "certifiee",
            "error":     "erreur",
            "rejected":  "rejetee",
        }
        for doc in items:
            raw_status = doc.get("statut") or doc.get("status") or "pending"
            doc["statut"] = STATUS_MAP.get(raw_status, raw_status)

        return {"connected": True, "items": items, "total": len(items)}
    except Exception as exc:
        logger.warning(f"[FNE] bridge/documents error: {exc}")
        return {"connected": False, "items": [], "message": str(exc)}


@router.get("/check-status")
async def check_piece_status(
    piece: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Vérifier le statut FNE d'une pièce Sage."""
    cert = db.query(CertificationFNE).filter(
        CertificationFNE.user_id == current_user.id,
        CertificationFNE.numero_facture == piece,
    ).order_by(CertificationFNE.id.desc()).first()

    if not cert:
        return {"certifiee": False, "certification": None}

    return {
        "certifiee": cert.statut == "certifiee",
        "certification": {
            "id": cert.id,
            "statut": cert.statut,
            "code_mecef": cert.code_mecef,
            "date_certification": str(cert.date_certification) if cert.date_certification else None,
            "qr_code_data": cert.qr_code_data,
        }
    }


# 
# FNE EXCEL  Import & normalisation des factures depuis Excel
# Fonctionnalité parité avec `fne_excel_import_service.py` (Windows).
# 

class FneExcelLine(BaseModel):
    """Ligne facture parsée depuis Excel."""
    row: int = Field(..., description="Numéro de ligne dans le fichier Excel")
    numero_facture: Optional[str] = None
    date_facture: Optional[str] = None
    client: Optional[str] = None
    ifu_client: Optional[str] = None
    montant_ht: Optional[float] = None
    montant_tva: Optional[float] = None
    montant_ttc: Optional[float] = None
    designation: Optional[str] = None
    quantite: Optional[float] = None
    prix_unitaire: Optional[float] = None
    erreurs: List[str] = []
    raw: Dict[str, Any] = {}


class FneExcelParseResponse(BaseModel):
    filename: str
    total_lignes: int
    lignes_valides: int
    lignes_invalides: int
    lignes: List[FneExcelLine]


class FneExcelCertifyBatchRequest(BaseModel):
    lignes: List[FneExcelLine]


class FneExcelCertifyBatchResponse(BaseModel):
    total: int
    succes: int
    erreurs: int
    certifications: List[CertificationResponse]
    messages_erreur: List[str] = []


# Mapping souple des entêtes Excel  champs canoniques.
_EXCEL_HEADERS = {
    "numero_facture": ["numero_facture", "n° facture", "n°facture", "numero", "facture", "piece", "n piece", "ref"],
    "date_facture": ["date_facture", "date", "date facture"],
    "client": ["client", "raison sociale", "nom client", "tiers"],
    "ifu_client": ["ifu_client", "ifu", "ifu client", "ifu_tiers"],
    "montant_ht": ["montant_ht", "ht", "total ht", "montant ht"],
    "montant_tva": ["montant_tva", "tva", "total tva", "montant tva"],
    "montant_ttc": ["montant_ttc", "ttc", "total ttc", "montant ttc"],
    "designation": ["designation", "désignation", "libelle", "libellé", "description"],
    "quantite": ["quantite", "qté", "quantité", "qte"],
    "prix_unitaire": ["prix_unitaire", "pu", "prix unitaire", "pu ht"],
}


def _norm_header(h: Any) -> str:
    if h is None:
        return ""
    return str(h).strip().lower().replace("_", " ").replace("  ", " ")


def _build_header_index(headers: List[Any]) -> Dict[str, int]:
    """Retourne {champ_canonique: index_colonne} en testant les alias."""
    norm = [_norm_header(h) for h in headers]
    out: Dict[str, int] = {}
    for canon, aliases in _EXCEL_HEADERS.items():
        for i, h in enumerate(norm):
            if h in [a.lower() for a in aliases]:
                out[canon] = i
                break
    return out


def _to_float(v: Any) -> Optional[float]:
    if v is None or v == "":
        return None
    try:
        if isinstance(v, str):
            v = v.replace(" ", "").replace(",", ".").replace("\xa0", "")
        return float(v)
    except (TypeError, ValueError):
        return None


def _to_str(v: Any) -> Optional[str]:
    if v is None:
        return None
    s = str(v).strip()
    return s or None


@router.post("/excel/parse", response_model=FneExcelParseResponse)
async def parse_excel_factures(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """
    Parse un fichier Excel (.xlsx) contenant des factures à normaliser FNE.

    Détection automatique des entêtes (insensible à la casse, alias multiples).
    Retourne un aperçu structuré + erreurs de validation par ligne, sans
    persistance  pour permettre une revue avant la certification.
    """
    if not file.filename or not file.filename.lower().endswith((".xlsx", ".xlsm")):
        raise HTTPException(status_code=400, detail="Format invalide : .xlsx requis")

    try:
        from openpyxl import load_workbook
    except ImportError:
        raise HTTPException(status_code=500, detail="openpyxl non disponible côté serveur")

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Fichier vide")
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Fichier trop volumineux (>20 Mo)")

    try:
        wb = load_workbook(BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Lecture Excel impossible : {e}")

    rows = list(ws.iter_rows(values_only=True))
    if len(rows) < 2:
        raise HTTPException(status_code=400, detail="Fichier vide ou sans données")

    headers = list(rows[0])
    idx = _build_header_index(headers)
    if "numero_facture" not in idx:
        raise HTTPException(
            status_code=400,
            detail="Colonne 'numero_facture' introuvable. Vérifiez l'en-tête."
        )

    lignes: List[FneExcelLine] = []
    valides = 0
    invalides = 0

    for r, row in enumerate(rows[1:], start=2):
        if all((c is None or str(c).strip() == "") for c in row):
            continue
        get = lambda key: row[idx[key]] if key in idx and idx[key] < len(row) else None
        line = FneExcelLine(
            row=r,
            numero_facture=_to_str(get("numero_facture")),
            date_facture=_to_str(get("date_facture")),
            client=_to_str(get("client")),
            ifu_client=_to_str(get("ifu_client")),
            montant_ht=_to_float(get("montant_ht")),
            montant_tva=_to_float(get("montant_tva")),
            montant_ttc=_to_float(get("montant_ttc")),
            designation=_to_str(get("designation")),
            quantite=_to_float(get("quantite")),
            prix_unitaire=_to_float(get("prix_unitaire")),
            raw={(headers[i] if i < len(headers) else f"col_{i}"): str(v) if v is not None else None for i, v in enumerate(row)},
        )
        # Validation
        errs: List[str] = []
        if not line.numero_facture:
            errs.append("Numéro facture manquant")
        if not line.date_facture:
            errs.append("Date manquante")
        if line.montant_ttc is None and line.montant_ht is None:
            errs.append("Montant TTC ou HT requis")
        if line.montant_ttc is not None and line.montant_ttc <= 0:
            errs.append("Montant TTC  0")
        line.erreurs = errs
        if errs:
            invalides += 1
        else:
            valides += 1
        lignes.append(line)

    logger.info(f"FNE Excel parse: {len(lignes)} lignes ({valides} valides, {invalides} invalides)  user {current_user.id}")
    return FneExcelParseResponse(
        filename=file.filename,
        total_lignes=len(lignes),
        lignes_valides=valides,
        lignes_invalides=invalides,
        lignes=lignes,
    )


@router.post("/excel/certify-batch", response_model=FneExcelCertifyBatchResponse)
async def certify_excel_batch(
    payload: FneExcelCertifyBatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Certifie en lot les factures parsées depuis Excel.

    Pour chaque ligne valide :
      1. Crée (si absent) un Document Sage-compatible (type=6).
      2. Crée la CertificationFNE associée et appelle la DGI (mock pour l'instant).

    Skip silencieusement les lignes en erreur de validation.
    """
    config = db.query(ConfigFNE).filter(ConfigFNE.user_id == current_user.id).first()
    if not config:
        raise HTTPException(status_code=400, detail="Configuration FNE requise")

    succes = 0
    erreurs = 0
    certs: List[CertificationFNE] = []
    err_msgs: List[str] = []

    for line in payload.lignes:
        if line.erreurs:
            erreurs += 1
            continue
        try:
            # Trouver ou créer le document
            doc = db.query(Document).filter(
                Document.user_id == current_user.id,
                Document.numero_piece == line.numero_facture,
                Document.type_document == 6,
            ).first()
            if not doc:
                from datetime import date as _date
                try:
                    parsed_date = _date.fromisoformat((line.date_facture or "").replace("/", "-"))
                except Exception:
                    parsed_date = _date.today()
                doc = Document(
                    user_id=current_user.id,
                    type_document=6,
                    domaine=0,
                    numero_piece=line.numero_facture,
                    code_tiers=line.ifu_client or "PARTICULIER",
                    date_document=parsed_date,
                    total_ht=line.montant_ht or 0,
                    total_tva=line.montant_tva or 0,
                    total_ttc=line.montant_ttc or 0,
                    statut="valide",
                )
                db.add(doc)
                db.flush()

            # Vérifier si déjà certifiée
            existing = db.query(CertificationFNE).filter(
                CertificationFNE.document_id == doc.id,
                CertificationFNE.statut == "certifiee",
            ).first()
            if existing:
                certs.append(existing)
                succes += 1
                continue

            # Construire payload DGI pour cette ligne
            dgi_payload = _build_dgi_payload(doc, config, items=[
                {
                    'reference': line.numero_facture or 'REF',
                    'description': line.designation or f'Facture {line.numero_facture}',
                    'quantite': line.quantite or 1,
                    'prix_unitaire': line.prix_unitaire or line.montant_ht or 0,
                    'remise': 0,
                    'unite': 'U',
                    'tva_type': 'TVA',
                }
            ] if line.designation else None)
            dgi_payload['clientCompanyName'] = line.client or doc.code_tiers or 'PARTICULIER'
            new_cert = CertificationFNE(
                user_id=current_user.id,
                document_id=doc.id,
                numero_facture=doc.numero_piece,
                data_envoyee=dgi_payload,
                statut="en_attente",
                nb_tentatives=1,
                derniere_tentative=datetime.now(),
            )
            # Appel DGI réel si token, sinon simulation
            if getattr(config, 'api_token', None):
                dgi_result = _call_dgi_api(dgi_payload, config)
                if dgi_result.get('success'):
                    new_cert.statut = 'certifiee'
                    new_cert.date_certification = datetime.now()
                    new_cert.code_mecef = dgi_result.get('code_mecef') or dgi_result.get('reference')
                    new_cert.qr_code_data = dgi_result.get('data', {}).get('qr') or f"https://verify.dgi.ci/{new_cert.code_mecef}"
                else:
                    new_cert.statut = 'erreur'
                    new_cert.message_erreur = dgi_result.get('message') or dgi_result.get('error')
            else:
                new_cert.statut = 'certifiee'
                new_cert.date_certification = datetime.now()
                new_cert.code_mecef = f"MECeF-{doc.numero_piece}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                new_cert.qr_code_data = f"https://verify.dgi.ci/{new_cert.code_mecef}"
            db.add(new_cert)
            certs.append(new_cert)
            config.nb_factures_certifiees += 1
            config.derniere_certification = datetime.now()
            succes += 1
        except Exception as e:  # noqa: BLE001
            erreurs += 1
            err_msgs.append(f"Ligne {line.row} ({line.numero_facture}): {e}")
            db.rollback()
            continue

    db.commit()
    for c in certs:
        if c.id is not None:
            db.refresh(c)

    logger.info(f"FNE Excel certify batch: {succes} succès / {erreurs} erreurs  user {current_user.id}")
    return FneExcelCertifyBatchResponse(
        total=len(payload.lignes),
        succes=succes,
        erreurs=erreurs,
        certifications=[CertificationResponse.from_orm(c) for c in certs if c.id is not None],
        messages_erreur=err_msgs,
    )


# ─────────────────────────────────────────────────────────────────────────
# Sync VPS → Bridge SQLite
# ─────────────────────────────────────────────────────────────────────────

@router.post("/sync-to-bridge")
async def sync_fne_to_bridge(
    since: Optional[datetime] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Synchronise les certifications FNE VPS PostgreSQL → fne_data.db SQLite bridge.
    since : ISO datetime optionnel pour sync incrémentale (updated_at >= since).
    """
    from app.services.sync_vps_to_bridge import sync_fne
    company_id = str(current_user.company_id or current_user.id)
    return await sync_fne(current_user.id, company_id, db, since)
