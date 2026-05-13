#!/usr/bin/env python3
"""
Envia um relatório HTML já gerado por e-mail via Gmail API.

Uso:
  python3 send_report.py                          # envia o relatório mais recente
  python3 send_report.py reports/training_report_2026-03-31.html
"""

import base64
import json
import os
import random
import sys
from datetime import datetime
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from urllib.request import Request, urlopen

BASE_DIR    = Path(__file__).parent
ENV_FILE    = BASE_DIR / '.env'
OUTPUT_DIR  = BASE_DIR / 'reports'
CREDS_FILE  = BASE_DIR / 'gmail_credentials.json'
TOKEN_FILE  = BASE_DIR / 'gmail_token.json'
GMAIL_SCOPES = ['https://www.googleapis.com/auth/gmail.send']

GIPHY_TAGS = ['workout funny', 'gym fail', 'gym motivation', 'fitness humor']


def load_env():
    if not ENV_FILE.exists():
        print(f'Erro: arquivo {ENV_FILE} não encontrado.')
        sys.exit(1)
    with open(ENV_FILE) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"\''))


def fetch_random_gif():
    api_key = os.environ.get('GIPHY_API_KEY', '').strip()
    if not api_key:
        return None
    tag = random.choice(GIPHY_TAGS)
    url = f'https://api.giphy.com/v1/gifs/random?api_key={api_key}&tag={tag.replace(" ", "+")}&rating=g'
    try:
        req = Request(url)
        with urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
        return data['data']['images']['original']['url']
    except Exception:
        return None


def get_gmail_credentials():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    creds = None

    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), GMAIL_SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CREDS_FILE.exists():
                print(f'Arquivo {CREDS_FILE.name} não encontrado.')
                print('Siga as instruções em GMAIL_SETUP.md.')
                sys.exit(1)
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDS_FILE), GMAIL_SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())

    return creds


def send_report(report_path: Path):
    email_to = os.environ.get('EMAIL_TO', '').strip()

    if not email_to or email_to == 'email-do-trainer@gmail.com':
        print('Erro: configure EMAIL_TO no arquivo .env')
        sys.exit(1)

    print('Autenticando no Gmail...')
    creds = get_gmail_credentials()

    from googleapiclient.discovery import build

    week_str = datetime.now().strftime('%d/%m/%Y')

    msg            = MIMEMultipart('mixed')
    msg['To']      = email_to
    msg['Subject'] = f'Relatório de Treino — Semana de {week_str}'

    plain = f"""\
Olá!

Segue em anexo o relatório de treino da semana ({week_str}).

Abra o arquivo .html em qualquer navegador para ver os gráficos interativos.
Funciona no celular e no computador, sem precisar de internet.

---
Gerado automaticamente via Hevy API
"""

    gif_url = fetch_random_gif()
    gif_html = f'<br><img src="{gif_url}" alt="gif" style="max-width:400px;border-radius:8px;">' if gif_url else ''

    html = f"""\
<html><body style="font-family:sans-serif;color:#333">
<p>Olá!</p>
<p>Segue em anexo o relatório de treino da semana ({week_str}).</p>
<p>Abra o arquivo <code>.html</code> em qualquer navegador para ver os gráficos interativos.<br>
Funciona no celular e no computador, sem precisar de internet.</p>
{gif_html}
<hr><small>Gerado automaticamente via Hevy API</small>
</body></html>
"""

    alt = MIMEMultipart('alternative')
    alt.attach(MIMEText(plain, 'plain', 'utf-8'))
    alt.attach(MIMEText(html, 'html', 'utf-8'))
    msg.attach(alt)

    with open(report_path, 'rb') as f:
        part = MIMEBase('application', 'octet-stream')
        part.set_payload(f.read())
    encoders.encode_base64(part)
    part.add_header('Content-Disposition', f'attachment; filename="{report_path.name}"')
    msg.attach(part)

    raw     = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    service = build('gmail', 'v1', credentials=creds)

    try:
        service.users().messages().send(userId='me', body={'raw': raw}).execute()
        print(f'✓ E-mail enviado para {email_to}')
        print(f'  Relatório: {report_path.name}')
    except Exception as e:
        print(f'Erro ao enviar: {e}')
        sys.exit(1)


def main():
    load_env()

    if len(sys.argv) > 1:
        report_path = Path(sys.argv[1])
    else:
        reports = sorted(OUTPUT_DIR.glob('training_report_*.html'))
        if not reports:
            print(f'Nenhum relatório encontrado em {OUTPUT_DIR}/')
            sys.exit(1)
        report_path = reports[-1]
        print(f'Usando relatório mais recente: {report_path.name}')

    if not report_path.exists():
        print(f'Arquivo não encontrado: {report_path}')
        sys.exit(1)

    send_report(report_path)


if __name__ == '__main__':
    main()
