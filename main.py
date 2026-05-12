import os
from fastapi import FastAPI, Request, Response
from anthropic import Anthropic

app = FastAPI()

# Configurações (O Render vai ler isso das "Environment Variables")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
VERIFY_TOKEN = "advogado123" # Você vai usar essa mesma senha no painel do Facebook
AGENT_ID = "agent_01FXYaJSzjRrMGRLvpTcVNzC"
ENV_ID = "env_01VFXk8VRmZxrB2NLCXfvuuo"

client = Anthropic(api_key=ANTHROPIC_API_KEY)

# 1. ESSE PONTO É PARA O FACEBOOK VALIDAR SEU SITE
@app.get("/webhook")
async def validate_facebook(request: Request):
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and params.get("hub.verify_token") == VERIFY_TOKEN:
        return Response(content=params.get("hub.challenge"))
    return "Token de validação incorreto", 403

# 2. ESSE PONTO RECEBE AS MENSAGENS DO WHATSAPP
@app.post("/webhook")
async def receive_whatsapp_message(request: Request):
    body = await request.json()
    
    # Tenta extrair a mensagem do usuário (estrutura padrão da Meta)
    try:
        messages = body['entry'][0]['changes'][0]['value'].get('messages')
        if not messages:
            return {"status": "ignorado"}
        
        user_phone = messages[0]['from']
        user_text = messages[0]['text']['body']
        
        # PERGUNTA AO CLAUDE (Seu agente jurídico)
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

        # AQUI VOCÊ ADICIONARIA A FUNÇÃO PARA ENVIAR DE VOLTA AO WHATSAPP
        print(f"Resposta para {user_phone}: {full_response}")
        
        return {"status": "sucesso"}

    except Exception as e:
        print(f"Erro ao processar: {e}")
        return {"status": "erro"}, 500
