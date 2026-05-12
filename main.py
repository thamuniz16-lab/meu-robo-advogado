import os
import requests
from fastapi import FastAPI, Request, Response
from anthropic import Anthropic

app = FastAPI()

# Configurações lidas das Variáveis de Ambiente do Render
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
WHATSAPP_TOKEN = os.environ.get("WHATSAPP_TOKEN")
PHONE_NUMBER_ID = "1100661626466129" # Seu ID de teste
VERIFY_TOKEN = "advogado123" # O que você digitou no Facebook

# IDs do Agente Claude
AGENT_ID = "agent_01FXYaJSzjRrMGRLvpTcVNzC"
ENV_ID = "env_01VFXk8VRmZxrB2NLCXfvuuo"

client = Anthropic(api_key=ANTHROPIC_API_KEY)

# Validação do Webhook (Aperto de mão com a Meta)
@app.get("/webhook")
async def validate(request: Request):
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and params.get("hub.verify_token") == VERIFY_TOKEN:
        return Response(content=params.get("hub.challenge"))
    return Response(content="Token Inválido", status_code=403)

# Recebimento e Resposta de Mensagens
@app.post("/webhook")
async def handle_whatsapp(request: Request):
    body = await request.json()
    
    try:
        # Extrai dados da mensagem recebida
        entry = body['entry'][0]['changes'][0]['value']
        if 'messages' not in entry:
            return {"status": "ignorado"}
            
        message = entry['messages'][0]
        user_phone = message['from']
        user_text = message['text']['body']

        # 1. Envia para o Agente Claude
        session = client.beta.sessions.create(
            agent={"type": "agent", "id": AGENT_ID},
            environment_id=ENV_ID,
        )

        full_response = ""
        with client.beta.sessions.events.stream(session_id=session.id) as stream:
            client.beta.sessions.events.send(
                session_id=session.id,
                events=[{
                    "type": "user.message",
                    "content": [{"type": "text", "text": user_text}],
                }],
            )
            for event in stream:
                if event.type == "agent.message":
                    for block in event.content:
                        full_response += block.text
                elif event.type == "session.status_idle":
                    break

        # 2. Envia Resposta de volta para o WhatsApp
        whatsapp_url = f"https://graph.facebook.com/v20.0/{PHONE_NUMBER_ID}/messages"
        headers = {
            "Authorization": f"Bearer {WHATSAPP_TOKEN}",
            "Content-Type": "application/json"
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": user_phone,
            "type": "text",
            "text": {"body": full_response}
        }
        
        requests.post(whatsapp_url, json=payload, headers=headers)
        return {"status": "sucesso"}

    except Exception as e:
        print(f"Erro no processamento: {e}")
        return {"status": "erro"}, 500
