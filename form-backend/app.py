#!/usr/bin/env python3
"""Backend do formulário de demonstração da Druzzo.

Recebe POST /api/contato (JSON) e envia o pedido por e-mail via SMTP
(Poste.io), sem dependências externas — só a biblioteca padrão do Python.

Variáveis de ambiente:
  SMTP_HOST      host do servidor SMTP (padrão: mailserver)
  SMTP_PORT      porta SMTP (padrão: 587)
  SMTP_STARTTLS  "true" para STARTTLS (padrão: true)
  SMTP_USER      usuário SMTP (caixa que autentica)
  SMTP_PASSWORD  senha da caixa (preencher no Portainer, nunca no código)
  MAIL_FROM      remetente (padrão: SMTP_USER)
  MAIL_TO        caixa que recebe os pedidos (padrão: SMTP_USER)
  PORT           porta HTTP do serviço (padrão: 8080)
"""

import json
import os
import re
import smtplib
import ssl
import threading
import time
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SMTP_HOST = os.environ.get("SMTP_HOST", "mailserver")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_STARTTLS = os.environ.get("SMTP_STARTTLS", "true").lower() == "true"
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")
MAIL_FROM = os.environ.get("MAIL_FROM", "") or SMTP_USER
MAIL_TO = os.environ.get("MAIL_TO", "") or SMTP_USER
PORT = int(os.environ.get("PORT", "8080"))

MAX_BODY = 32 * 1024
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Limite simples por IP: 5 envios a cada 10 minutos.
RATE_LIMIT = 5
RATE_WINDOW = 600
_hits = {}
_hits_lock = threading.Lock()


def rate_limited(ip):
    now = time.time()
    with _hits_lock:
        recent = [t for t in _hits.get(ip, []) if now - t < RATE_WINDOW]
        if len(recent) >= RATE_LIMIT:
            _hits[ip] = recent
            return True
        recent.append(now)
        _hits[ip] = recent
        return False


def clean(value, limit):
    if not isinstance(value, str):
        return ""
    return value.strip()[:limit]


def wa_link(whatsapp):
    digits = re.sub(r"\D", "", whatsapp)
    if len(digits) in (10, 11):
        digits = "55" + digits
    return f"https://wa.me/{digits}" if digits else ""


def send_email(data):
    agora = datetime.now(timezone(timedelta(hours=-3))).strftime("%d/%m/%Y às %H:%M")
    msg = EmailMessage()
    msg["From"] = MAIL_FROM
    msg["To"] = MAIL_TO
    msg["Reply-To"] = data["email"]
    msg["Subject"] = f"Novo pedido de demonstração — {data['empresa']}"
    msg.set_content(
        "Novo pedido de demonstração pelo site druzzo.com.br\n"
        f"Recebido em {agora} (horário de Brasília)\n\n"
        f"Nome: {data['nome']}\n"
        f"Empresa: {data['empresa']}\n"
        f"E-mail corporativo: {data['email']}\n"
        f"WhatsApp: {data['whatsapp']} ({wa_link(data['whatsapp'])})\n"
        f"Canal principal: {data['canal'] or 'Não informado'}\n\n"
        "Como podemos ajudar:\n"
        f"{data['mensagem'] or '(sem mensagem)'}\n\n"
        "Consentimento LGPD: autorizado no formulário do site.\n"
        "Responda este e-mail para falar direto com o cliente."
    )
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20) as smtp:
        smtp.ehlo()
        if SMTP_STARTTLS:
            # Rede interna do Swarm: o certificado do Poste.io pode ser
            # autoassinado, por isso não verificamos a cadeia aqui.
            smtp.starttls(context=ssl._create_unverified_context())
            smtp.ehlo()
        if SMTP_USER and SMTP_PASSWORD:
            smtp.login(SMTP_USER, SMTP_PASSWORD)
        smtp.send_message(msg)


class Handler(BaseHTTPRequestHandler):
    server_version = "DruzzoForm/1.0"

    def log_message(self, fmt, *args):
        print(f"{self.client_address[0]} - {fmt % args}", flush=True)

    def reply(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.reply(404, {"ok": False, "erro": "Não encontrado."})

    def do_POST(self):
        if self.path != "/api/contato":
            self.reply(404, {"ok": False, "erro": "Não encontrado."})
            return

        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            self.reply(400, {"ok": False, "erro": "Dados inválidos."})
            return

        try:
            raw = json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self.reply(400, {"ok": False, "erro": "Dados inválidos."})
            return

        # Honeypot: campo oculto que só robô preenche. Finge sucesso.
        if clean(raw.get("website"), 200):
            self.reply(200, {"ok": True})
            return

        data = {
            "nome": clean(raw.get("nome"), 120),
            "empresa": clean(raw.get("empresa"), 120),
            "email": clean(raw.get("email"), 160),
            "whatsapp": clean(raw.get("whatsapp"), 30),
            "canal": clean(raw.get("canal"), 60),
            "mensagem": clean(raw.get("mensagem"), 2000),
        }

        if not data["nome"] or not data["empresa"] or not EMAIL_RE.match(data["email"]):
            self.reply(422, {"ok": False, "erro": "Confira nome, empresa e e-mail e tente de novo."})
            return
        if not 10 <= len(re.sub(r"\D", "", data["whatsapp"])) <= 13:
            self.reply(422, {"ok": False, "erro": "Confira o número de WhatsApp com DDD e tente de novo."})
            return
        if raw.get("consentimento") is not True:
            self.reply(422, {"ok": False, "erro": "É preciso autorizar o tratamento dos dados para enviar."})
            return

        forwarded = self.headers.get("X-Forwarded-For", "")
        ip = forwarded.split(",")[0].strip() or self.client_address[0]
        if rate_limited(ip):
            self.reply(429, {"ok": False, "erro": "Muitas tentativas seguidas. Aguarde alguns minutos e tente de novo."})
            return

        try:
            send_email(data)
        except Exception as exc:  # SMTP fora do ar, senha errada etc.
            print(f"ERRO ao enviar e-mail: {exc!r}", flush=True)
            self.reply(502, {"ok": False, "erro": "Não conseguimos enviar agora. Tente de novo em instantes ou fale conosco pelo WhatsApp."})
            return

        print(f"Pedido de demonstração enviado: {data['empresa']} <{data['email']}>", flush=True)
        self.reply(200, {"ok": True})


if __name__ == "__main__":
    print(f"Druzzo form backend ouvindo na porta {PORT} (SMTP {SMTP_HOST}:{SMTP_PORT} -> {MAIL_TO})", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
