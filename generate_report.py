#!/usr/bin/env python3
"""
Gera um relatório HTML de treino com dados da Hevy embutidos
e envia por e-mail via Gmail API (OAuth2 — usa a sessão do Chrome).

Configuração no .env:
  HEVY_API_KEY  — chave da API Hevy
  EMAIL_TO      — e-mail do trainer (destinatário)

Na primeira execução abre o Chrome para autorização (uma única vez).
O token fica salvo em gmail_token.json para todas as execuções seguintes.
"""

import base64
import json
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from email import encoders
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

GIPHY_TAGS = ['workout funny', 'gym fail', 'gym motivation', 'fitness humor']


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

BASE_DIR      = Path(__file__).parent
ENV_FILE      = BASE_DIR / '.env'
TEMPLATE      = BASE_DIR / 'trainer_dashboard.html'
OUTPUT_DIR    = BASE_DIR / 'reports'
CREDS_FILE    = BASE_DIR / 'gmail_credentials.json'
TOKEN_FILE    = BASE_DIR / 'gmail_token.json'
API_BASE      = 'https://api.hevyapp.com'
TRAINER_START = datetime(2026, 3, 1, tzinfo=timezone.utc)
GMAIL_SCOPES  = ['https://www.googleapis.com/auth/gmail.send']

# ── helpers ────────────────────────────────────────────────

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

def api_get(path, key):
    req = Request(f'{API_BASE}{path}', headers={'api-key': key})
    try:
        with urlopen(req, timeout=15) as r:
            return json.loads(r.read())
    except HTTPError as e:
        print(f'\nErro HTTP {e.code} em {path}')
        sys.exit(1)
    except URLError as e:
        print(f'\nErro de conexão: {e.reason}')
        sys.exit(1)

def week_key(dt):
    monday = dt - timedelta(days=dt.isoweekday() - 1)
    return monday.strftime('%Y-%m-%d')

def parse_dt(iso_str):
    iso_str = iso_str.rstrip('Z')
    try:
        dt = datetime.fromisoformat(iso_str)
    except ValueError:
        dt = datetime.strptime(iso_str, '%Y-%m-%dT%H:%M:%S')
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt

# ── fetch ──────────────────────────────────────────────────

def fetch_all_workouts(key):
    count = api_get('/v1/workouts/count', key)['workout_count']
    pages = max(1, (count + 9) // 10)
    workouts = []
    for page in range(1, pages + 1):
        data = api_get(f'/v1/workouts?page={page}&pageSize=10', key)
        workouts.extend(data['workouts'])
        print(f'  Treinos: {len(workouts)}/{count}', end='\r', flush=True)
    print()
    return workouts

def fetch_templates(key):
    first = api_get('/v1/exercise_templates?page=1&pageSize=100', key)
    templates = list(first['exercise_templates'])
    for page in range(2, first['page_count'] + 1):
        data = api_get(f'/v1/exercise_templates?page={page}&pageSize=100', key)
        templates.extend(data['exercise_templates'])
    return {t['id']: t for t in templates}

# ── process ────────────────────────────────────────────────

def process_workouts(workouts, templates):
    result = []
    for w in workouts:
        dt  = parse_dt(w['start_time'])
        vol = 0
        exs = []

        for ex in w.get('exercises', []):
            tmpl   = templates.get(ex.get('exercise_template_id'), {})
            ex_vol = 0
            max_w  = 0
            has_w  = False

            for s in ex.get('sets', []):
                if s.get('type') == 'warmup':
                    continue
                wt = s.get('weight_kg') or 0
                rp = s.get('reps') or 0
                if wt > 0:
                    has_w = True
                ex_vol += wt * rp
                if wt > max_w:
                    max_w = wt

            vol += ex_vol
            exs.append({
                'title':  ex.get('title', ''),
                'tid':    ex.get('exercise_template_id'),
                'volume': ex_vol,
                'maxW':   max_w,
                'hasW':   has_w,
                'muscle': tmpl.get('primary_muscle_group', 'other'),
                'sets':   len(ex.get('sets', [])),
            })

        result.append({
            'id':      w['id'],
            'title':   w.get('title', ''),
            'date':    dt.isoformat(),
            'week':    week_key(dt),
            'vol':     vol,
            'exs':     exs,
            'trainer': dt >= TRAINER_START,
        })

    result.sort(key=lambda x: x['date'])
    return result

# ── generate html ──────────────────────────────────────────

def generate_html(processed_data, user_name):
    if not TEMPLATE.exists():
        print(f'Erro: template não encontrado em {TEMPLATE}')
        sys.exit(1)

    export_date = datetime.now().strftime('%d/%m/%Y')

    safe_data = json.dumps(processed_data).replace('</script>', r'<\/script>')
    injection = '\n'.join([
        '<script id="__embed__">',
        'window.__EMBEDDED__=true;',
        f'window.__EXPORT_USER__={json.dumps(user_name)};',
        f'window.__EXPORT_DATE__={json.dumps(export_date)};',
        f'window.__EXPORT_DATA__={safe_data};',
        '</script>',
    ])

    html = TEMPLATE.read_text(encoding='utf-8')
    return html.replace('<head>', '<head>\n' + injection, 1)

# ── gmail api ──────────────────────────────────────────────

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
                return None
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDS_FILE), GMAIL_SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())

    return creds


