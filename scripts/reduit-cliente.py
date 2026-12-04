#!/usr/bin/env python3
"""Réduit - gestione automatica delle organizzazioni clienti (account tecnico "automazione").

Uso (root, sulla VPS):
  reduit-cliente crea "Nome Cliente" admin@cliente.it   crea organizzazione + raccolte + gruppo tecnici
                                                       + policy + inviti (proprietario Infoservice e admin cliente)
  reduit-cliente conferma                               conferma i membri che hanno accettato l'invito
  reduit-cliente elenco                                 organizzazioni e stato dei membri
  reduit-cliente ripara                                 converte chiavi create da versioni precedenti (vedi cmd_ripara)

Configurazione: /root/.reduit-automazione (chmod 600), righe CHIAVE=valore:
  REDUIT_URL=https://reduit.infoservicelab.it
  BW_EMAIL=automazione@infoservicelab.it
  BW_CLIENTID=user.xxxxxxxx-....          (Impostazioni > Sicurezza > Chiavi > Visualizza chiave API)
  BW_CLIENTSECRET=xxxxxxxx
  BW_PASSWORD=master password dell'account automazione
  REDUIT_OWNER_EMAIL=federico.copeta@gmail.com   (invitato come Proprietario in ogni organizzazione)

Crittografia compatibile Bitwarden (zero-knowledge): le chiavi delle organizzazioni sono generate e
cifrate qui, il server riceve solo dati cifrati. Richiede: python3-cryptography (argon2 solo se l'account usa Argon2).
"""
import base64
import hashlib
import hmac
import json
import os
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


def die(msg):
    print(f"\033[1;31mERRORE: {msg}\033[0m", file=sys.stderr)
    sys.exit(1)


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
    if not a or a[0] not in ("crea", "conferma", "elenco", "ripara") or (a[0] == "crea" and len(a) != 3):
        print(__doc__.split("Configurazione:")[0])
        sys.exit(2)
    conf = load_conf()
    api = Reduit(conf)
    {"crea": lambda: cmd_crea(api, conf, a[1], a[2]),
     "conferma": lambda: cmd_conferma(api, conf),
     "elenco": lambda: cmd_elenco(api, conf),
     "ripara": lambda: cmd_ripara(api, conf, os.environ.get("REDUIT_DB", "/opt/reduit/data/db.sqlite3"))}[a[0]]()


if __name__ == "__main__":
    main()
