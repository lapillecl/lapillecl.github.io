"""Acceso a la API de Mercado Libre para La Pillé.

El token de acceso dura ~3 horas y el de renovación (refresh token) cambia en cada uso.
El refresh token vigente se guarda CIFRADO en herramientas/ml-token.enc (AES-256 con una clave derivada
del secreto ML_CLIENT_SECRET), así el repositorio público nunca lo expone.

Uso:
  python scripts/ml_api.py autorizar   -> cambia el código de un solo uso (secreto ML_AUTH_CODE) por el acceso permanente
  python scripts/ml_api.py probar      -> renueva el acceso y hace una consulta de prueba (/users/me y /trends/MLC)
Variables: ML_CLIENT_ID, ML_CLIENT_SECRET (secretos), ML_AUTH_CODE (solo para autorizar), ML_REDIRECT.
"""
import base64, hashlib, json, os, subprocess, sys, urllib.error, urllib.parse, urllib.request

CID = os.environ.get("ML_CLIENT_ID", "").strip()
SECRET = os.environ.get("ML_CLIENT_SECRET", "").strip()
REDIRECT = os.environ.get("ML_REDIRECT", "https://lapillecl.github.io/")
ARCHIVO = "herramientas/ml-token.enc"
API = "https://api.mercadolibre.com"


def clave():
    return hashlib.sha256(("lapille-ml|" + SECRET).encode()).hexdigest()


def cifrar(texto):
    r = subprocess.run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt", "-a", "-A", "-pass", "env:LP_KEY"],
                       input=texto.encode(), capture_output=True, env=dict(os.environ, LP_KEY=clave()), check=True)
    return r.stdout.decode()


def descifrar(blob):
    r = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-a", "-A", "-pass", "env:LP_KEY"],
                       input=blob.encode(), capture_output=True, env=dict(os.environ, LP_KEY=clave()), check=True)
    return r.stdout.decode()


def post_token(datos):
    req = urllib.request.Request(API + "/oauth/token", data=urllib.parse.urlencode(datos).encode(),
                                 headers={"accept": "application/json", "content-type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode()[:300]
        sys.exit(f"Mercado Libre rechazó el pedido de token ({e.code}): {cuerpo}")


def guardar_refresh(rt):
    with open(ARCHIVO, "w") as f:
        f.write(cifrar(rt) + "\n")


def acceso():
    """Devuelve un access token vigente y deja guardado el nuevo refresh token."""
    if not os.path.exists(ARCHIVO):
        sys.exit("No hay acceso guardado: falta correr 'autorizar'.")
    rt = descifrar(open(ARCHIVO).read().strip())
    t = post_token({"grant_type": "refresh_token", "client_id": CID, "client_secret": SECRET, "refresh_token": rt})
    if t.get("refresh_token"):
        guardar_refresh(t["refresh_token"])
    print(f"::add-mask::{t['access_token']}")
    return t["access_token"]


def get(ruta, token):
    req = urllib.request.Request(API + ruta, headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def main():
    modo = sys.argv[1] if len(sys.argv) > 1 else "probar"
    if not CID or not SECRET or (modo == "probar" and not os.path.exists(ARCHIVO)):
        # Mientras Mercado Libre aprueba la aplicación y no hay acceso guardado, no fallar (evita correos de error).
        print("API de Mercado Libre aún sin configurar (faltan secretos o autorización). Nada que hacer.")
        if modo == "autorizar" and (not CID or not SECRET):
            sys.exit("Faltan los secretos ML_CLIENT_ID y/o ML_CLIENT_SECRET.")
        return
    if modo == "autorizar":
        code = os.environ.get("ML_AUTH_CODE", "").strip()
        if not code:
            sys.exit("Falta el secreto ML_AUTH_CODE (el código TG-... que aparece en la dirección después de autorizar).")
        if code.startswith("http"):
            code = urllib.parse.parse_qs(urllib.parse.urlparse(code).query).get("code", [""])[0]
        t = post_token({"grant_type": "authorization_code", "client_id": CID, "client_secret": SECRET, "code": code, "redirect_uri": REDIRECT})
        if not t.get("refresh_token"):
            sys.exit("Mercado Libre no entregó refresh token: revisa que la aplicación tenga el permiso 'offline_access'.")
        guardar_refresh(t["refresh_token"])
        print("Autorización lista: acceso permanente guardado (cifrado). Ya puedes borrar el secreto ML_AUTH_CODE.")
        token = t["access_token"]
    else:
        token = acceso()
    yo = get("/users/me", token)
    print(f"Conectado como usuario {yo.get('nickname')} (id {yo.get('id')}).")
    try:
        tr = get("/trends/MLC", token)
        print("Tendencias de la semana:", ", ".join(x.get("keyword", "") for x in tr[:10]))
    except urllib.error.HTTPError as e:
        print("Tendencias no disponibles:", e.code)


if __name__ == "__main__":
    main()
