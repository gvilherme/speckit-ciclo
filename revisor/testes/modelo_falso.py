"""Modelo de mentira (API compatível com OpenAI) para exercitar o Copilot CLI real
sem conta: ele só pede uma lista fixa de ferramentas e anota o que o CLI respondeu.
Não testa o julgamento do agente.

Uso: modelo_falso.py porta roteiro.json log.jsonl
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORTA, ROTEIRO, LOG = int(sys.argv[1]), json.load(open(sys.argv[2])), sys.argv[3]


class Modelo(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        pedido = json.loads(self.rfile.read(int(self.headers["content-length"])))
        msgs = pedido.get("messages", [])
        ferramentas = [t["function"]["name"] for t in pedido.get("tools", [])]
        texto = json.dumps(msgs, ensure_ascii=False)
        quem = "revisor" if "Seu trabalho é tentar provar" in texto else "principal"
        feitas = sum(1 for m in msgs if m["role"] == "tool")
        with open(LOG, "a") as f:
            f.write(json.dumps({"quem": quem, "ferramentas": ferramentas,
                                "respostas": [m["content"] for m in msgs if m["role"] == "tool"]},
                               ensure_ascii=False) + "\n")
        passos = ROTEIRO.get(quem, [])
        if ferramentas and feitas < len(passos):
            nome, args = passos[feitas]
            delta = {"role": "assistant", "tool_calls": [{
                "index": 0, "id": f"{quem}-{feitas}", "type": "function",
                "function": {"name": nome, "arguments": json.dumps(args)}}]}
            fim = "tool_calls"
        else:
            delta, fim = {"role": "assistant", "content": "fim do roteiro"}, "stop"
        base = {"id": "x", "model": "falso", "created": 0}
        uso = {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}
        self.send_response(200)
        if pedido.get("stream"):
            self.send_header("content-type", "text/event-stream")
            self.end_headers()
            for escolha in ({"index": 0, "delta": delta, "finish_reason": None},
                            {"index": 0, "delta": {}, "finish_reason": fim}):
                pedaco = {**base, "object": "chat.completion.chunk", "choices": [escolha]}
                self.wfile.write(f"data: {json.dumps(pedaco)}\n\n".encode())
            self.wfile.write(f"data: {json.dumps({**base, 'object': 'chat.completion.chunk', 'choices': [], 'usage': uso})}\n\ndata: [DONE]\n\n".encode())
        else:
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({**base, "object": "chat.completion", "usage": uso,
                "choices": [{"index": 0, "message": delta, "finish_reason": fim}]}).encode())


ThreadingHTTPServer(("127.0.0.1", PORTA), Modelo).serve_forever()
