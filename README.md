# Honeypot SSH en AWS con Cowrie y alertas en Discord

Honeypot SSH (Cowrie) en el puerto 22 de una EC2, dentro de Docker. El SSH real se mueve al puerto 2222. Un script en Python lee los eventos de Cowrie (`cowrie.json`) y envía a Discord cada conexión, intento de login y comando, con la geolocalización de la IP.

## Arquitectura

- **Puerto 22** → contenedor Cowrie (la trampa), abierto a cualquier IP.
- **Puerto 2222** → OpenSSH real, solo desde tu IP y solo con clave.
- `scripts/discord_alert.py` → servicio de systemd que lee `cowrie-data/logs/cowrie.json` y avisa por webhook.

## Instalación (Ubuntu 24.04)

> Antes de cambiar el puerto, abre el **2222 desde tu IP** en el Security Group y no cierres tu sesión SSH hasta comprobar que puedes entrar por el nuevo puerto.

### 1. Dependencias

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y docker.io docker-compose-v2 python3-venv git
sudo systemctl enable --now docker
```

### 2. Mover SSH al puerto 2222

```bash
sudo tee /etc/ssh/sshd_config.d/10-honeypot.conf > /dev/null <<'CONF'
Port 2222
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
AllowUsers ubuntu
CONF
sudo sshd -t
sudo systemctl daemon-reload
sudo systemctl restart ssh.socket ssh
```

Comprueba desde otra terminal: `ssh -i tu-clave.pem -p 2222 ubuntu@IP_PUBLICA`.

### 3. Cowrie con Docker Compose

```bash
git clone https://github.com/DenizSaliev/aws-cowrie-honeypot-monitor.git
cd aws-cowrie-honeypot-monitor
mkdir -p cowrie-data/logs cowrie-data/downloads
sudo docker compose up -d
ps -eo uid,cmd | grep -i [t]wistd      # la primera columna es el UID de Cowrie
sudo chown -R UID:UID cowrie-data      # sustituye UID por ese número
sudo docker compose restart
```

Después abre el puerto 22 a `0.0.0.0/0` en el Security Group. Tras la primera conexión al puerto 22, `ls cowrie-data/logs` debe mostrar `cowrie.json`.

> El bloque `environment` del `docker-compose.yml` es imprescindible: la imagen de Cowrie envía sus registros a la salida del contenedor y, sin él, no escribe `cowrie.json` en la carpeta compartida, así que no llega ninguna alerta.

### 4. Webhook de Discord

```bash
echo 'DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/XXX/YYY' > ~/.honeypot.env
chmod 600 ~/.honeypot.env
```

### 5. Script de alertas

```bash
cd ~/aws-cowrie-honeypot-monitor
python3 -m venv ~/alert-env
~/alert-env/bin/pip install -r requirements.txt
```

### 6. Servicio systemd

```bash
sudo cp honeypot-alert.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now honeypot-alert
systemctl status honeypot-alert
```

Logs del servicio: `journalctl -u honeypot-alert -f`.

## Prueba

Desde tu PC: `ssh root@IP_PUBLICA` (puerto 22). Si SSH avisa de que la huella ha cambiado, ejecuta `ssh-keygen -R IP_PUBLICA`. Prueba una contraseña (Cowrie rechaza a propósito algunas obvias como `123456`), escribe algunos comandos y mira las alertas en Discord.

## Tecnologías

AWS EC2 · Ubuntu 24.04 · Docker Compose · Cowrie · Python 3 (`requests`) · systemd · Discord Webhooks
