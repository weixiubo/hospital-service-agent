# 就医前台 · 医院智能客服 Agent

第 16 题开题原型。覆盖北京协和医院东单院区的部分办事查询。资料为官网公开信息的自写摘要，号源、卡片、报告全部虚构。仅作教学演示，非院方系统，无真实预约及诊疗能力。

![复查查询与工具过程](evidence/query.jpg)

## 快速试用

本机安装 Docker Engine、Compose v2，首次构建需能取得 python:3.12-alpine 镜像。

```sh
docker compose up -d
docker compose ps
```

打开 http://127.0.0.1:8016/ ，点击第一个复查问题，展开“查看本次查询过程”。点击报告查询，在本人演示授权前后各试一次。切换授权会新建会话。结束时执行 `docker compose down`。加 `-v` 会同时清空本项目演示数据卷。

默认容器运行轻量离线模式。也可使用 Python 3.12 直接运行 `python server.py`。不加载模型时使用关键词路由、字符 TF-IDF 和带来源的资料摘录。演示授权仅为课堂模拟，不可用作真实身份认证。

## 模型模式与复现

实测环境为 Python 3.12、PyTorch 2.6、Transformers 5.3、ChromaDB 1.3.7。使用已准备好的本地模型，不需要付费 API。该模式在独立 Python 环境中运行，默认轻量镜像未包含权重或模型依赖。不要把权重或密钥提交到仓库。

```sh
python -m pip install -r requirements-model.txt
export BGE_PATH=/path/to/BAAI/bge-small-zh
export LLM_PATH=/path/to/Qwen3.5-4B
python demo.py
python server.py
```

请将路径改为已有模型目录。启动前关闭占用同一端口的服务。更换编码器须改用新的 STATE_DIR。只设 BGE_PATH 时使用混合检索，不会启用生成模型。系统提示词及工具声明在 engine.py。Qwen 输出工具列表，程序按白名单执行，模型从命中文段选择原句，出处及号源由程序合并。不能核验的摘录退回首条通过门槛的资料。

## 文件和验证

- server.py 和 web/ 提供 HTTP 接口及患者页面，engine.py 负责意图、安全校验与最近三轮的科室、日期记忆。
- retrieval.py 负责检索，data/ 登记来源，services.py 提供导航、科室、号源、就诊卡和报告五项服务。
- `python -m unittest discover -s tests -v` 运行独立的离线测试。另可执行 `python demo.py` 输出 8 条演示记录。
- evidence/qwen.jsonl 保存模型模式开题记录，按 trace.id 定位。state/ 下的 SQLite、向量库与本地轨迹不进入 Git。示例会话不接收真实个人信息。
- 端口占用时修改 Compose 的宿主端口。结果不足时查看引用和检索分数；未标明的电梯号不推断。若模型加载失败，请核对模型目录及 GPU 内存，或取消两个模型环境变量切回离线模式。

当前 5 个公开页面、15 个事实条目仅验证开题链路。后续将扩充到同院至少 30 篇公开资料，完成 100 条 FAQ、独立评测及模型服务容器联调。
