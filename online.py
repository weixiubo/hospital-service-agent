"""可选 OpenRouter 推理。调用者显式传入专用环境变量，默认不产生网络请求。"""
import json
import os
import urllib.request

MODEL="qwen/qwen4-35b-a3b"


class Online:
    def __init__(self):
        self.key=os.environ["GUIDE_API_KEY"]
        self.usage=[]

    def __call__(self,task):
        from engine import SYSTEM
        if len(task.encode("utf8"))>5000:
            raise ValueError("请求过长")
        payload=dict(model=MODEL,messages=[{"role":"system","content":SYSTEM},
                    {"role":"user","content":task}],temperature=0,max_tokens=250,
                    reasoning={"enabled":False},response_format={"type":"json_object"},
                    provider={"max_price":{"prompt":0.05,"completion":0.30,"request":0}})
        req=urllib.request.Request("https://openrouter.ai/api/v1/chat/completions",
            json.dumps(payload).encode(),{"Authorization":"Bearer "+self.key,"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req,timeout=18) as f:
                result=json.load(f)
            usage=result.get("usage") or {}
            self.usage.append({k:usage.get(k) for k in ("prompt_tokens","completion_tokens","cost")})
            message=result["choices"][0]["message"]["content"]
            value=json.loads(message)
            if not isinstance(value,dict):
                raise ValueError("模型返回格式错误")
            return value
        except (OSError,IndexError,KeyError,TypeError,ValueError) as exc:
            raise RuntimeError("模型请求失败") from exc