def send_email(report_path, user_name, workout_count):
    email_to = os.environ.get('EMAIL_TO', '').strip()

    if not email_to or email_to == 'email-do-trainer@gmail.com':
        print('  EMAIL_TO não configurado no .env — pulando envio.')
        return

    if not CREDS_FILE.exists():
        print(f'  Arquivo {CREDS_FILE.name} não encontrado.')
        print('  Siga as instruções em GMAIL_SETUP.md para configurar o envio.')
        return

    print('  Autenticando no Gmail...')
    creds = get_gmail_credentials()
    if not creds:
        print('  Falha na autenticação Gmail.')
        return

    from googleapiclient.discovery import build

    week_str = datetime.now().strftime('%d/%m/%Y')

    msg            = MIMEMultipart('mixed')
    msg['To']      = email_to
    msg['Subject'] = f'Relatório de Treino — Semana de {week_str}'

    plain = f"""\
Olá!

Segue em anexo o relatório de treino da semana ({week_str}).

Resumo rápido:
  • Treinos registrados (total): {workout_count}
  • Atleta: {user_name}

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
<p><b>Resumo rápido:</b><br>
• Treinos registrados (total): {workout_count}<br>
• Atleta: {user_name}</p>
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
        print(f'  ✓ E-mail enviado para {email_to}')
    except Exception as e:
        print(f'  Erro ao enviar: {e}')

# ── main ───────────────────────────────────────────────────

def main():
    load_env()

    key = os.environ.get('HEVY_API_KEY', '').strip()
    if not key or key == 'cole-sua-api-key-aqui':
        print('Erro: adicione sua HEVY_API_KEY no arquivo .env')
        sys.exit(1)

    print('Buscando dados do usuário...')
    user      = api_get('/v1/user/info', key)
    user_name = user.get('data', {}).get('name', '')

    print('Buscando treinos...')
    workouts  = fetch_all_workouts(key)

    print('Buscando exercícios...')
    templates = fetch_templates(key)

    print('Processando dados...')
    processed = process_workouts(workouts, templates)

    print('Gerando HTML...')
    html      = generate_html(processed, user_name)

    OUTPUT_DIR.mkdir(exist_ok=True)
    filename  = f'training_report_{datetime.now().strftime("%Y-%m-%d")}.html'
    out_path  = OUTPUT_DIR / filename
    out_path.write_text(html, encoding='utf-8')

    print(f'✓ Relatório salvo: {out_path}')
    print(f'  Treinos: {len(processed)} | Atleta: {user_name}')

    print('Enviando e-mail...')
    send_email(out_path, user_name, len(processed))

if __name__ == '__main__':
    main()
