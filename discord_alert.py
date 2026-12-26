import ipaddress, json, os, time
import requests

WEBHOOK_URL = os.environ["DISCORD_WEBHOOK_URL"]
LOG_FILE = os.getenv("COWRIE_JSON_PATH", "cowrie-data/logs/cowrie.json")
geo_cache = {}

def geo(ip):
    if ipaddress.ip_address(ip).is_private:
        return "Red interna"
    if ip not in geo_cache:
        try:
            url = f"http://ip-api.com/json/{ip}?fields=status,country,city,isp"
            r = requests.get(url, timeout=3).json()
            ok = r.get("status") == "success"
            geo_cache[ip] = f"{r.get('city')}, {r.get('country')} ({r.get('isp')})" if ok else "Desconocida"
        except requests.RequestException:
            return "No disponible"
    return geo_cache[ip]

def alert(title, desc, color):
    body = {"embeds": [{"title": title, "description": desc, "color": color}]}
    try:
        requests.post(WEBHOOK_URL, json=body, timeout=5)
    except requests.RequestException as e:
        print(f"[!] Discord: {e}", flush=True)

def follow(path):
    while not os.path.exists(path):
        time.sleep(2)
    f = open(path)
    f.seek(0, 2)
    inode = os.fstat(f.fileno()).st_ino
    while True:
        line = f.readline()
        if line:
            yield line
            continue
        time.sleep(0.5)
        try:
            if os.stat(path).st_ino != inode:
                f.close()
                f = open(path)
                inode = os.fstat(f.fileno()).st_ino
        except FileNotFoundError:
            pass

alert("Honeypot monitor", "Servicio iniciado.", 0x00ff00)
for line in follow(LOG_FILE):
    try:
        e = json.loads(line)
    except json.JSONDecodeError:
        continue
    ip, ev = e.get("src_ip", "?"), e.get("eventid")
    if ev == "cowrie.session.connect":
        alert("Nueva conexión", f"**IP:** `{ip}`\n**Origen:** {geo(ip)}", 0xffa500)
    elif ev in ("cowrie.login.success", "cowrie.login.failed"):
        ok = ev.endswith("success")
        alert("Login OK" if ok else "Login fallido",
              f"`{e.get('username')}` / `{e.get('password')}`\n**IP:** `{ip}` ({geo(ip)})",
              0x2ecc71 if ok else 0xe74c3c)
    elif ev == "cowrie.command.input":
        alert("Comando ejecutado", f"```{e.get('input')}```\n**IP:** `{ip}`", 0x9b59b6)
