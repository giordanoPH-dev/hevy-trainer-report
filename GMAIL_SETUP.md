# Configuração Gmail API (uma única vez)

## 1. Criar projeto no Google Cloud Console

1. Acesse https://console.cloud.google.com
2. Clique em "Novo projeto" → dê um nome (ex: "hevy-report") → Criar
3. No menu lateral: **APIs e serviços → Biblioteca**
4. Pesquise "Gmail API" → clique → **Ativar**

## 2. Criar credenciais OAuth2

1. Menu lateral: **APIs e serviços → Credenciais**
2. Clique em **+ Criar credenciais → ID do cliente OAuth**
3. Tipo: **App para computador**
4. Nome: "hevy-report" → Criar
5. Clique em **Baixar JSON**
6. Salve o arquivo como:
   `/home/giordanohoracio/Personal_Development/gmail_credentials.json`

## 3. Configurar tela de consentimento (se pedido)

1. Menu lateral: **Tela de consentimento OAuth**
2. Tipo: **Externo** → Criar
3. Preencha só o nome do app (ex: "Hevy Report") e seu e-mail
4. Clique em Salvar em todas as telas
5. Em **Usuários de teste**, adicione seu próprio e-mail

## 4. Adicionar e-mail do trainer no .env

Edite o arquivo `.env`:
```
EMAIL_TO=email-do-trainer@gmail.com
```

## 5. Autorizar (abre o Chrome uma única vez)

```bash
python3 ~/Personal_Development/generate_report.py
```

O Chrome vai abrir pedindo permissão → clique em **Permitir**.
O token fica salvo em `gmail_token.json` — não precisa fazer isso de novo.

## Pronto!

A partir de agora o script envia automaticamente sem nenhuma interação.
