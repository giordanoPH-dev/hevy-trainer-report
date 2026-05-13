# Hevy Trainer Report

Gera relatórios HTML semanais de treino a partir da API do [Hevy](https://hevy.com) e envia por e-mail via Gmail API (OAuth2).

## Como usar

1. Copie `.env.example` para `.env` e preencha as chaves:
   ```
   HEVY_API_KEY=sua_chave_aqui
   EMAIL_TO=email_do_trainer@gmail.com
   GIPHY_API_KEY=sua_chave_giphy
   ```

2. Na primeira execução, autorize o Gmail no browser:
   ```bash
   python generate_report.py
   ```
   O token fica salvo em `gmail_token.json` para as próximas execuções.

3. Para apenas enviar um relatório já gerado:
   ```bash
   python send_report.py reports/training_report_YYYY-MM-DD.html
   ```

## Configuração do Gmail

Veja `GMAIL_SETUP.md` para o passo a passo de criação do projeto no Google Cloud Console.

## Dependências

```bash
pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client requests python-dotenv
```
