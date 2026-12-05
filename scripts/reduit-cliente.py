#!/usr/bin/env python3
"""Réduit - gestione automatica delle organizzazioni clienti (account tecnico "automazione").

Uso (root, sulla VPS):
  reduit-cliente crea "Nome Cliente" admin@cliente.it   crea organizzazione + raccolte + gruppo tecnici
                                                       + policy + inviti (proprietario Infoservice e admin cliente)
  reduit-cliente conferma                               conferma i membri che hanno accettato l'invito
  reduit-cliente elenco                                 organizzazioni e stato dei membri
  reduit-cliente ripara                                 converte chiavi create da versioni precedenti (vedi cmd_ripara)
  reduit-cliente sincronizza [--prova]                  portale -> Reduit: crea le organizzazioni richieste dal portale
                                                       (pagina Area riservata, Reduit) e copia gli accessi remoti del
                                                       portale nella raccolta "Servizio Infoservice". --prova: non scrive

Configurazione: /root/.reduit-automazione (chmod 600), righe CHIAVE=valore:
  REDUIT_URL=https://reduit.infoservicelab.it
  BW_EMAIL=automazione@infoservicelab.it
  BW_CLIENTID=user.xxxxxxxx-....          (Impostazioni > Sicurezza > Chiavi > Visualizza chiave API)
  BW_CLIENTSECRET=xxxxxxxx
  BW_PASSWORD=master password dell'account automazione
  REDUIT_OWNER_EMAIL=federico.copeta@gmail.com   (invitato come Proprietario in ogni organizzazione)
  per "sincronizza" (uguali alle voci del file dei segreti del portale):
  PORTALE_PONTE=https://www.infoservicelab.it/reduit-ponte.asp
  REDUIT_SEGRETO=...        (firma delle richieste, almeno 32 caratteri)
  REDUIT_TRASPORTO=...      (cifratura delle password in viaggio, almeno 32 caratteri)

Crittografia compatibile Bitwarden (zero-knowledge): le chiavi delle organizzazioni sono generate e
cifrate qui, il server riceve solo dati cifrati. Richiede: python3-cryptography (argon2 solo se l'account usa Argon2).
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

from cryptography.hazmat.primitives import hashes, padding, serialization
from cryptography.hazmat.primitives.asymmetric import padding as apad
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.kdf.hkdf import HKDFExpand

CONF = os.environ.get("REDUIT_CONF", "/root/.reduit-automazione")
SERVIZIO, AZIENDA, TECNICI = "Servizio Infoservice", "Azienda", "Tecnici Infoservice"
# tipi Bitwarden
OWNER, ADMIN, USER = 0, 1, 2
POL_MASTER_PW, POL_SINGLE_ORG, POL_RESET_PW = 1, 3, 8
ST_INVITED, ST_ACCEPTED, ST_CONFIRMED = 0, 1, 2
b64e = lambda b: base64.b64encode(b).decode()
b64d = base64.b64decode


class Errore(Exception):
    pass


def die(msg):
    raise Errore(msg)


# ---------------------------------------------------------------- crittografia
class SymKey:
    def __init__(self, raw):
        assert len(raw) == 64
        self.enc, self.mac = raw[:32], raw[32:]
        self.raw = raw

    def encrypt(self, data: bytes) -> str:
        iv = os.urandom(16)
        p = padding.PKCS7(128).padder()
        e = Cipher(algorithms.AES(self.enc), modes.CBC(iv)).encryptor()
        ct = e.update(p.update(data) + p.finalize()) + e.finalize()
        mac = hmac.new(self.mac, iv + ct, hashlib.sha256).digest()
        return f"2.{b64e(iv)}|{b64e(ct)}|{b64e(mac)}"

    def decrypt(self, s: str) -> bytes:
        t, rest = s.split(".", 1)
        if t != "2":
            die(f"tipo di cifratura {t} non supportato")
        iv, ct, mac = (b64d(x) for x in rest.split("|"))
        if not hmac.compare_digest(mac, hmac.new(self.mac, iv + ct, hashlib.sha256).digest()):
            die("MAC non valido: password o chiave errata")
        d = Cipher(algorithms.AES(self.enc), modes.CBC(iv)).decryptor()
        u = padding.PKCS7(128).unpadder()
        return u.update(d.update(ct) + d.finalize()) + u.finalize()

    def enc_str(self, text: str) -> str:
        return self.encrypt(text.encode())


def master_key(password, email, kdf):
    salt = email.strip().lower().encode()
    if kdf["kdf"] == 0:
        return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, kdf["kdfIterations"], 32)
    try:
        from argon2.low_level import Type, hash_secret_raw
    except ImportError:
        die("l'account usa Argon2: installa python3-argon2 (apt install python3-argon2)")
    return hash_secret_raw(password.encode(), hashlib.sha256(salt).digest(), time_cost=kdf["kdfIterations"],
                           memory_cost=kdf["kdfMemory"] * 1024, parallelism=kdf["kdfParallelism"],
                           hash_len=32, type=Type.ID)


def stretch(mk):
    e = HKDFExpand(hashes.SHA256(), 32, b"enc").derive(mk)
    m = HKDFExpand(hashes.SHA256(), 32, b"mac").derive(mk)
    return SymKey(e + m)


def rsa_encrypt(public_b64, data):
    pub = serialization.load_der_public_key(b64d(public_b64))
    ct = pub.encrypt(data, apad.OAEP(mgf=apad.MGF1(hashes.SHA1()), algorithm=hashes.SHA1(), label=None))
    return f"4.{b64e(ct)}"


def rsa_decrypt(private_key, s):
    t, ct = s.split(".", 1)
    if t not in ("4", "3"):
        die(f"tipo di cifratura asimmetrica {t} non supportato")
    ct = ct.split("|")[0]
    alg = hashes.SHA1() if t == "4" else hashes.SHA256()
    return private_key.decrypt(b64d(ct), apad.OAEP(mgf=apad.MGF1(alg), algorithm=alg, label=None))


# ---------------------------------------------------------------- client API
class Reduit:
    def __init__(self, conf):
        self.url = conf["REDUIT_URL"].rstrip("/")
        self.email = conf["BW_EMAIL"]
        self.token = None
        self.login(conf["BW_CLIENTID"], conf["BW_CLIENTSECRET"])
        self.unlock(conf["BW_PASSWORD"])

    def req(self, method, path, body=None, form=None, auth=True):
        data, headers = None, {"Accept": "application/json", "Bitwarden-Client-Name": "cli",
                               "Bitwarden-Client-Version": "2026.11.0"}
        if form is not None:
            data = urllib.parse.urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        if auth:
            headers["Authorization"] = f"Bearer {self.token}"
        r = urllib.request.Request(self.url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(r, timeout=30) as resp:
                txt = resp.read().decode()
                return json.loads(txt) if txt.strip() else {}
        except urllib.error.HTTPError as e:
            die(f"{method} {path} -> HTTP {e.code}: {e.read().decode()[:400]}")

    def login(self, cid, secret):
        dev = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"reduit-automazione-{cid}"))
        t = self.req("POST", "/identity/connect/token", auth=False, form={
            "grant_type": "client_credentials", "scope": "api", "client_id": cid, "client_secret": secret,
            "deviceType": 8, "deviceIdentifier": dev, "deviceName": "reduit-automazione"})
        self.token = t["access_token"]

    def unlock(self, password):
        kdf = self.req("POST", "/identity/accounts/prelogin", {"email": self.email}, auth=False)
        kdf = {k[0].lower() + k[1:]: v for k, v in kdf.items()}
        self.profile = self.req("GET", "/api/accounts/profile")
        p = {k[0].lower() + k[1:]: v for k, v in self.profile.items()}
        self.user_key = SymKey(stretch(master_key(password, self.email, kdf)).decrypt(p["key"]))
        self.private_key = serialization.load_der_private_key(self.user_key.decrypt(p["privateKey"]), None)
        self.orgs = {o["name"]: o for o in p.get("organizations", [])}

    def refresh(self):
        self.profile = self.req("GET", "/api/accounts/profile")
        p = {k[0].lower() + k[1:]: v for k, v in self.profile.items()}
        self.orgs = {o["name"]: o for o in p.get("organizations", [])}

    def public_key_b64(self):
        return b64e(self.private_key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo))

    def org_key(self, org):
        k = org["key"]
        # chi crea l'organizzazione riceve la chiave cifrata con la propria chiave utente (tipo 2),
        # i membri confermati con la propria chiave pubblica RSA (tipo 4)
        return SymKey(self.user_key.decrypt(k) if k.startswith("2.") else rsa_decrypt(self.private_key, k))

    # -- operazioni
    def create_org(self, name, billing_email):
        org_raw = os.urandom(64)
        org_key = SymKey(org_raw)
        priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        pub_der = priv.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        priv_der = priv.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption())
        org = self.req("POST", "/api/organizations", {
            "name": name, "billingEmail": billing_email, "planType": 0,
            "key": rsa_encrypt(self.public_key_b64(), org_raw),
            "keys": {"publicKey": b64e(pub_der), "encryptedPrivateKey": org_key.encrypt(priv_der)},
            "collectionName": org_key.enc_str(SERVIZIO)})
        return org["id"] if "id" in org else org["Id"], org_key

    def collections(self, org_id, org_key):
        cols = self.req("GET", f"/api/organizations/{org_id}/collections").get("data", [])
        return {org_key.decrypt(c["name"]).decode(): c for c in cols}


# ---------------------------------------------------------------- ponte col portale
class Ponte:
    """Chiamate firmate a reduit-ponte.asp (stesso schema di fortlink-ponte.asp)."""

    def __init__(self, conf):
        self.url = conf.get("PORTALE_PONTE", "https://www.infoservicelab.it/reduit-ponte.asp")
        self.segreto = conf.get("REDUIT_SEGRETO", "").strip()
        tr = conf.get("REDUIT_TRASPORTO", "").strip()
        if len(self.segreto) < 32 or len(tr) < 32:
            die(f"{CONF}: REDUIT_SEGRETO e REDUIT_TRASPORTO servono per sincronizza (almeno 32 caratteri)")
        self.k_trasporto = hashlib.sha256(tr.encode()).digest()

    def chiama(self, azione, dati=None):
        corpo = json.dumps(dati or {}, ensure_ascii=True, separators=(",", ":"))
        orario, nonce = str(int(time.time())), secrets.token_hex(16)
        firma = hmac.new(self.segreto.encode(), f"{orario}\n{nonce}\n{azione}\n{corpo}".encode(), hashlib.sha256).hexdigest()
        r = urllib.request.Request(self.url, data=corpo.encode(), method="POST", headers={
            "Content-Type": "application/json", "X-RD-Time": orario, "X-RD-Nonce": nonce,
            "X-RD-Azione": azione, "X-RD-Firma": firma})
        try:
            with urllib.request.urlopen(r, timeout=60) as resp:
                return json.loads(resp.read().decode() or "{}")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                die(f"il portale ha rifiutato '{azione}' (404): controlla REDUIT_IP, i segreti e l'orologio. "
                    "Il motivo e' nel registro accessi_log del portale (azione reduit_ponte)")
            die(f"portale, azione {azione}: HTTP {e.code} {e.read().decode()[:300]}")
        except urllib.error.URLError as e:
            die(f"portale non raggiungibile: {e.reason}")

    def apri(self, v):
        """t1$<iv>$<dati> (AES-256-CBC, chiave SHA-256 di REDUIT_TRASPORTO) -> testo"""
        if not v:
            return ""
        parti = v.split("$")
        if len(parti) != 3 or parti[0] != "t1":
            die("password dal portale in un formato inatteso")
        d = Cipher(algorithms.AES(self.k_trasporto), modes.CBC(b64d(parti[1]))).decryptor()
        u = padding.PKCS7(128).unpadder()
        return (u.update(d.update(b64d(parti[2])) + d.finalize()) + u.finalize()).decode()


CAMPO_ID = "portale_id"


def voce_da_accesso(a, pw):
    """valori in chiaro della voce Reduit per un accesso del portale"""
    tipo, et, idr = (a.get("tipo") or "").strip(), (a.get("etichetta") or "").strip(), (a.get("id_remoto") or "").strip()
    nome = " - ".join(x for x in (tipo, et or idr) if x) or f"Accesso {a['id']}"
    if a.get("sede"):
        nome += f" ({a['sede'].strip()})"
    uri = ""
    if tipo.lower() == "pannello web" and idr and " " not in idr:
        uri = idr if idr.lower().startswith(("http://", "https://")) else "http://" + idr
    elif tipo.lower() == "anydesk" and idr:
        uri = "anydesk:" + idr.replace(" ", "")
    elif tipo.lower() in ("rustdesk", "fortlink") and idr:
        uri = "rustdesk://" + idr.replace(" ", "")
    campi = [(CAMPO_ID, str(a["id"]), 1)]
    if idr:
        campi.append(("ID remoto" if tipo.lower() != "pannello web" else "Indirizzo", idr, 0))
    if tipo:
        campi.append(("Tipo", tipo, 0))
    note = (a.get("note") or "").strip()
    note = (note + "\n\n" if note else "") + "Copiato dal portale Infoservice: le modifiche si fanno nel portale."
    return {"nome": nome, "utente": (a.get("utente") or "").strip(), "pw": pw, "uri": uri, "note": note, "campi": campi}


def cifra_voce(k, v):
    return {
        "name": k.enc_str(v["nome"]), "notes": k.enc_str(v["note"]),
        "login": {"username": k.enc_str(v["utente"]) if v["utente"] else None,
                  "password": k.enc_str(v["pw"]) if v["pw"] else None,
                  "uris": [{"uri": k.enc_str(v["uri"]), "match": None}] if v["uri"] else None, "totp": None},
        "fields": [{"name": k.enc_str(n), "value": k.enc_str(x), "type": t, "linkedId": None} for n, x, t in v["campi"]],
    }


def leggi_voce(k, c):
    """voce Reduit cifrata -> stessi valori in chiaro di voce_da_accesso (per vedere se e' cambiata)"""
    dec = lambda x: k.decrypt(x).decode() if x else ""
    c = {kk[0].lower() + kk[1:]: vv for kk, vv in c.items()}
    lg = {kk[0].lower() + kk[1:]: vv for kk, vv in (c.get("login") or {}).items()}
    uris = lg.get("uris") or []
    campi = []
    for f in c.get("fields") or []:
        f = {kk[0].lower() + kk[1:]: vv for kk, vv in f.items()}
        campi.append((dec(f.get("name")), dec(f.get("value")), f.get("type")))
    uri = ""
    if uris:
        u0 = {kk[0].lower() + kk[1:]: vv for kk, vv in uris[0].items()}
        uri = dec(u0.get("uri"))
    return {"nome": dec(c.get("name")), "utente": dec(lg.get("username")), "pw": dec(lg.get("password")),
            "uri": uri, "note": dec(c.get("notes")), "campi": campi}


def sincronizza_org(api, ponte, az, org, prova):
    """copia gli accessi del portale di un'azienda nella raccolta Servizio. Restituisce (voci, messaggio)."""
    k = api.org_key(org)
    oid = org["id"]
    servizio = api.collections(oid, k).get(SERVIZIO)
    if not servizio:
        die(f"raccolta '{SERVIZIO}' non trovata")
    acc = ponte.chiama("accessi", {"azienda_id": az})["accessi"]
    # voci gia' copiate: solo quelle della raccolta Servizio con il campo portale_id
    esistenti, cestino = {}, {}
    for c in api.req("GET", f"/api/ciphers/organization-details?organizationId={oid}").get("data", []):
        if servizio["id"] not in (c.get("collectionIds") or []):
            continue
        for f in c.get("fields") or []:
            try:
                if k.decrypt(f["name"]).decode() == CAMPO_ID:
                    (cestino if c.get("deletedDate") else esistenti)[k.decrypt(f["value"]).decode()] = c
            except Errore:
                pass
    nuove = mod = cest = err = 0
    visti = set()
    for a in acc:
        pid = str(a["id"])
        if a.get("errore"):
            err += 1
            visti.add(pid)   # password illeggibile: la voce che c'e' resta com'e'
            print(f"   ! accesso {pid}: {a['errore']}")
            continue
        if not a.get("attivo"):
            continue
        visti.add(pid)
        v = voce_da_accesso(a, ponte.apri(a.get("pw")))
        c = esistenti.get(pid)
        if c is None and pid in cestino:
            # riattivato nel portale: la voce torna dal cestino invece di essere creata di nuovo
            c = cestino[pid]
            print(f"   ^ {v['nome']} (ripresa dal cestino)")
            if not prova:
                api.req("PUT", f"/api/ciphers/{c['id']}/restore-admin")
            esistenti[pid] = c
        corpo = dict(cifra_voce(k, v), type=1, organizationId=oid, folderId=None, favorite=False,
                     reprompt=0, encryptedFor=api.profile["id"])
        if c is None:
            nuove += 1
            print(f"   + {v['nome']}")
            if not prova:
                api.req("POST", "/api/ciphers/create", {"cipher": corpo, "collectionIds": [servizio["id"]]})
        elif leggi_voce(k, c) != v:
            mod += 1
            print(f"   ~ {v['nome']}")
            if not prova:
                api.req("PUT", f"/api/ciphers/{c['id']}/admin", dict(corpo, collectionIds=[servizio["id"]]))
    for pid, c in esistenti.items():
        if pid not in visti:
            cest += 1
            print(f"   - {leggi_voce(k, c)['nome']} (nel cestino: disattivato o tolto dal portale)")
            if not prova:
                api.req("PUT", f"/api/ciphers/{c['id']}/delete-admin")
    # utenti disattivati nel portale -> revocati nell'organizzazione (solo ruolo Utente; mai riattivati da soli)
    rev = revoca_disattivati(api, ponte, az, oid, prova)
    tot = len(esistenti) + nuove - cest
    msg = f"{nuove} nuove, {mod} aggiornate, {cest} nel cestino" + (f", {err} password non leggibili" if err else "") \
        + (f", revocati: {', '.join(rev)}" if rev else "")
    return tot, msg


def cambia_referente(api, org, nuovo, vecchio, prova):
    """invita il nuovo referente (Utente: Servizio in sola lettura, Azienda gestita) e toglie il vecchio.
    Non tocca mai proprietari e amministratori; se il nuovo c'e' gia' o il vecchio non c'e' piu' salta il passo."""
    oid, k = org["id"], api.org_key(org)
    membri = {(m.get("email") or "").lower(): m for m in api.req("GET", f"/api/organizations/{oid}/users").get("data", [])}
    cols = api.collections(oid, k)
    fatto = []
    if nuovo.lower() not in membri:
        print(f"   + invito {nuovo} come Utente")
        if not prova:
            api.req("POST", f"/api/organizations/{oid}/users/invite", {
                "emails": [nuovo], "type": USER, "accessAll": False, "groups": [], "permissions": {},
                "accessSecretsManager": False,
                "collections": [access(read_only=True, id_=cols[SERVIZIO]["id"]), access(manage=True, id_=cols[AZIENDA]["id"])]})
        fatto.append(f"invitato {nuovo}")
    v = membri.get((vecchio or "").lower())
    if v and vecchio.lower() != nuovo.lower():
        if v.get("type") == USER:
            print(f"   - tolgo {vecchio}")
            if not prova:
                api.req("DELETE", f"/api/organizations/{oid}/users/{v['id']}")
            fatto.append(f"tolto {vecchio}")
        else:
            fatto.append(f"{vecchio} lasciato (proprietario o amministratore)")
    return "referente: " + (", ".join(fatto) if fatto else f"{nuovo} era gia' a posto")


ST_REVOKED = -1


def revoca_disattivati(api, ponte, az, oid, prova):
    """revoca i membri (ruolo Utente) la cui email appartiene a un utente del portale disattivato.
    Chi non e' nel portale non viene toccato; la riattivazione si fa a mano dalla Console."""
    utenti = ponte.chiama("utenti", {"azienda_id": az}).get("utenti", [])
    disattivi = {u["email"].strip().lower() for u in utenti if u.get("email") and not u.get("attivo")}
    attivi = {u["email"].strip().lower() for u in utenti if u.get("email") and u.get("attivo")}
    revocati = []
    for m in api.req("GET", f"/api/organizations/{oid}/users").get("data", []):
        em = (m.get("email") or "").lower()
        # la stessa email puo' stare su un utente disattivato e su uno attivo: vince quello attivo
        if em in disattivi and em not in attivi and m.get("type") == USER and m.get("status") != ST_REVOKED:
            print(f"   x revoco {em} (disattivato nel portale)")
            if not prova:
                api.req("PUT", f"/api/organizations/{oid}/users/{m['id']}/revoke")
            revocati.append(em)
    return revocati


def cmd_sincronizza(api, conf, prova=False):
    ponte = Ponte(conf)
    if prova:
        print("(prova: non scrivo niente, ne' in Reduit ne' nel portale)")
    # 1. attivazioni chieste dal portale (un amministratore ha premuto "Attiva": e' il via libera all'invito)
    for r in ponte.chiama("richieste").get("richieste", []):
        nome, email = r["nome"].strip(), r["email"].strip()
        print(f"==> Attivazione richiesta: {nome} (referente {email})")
        if prova:
            continue
        try:
            org_id = cmd_crea(api, conf, nome, email)
            ponte.chiama("esito", {"azienda_id": r["azienda_id"], "ok": True, "org_id": org_id,
                                   "messaggio": f"organizzazione creata, invito a {email}"})
        except Errore as e:
            print(f"\033[1;31m   errore: {e}\033[0m")
            ponte.chiama("esito", {"azienda_id": r["azienda_id"], "ok": False, "messaggio": str(e)[:390]})
        api.refresh()
    per_id = {o["id"]: o for o in api.orgs.values()}
    # 2. cambi di referente decisi nel portale
    for r in ponte.chiama("referenti").get("referenti", []):
        print(f"==> Cambio referente: {r['nome']} -> {r['email']}")
        org = per_id.get(r.get("org_id"))
        try:
            if org is None or org.get("type") not in (OWNER, ADMIN):
                die("organizzazione non trovata o l'account automazione non ne e' amministratore")
            msg, ok = cambia_referente(api, org, r["email"].strip(), (r.get("email_prec") or "").strip(), prova), True
        except Errore as e:
            msg, ok = f"cambio referente non riuscito: {e}", False
            print(f"\033[1;31m   {msg}\033[0m")
        if not prova:
            ponte.chiama("referente_esito", {"azienda_id": r["azienda_id"], "ok": ok, "messaggio": msg[:390]})
    # 3. accessi del portale -> raccolta Servizio Infoservice
    for r in ponte.chiama("attivi").get("attivi", []):
        print(f"==> {r['nome']}")
        org = per_id.get(r.get("org_id"))
        try:
            if org is None:
                die("organizzazione non trovata (cancellata, o l'account automazione non ne fa parte)")
            if org.get("type") not in (OWNER, ADMIN):
                die("l'account automazione non e' amministratore dell'organizzazione")
            voci, msg = sincronizza_org(api, ponte, r["azienda_id"], org, prova)
            print(f"   {msg}")
        except Errore as e:
            voci, msg = None, f"errore: {e}"
            print(f"\033[1;31m   {msg}\033[0m")
        if not prova:
            ponte.chiama("sincronizzato", {"azienda_id": r["azienda_id"], "voci": voci, "messaggio": msg[:390]})
    # 4. membri che hanno accettato l'invito (stesso accesso: un solo login ogni passata)
    if not prova:
        cmd_conferma(api, conf)


# ---------------------------------------------------------------- comandi
def access(read_only=False, hide=False, manage=False, id_=None):
    a = {"readOnly": read_only, "hidePasswords": hide, "manage": manage}
    if id_:
        a["id"] = id_
    return a


def cmd_crea(api, conf, name, client_email):
    if name in api.orgs:
        die(f"l'organizzazione '{name}' esiste già")
    print(f"==> Creo l'organizzazione '{name}'")
    org_id, org_key = api.create_org(name, conf.get("REDUIT_OWNER_EMAIL", api.email))
    cols = api.collections(org_id, org_key)
    servizio = cols[SERVIZIO]["id"]
    print(f"    raccolta '{SERVIZIO}' creata")
    azienda = api.req("POST", f"/api/organizations/{org_id}/collections", {
        "name": org_key.enc_str(AZIENDA), "externalId": None, "groups": [], "users": []})["id"]
    print(f"    raccolta '{AZIENDA}' creata")
    api.req("POST", f"/api/organizations/{org_id}/groups", {
        "name": TECNICI, "accessAll": False, "externalId": None, "users": [],
        "collections": [access(id_=servizio)]})
    print(f"    gruppo '{TECNICI}' creato (Modifica voci su {SERVIZIO})")
    for ptype, data, label in [
            (POL_SINGLE_ORG, None, "Organizzazione unica"),
            (POL_RESET_PW, {"autoEnrollEnabled": True}, "Recupero account (iscrizione automatica)"),
            (POL_MASTER_PW, {"minComplexity": 3, "minLength": 12, "requireUpper": False, "requireLower": False,
                             "requireNumbers": False, "requireSpecial": False, "enforceOnLogin": False},
             "Requisiti master password (12 caratteri, complessità Buona)")]:
        api.req("PUT", f"/api/organizations/{org_id}/policies/{ptype}", {"policy": {"enabled": True, "data": data}})
        print(f"    policy: {label}")
    owner = conf.get("REDUIT_OWNER_EMAIL")
    if owner and owner.lower() != api.email.lower():
        api.req("POST", f"/api/organizations/{org_id}/users/invite", {
            "emails": [owner], "type": OWNER, "accessAll": True, "collections": [], "groups": [],
            "permissions": {}, "accessSecretsManager": False})
        print(f"    invitato {owner} come Proprietario")
    api.req("POST", f"/api/organizations/{org_id}/users/invite", {
        "emails": [client_email], "type": USER, "accessAll": False, "groups": [], "permissions": {},
        "accessSecretsManager": False,
        "collections": [access(read_only=True, id_=servizio), access(manage=True, id_=azienda)]})
    print(f"    invitato {client_email} come Utente ({AZIENDA}: gestisce, {SERVIZIO}: sola lettura)")
    print(f"\033[1;32m✔ Organizzazione '{name}' pronta.\033[0m Dopo l'accettazione degli inviti: reduit-cliente conferma")
    return org_id


def cmd_conferma(api, conf):
    n = 0
    for name, o in sorted(api.orgs.items()):
        if o.get("type") not in (OWNER, ADMIN):
            continue
        org_key = api.org_key(o)
        for m in api.req("GET", f"/api/organizations/{o['id']}/users").get("data", []):
            if m.get("status") != ST_ACCEPTED:
                continue
            pk = api.req("GET", f"/api/users/{m['userId']}/public-key")["publicKey"]
            api.req("POST", f"/api/organizations/{o['id']}/users/{m['id']}/confirm",
                    {"key": rsa_encrypt(pk, org_key.raw)})
            print(f"✔ {name}: confermato {m.get('email')}")
            n += 1
    print(f"{n} membri confermati")


def cmd_ripara(api, conf, db="/opt/reduit/data/db.sqlite3"):
    """Converte le chiavi organizzazione dell'account tecnico salvate nel vecchio formato (tipo 2,
    create dalle prime versioni dello script) nel formato RSA (tipo 4) che la cassaforte web sa leggere."""
    import shutil, sqlite3, time
    da_riparare = {n: o for n, o in api.orgs.items() if o["key"].startswith("2.")}
    if not da_riparare:
        print("Nessuna chiave da riparare."); return
    if not os.path.exists(db):
        die(f"database non trovato: {db} (imposta REDUIT_DB)")
    bak = f"{db}.prima-di-ripara-{time.strftime('%Y%m%d-%H%M%S')}"
    con = sqlite3.connect(db)
    con.execute(f"VACUUM INTO '{bak}'")
    print(f"backup del database: {bak}")
    uid = api.profile["id"]
    for name, o in da_riparare.items():
        new = rsa_encrypt(api.public_key_b64(), api.org_key(o).raw)
        cur = con.execute("UPDATE users_organizations SET akey=? WHERE user_uuid=? AND org_uuid=?", (new, uid, o["id"]))
        print(f"✔ {name}: chiave convertita ({cur.rowcount} riga)")
    con.commit(); con.close()
    print("Fatto. Esci e rientra con l'account tecnico nella cassaforte web.")


def cmd_elenco(api, conf):
    stato = {ST_INVITED: "invitato", ST_ACCEPTED: "da confermare", ST_CONFIRMED: "confermato", -1: "revocato"}
    ruolo = {OWNER: "proprietario", ADMIN: "amministratore", USER: "utente", 4: "personalizzato"}
    for name, o in sorted(api.orgs.items()):
        print(f"\n{name}")
        if o.get("type") not in (OWNER, ADMIN):
            print("   (l'account automazione non è amministratore)")
            continue
        for m in api.req("GET", f"/api/organizations/{o['id']}/users").get("data", []):
            print(f"   {m.get('email'):40} {ruolo.get(m.get('type'), m.get('type')):15} {stato.get(m.get('status'), m.get('status'))}")


def load_conf():
    if not os.path.exists(CONF):
        die(f"manca {CONF} (vedi l'intestazione dello script)")
    if os.stat(CONF).st_mode & 0o077:
        die(f"{CONF} deve essere leggibile solo da root: chmod 600 {CONF}")
    conf = {}
    for line in open(CONF, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            conf[k.strip()] = v.strip()
    for k in ("REDUIT_URL", "BW_EMAIL", "BW_CLIENTID", "BW_CLIENTSECRET", "BW_PASSWORD"):
        if not conf.get(k):
            die(f"{CONF}: manca {k}")
    return conf


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ("crea", "conferma", "elenco", "ripara", "sincronizza") or (a[0] == "crea" and len(a) != 3):
        print(__doc__.split("Configurazione:")[0])
        sys.exit(2)
    try:
        conf = load_conf()
        api = Reduit(conf)
        {"crea": lambda: cmd_crea(api, conf, a[1], a[2]),
         "conferma": lambda: cmd_conferma(api, conf),
         "elenco": lambda: cmd_elenco(api, conf),
         "sincronizza": lambda: cmd_sincronizza(api, conf, "--prova" in a),
         "ripara": lambda: cmd_ripara(api, conf, os.environ.get("REDUIT_DB", "/opt/reduit/data/db.sqlite3"))}[a[0]]()
    except Errore as e:
        print(f"\033[1;31mERRORE: {e}\033[0m", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
