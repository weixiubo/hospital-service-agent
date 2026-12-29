"""浏览器接口。仅用于本地、虚构用户的演示。"""
import json
import os
import re
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from engine import Assistant

ROOT = Path(__file__).parent/"web"
MIME = {"/":"text/html", "/style.css":"text/css", "/app.js":"text/javascript"}


class API(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj, status=200, mime="application/json"):
        data = obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; frame-ancestors 'none'; object-src 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path=="/api/health":
            index=self.server.agent.index
            backend="Chroma" if index.collection is not None else "FAISS" if index.faiss_index is not None else "LSA" if index.lsa else "TF-IDF"
            return self.reply({"status":"ok","index":backend,"mode":"在线 Qwen" if os.getenv("GUIDE_API_KEY") else "Qwen" if self.server.agent.llm else "离线检索"})
        if self.path not in MIME:
            return self.reply({},404)
        path=ROOT/("index.html" if self.path=="/" else self.path[1:])
        self.reply(path.read_bytes(),mime=MIME[self.path])

    def do_POST(self):
        if self.path!="/api/chat":
            return self.reply({},404)
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<=8192 or self.headers.get_content_type()!="application/json":
                raise ValueError()
            payload=json.loads(self.rfile.read(n))
            q=payload["question"].strip()
            sid=payload["session"]
            if not 0<len(q)<=300 or not re.fullmatch(r"[a-zA-Z0-9-]{8,64}",sid):
                raise ValueError()
        except (ValueError,KeyError,AttributeError,TypeError):
            return self.reply({"error":"请提交 1 至 300 字的问题和有效会话标识。"},400)
        self.reply(self.server.agent.answer(q,sid,payload.get("authorized") is True))


if __name__=="__main__":
    server=ThreadingHTTPServer((os.getenv("HOST","127.0.0.1"),int(os.getenv("PORT","8016"))),API)
    server.agent=Assistant()
    print(f"医院智能客服已启动，端口 {server.server_port}",flush=True)
    server.serve_forever()
