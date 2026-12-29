"""模型侧进程只绑定回环地址。传递公开问题及匿名检索任务，不转发业务表。"""
import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer


class ModelClient:
    def __init__(self, endpoint):
        self.base=endpoint.rstrip("/")
        if self.base not in ("http://127.0.0.1:18816","http://localhost:18816"):
            raise ValueError("模型只允许本机回环地址")

    def request(self, path, value):
        req=urllib.request.Request(self.base+path,json.dumps(value).encode(),
                                   {"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req, timeout=45) as reply:
                return json.load(reply)
        except (OSError,ValueError) as exc:
            raise RuntimeError("模型服务未响应") from exc

    def __call__(self,prompt):
        return self.request("/generate",prompt)

    def search(self,q):
        return self.request("/search",q)


class LocalHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            size=int(self.headers.get("Content-Length","0"))
            if self.headers.get("Content-Type")!="application/json" or not 0<size<65536:
                self.send_error(400)
                return
            x=json.loads(self.rfile.read(size))
            if not isinstance(x,str) or self.path not in ('/generate','/search'):
                self.send_error(400)
                return
            data=self.server.model(x) if self.path=='/generate' else self.server.index.search(x)
            buf=json.dumps(data,ensure_ascii=False).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(buf)))
            self.end_headers()
            self.wfile.write(buf)
        except (ValueError,RuntimeError,KeyError,TypeError):
            self.send_error(503)


if __name__=="__main__":
    from engine import Qwen
    from retrieval import Index
    if not os.getenv("BGE_PATH") or not os.getenv("LLM_PATH"):
        raise SystemExit("需配置 BGE_PATH 与 LLM_PATH")
    server=HTTPServer(("127.0.0.1",18816), LocalHandler)
    server.index=Index()
    server.model=Qwen()
    print("model ready", flush=True)
    server.serve_forever()
