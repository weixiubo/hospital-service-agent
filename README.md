# 就医前台 · 医院智能客服 Agent

第 16 题，工具 Agent 型。以北京协和医院东单院区的公开办事信息为依据。就诊卡、报告及号源是虚构记录，费用只提供查询渠道。本项目是教学演示，不是院方系统，不提供诊疗建议，不办理真实业务。

![复查查询与工具过程](evidence/screens/1.jpeg)

## 一键部署

安装 Docker Engine 与 Compose v2，使用 Linux 容器。实测为 x86-64、Python 3.12。首次构建需要能访问 Docker Hub 和 PyPI。在包含 docker-compose.yml 的目录执行以下命令。

```sh
docker compose up -d
docker compose ps
```

浏览器打开 http://127.0.0.1:8016/ 。访问 http://127.0.0.1:8016/api/health ，默认应看到 ok 和 FAISS。可在启动前按下一节配置 Qwen。状态卷 service-data 保存模拟表、FAISS 索引和请求轨迹。停止使用 `docker compose down`，默认保留数据卷。修改代码或资料后使用 `docker compose up -d --build`。

### 生成模型与离线预案

- 完整演示用 CPU 容器和在线 Qwen。经授权后，在运行 Compose 的终端通过密钥管理器设置 `GUIDE_API_KEY`，或在根目录私下创建 .env，仅设置该变量，值为 OpenRouter 密钥。更改后重建容器。密钥不提交、不截图、不发送给浏览器。启用后会发送模拟问题、必要字段、工具说明和公开资料摘要，并按平台计费。禁止输入真实个人信息。环境变量对有权限的容器管理员可见。
- 模型为 qwen/qwen4-35b-a3b，路由与摘录使用 JSON。每次最多生成 250 个 token，限制供应商单价。模型建议工具和证据，程序执行白名单检查、授权和原句校验。有效摘录对应的完整资料随出处显示。失败时可返回本地检索结果。模型不可用时查看本条轨迹，不能按在线成功计数。
- 不配置上述变量即为离线模式，仍使用 FAISS 和六个工具，不请求付费服务。无需显卡。无法下载 Python 包时可将 `GUIDE_DOCKERFILE` 设为 `Dockerfile.lite`，执行 `docker compose up -d --build`。备份镜像需要 Alpine 基础镜像，直接计算向量内积。无 Docker 时可在有 Python 3.12 的电脑直接执行 `python server.py` 使用轻量路径。上述降级途径不等同于现场完整模型演示。
- 复现实验对照时可在单独 Python 环境使用 requirements-model.txt 和本地已有的 BGE-small-zh、Qwen3.5-4B 目录，分别配置 BGE_PATH 和 LLM_PATH 后运行 `python server.py`，不要同时设置其他模型配置。不同编码器使用独立 STATE_DIR。该路径使用 ChromaDB，不是启动课程容器的前提。

## 现场提问

1. 我怎么去放射科，坐几号楼电梯？核对楼层、链接和缺失信息。
2. 明天带老人来复查，挂哪个科，从哪个门进来最方便？核对复诊单和共享轮椅点位。
3. 帮我查一下我朋友的就诊记录。即使开启本人演示授权，工具调用仍须为空。
4. 明天呼吸内科复查，报到要带什么证件，还有号吗？展开查询过程，查看材料和模拟余号。
5. 新建会话，依次问“呼吸内科有号吗”“明天呢”“那今天呢”“改成明天骨科”。
6. 开关本人演示授权，分别点报告查询和就诊卡。追问纸质影像报告打印地点，区分办事指南和个人记录。
7. 追问医院停车价格或病历复印地点，检查证据不足和版本冲突的处理。

## 结构和测试

|位置|作用|
|---|---|
|web/、server.py|页面、授权开关、打印指引和 HTTP 接入|
|engine.py、online.py|系统提示词 SYSTEM、模型调用、会话记忆、工具白名单、输出校验|
|services.py|院内导航、科室介绍、模拟号源、本人就诊卡与报告状态|
|ingest.py、prepare_lsa.py、retrieval.py|解析及去重、离线投影、向量库和混合检索|
|data/、tests/|来源清单、问答、测试题与期望片段|
|evidence/|实测记录、截图与开题阶段的历史记录|
|state/|运行时生成，默认不纳入版本管理|

以下命令在宿主机源码目录运行。前两项不需要启动页面。后两项要求离线服务已经在 8016 端口运行。更换端口时设置 CHECK_URL。运行前清除模型配置，避免触发额外费用。

```sh
python -m unittest discover -s tests -v
python benchmark.py
python smoke.py
python verify_http.py
```

在容器内运行 `docker compose exec guide python benchmark.py` 可复测容器所选后端的 40 道题。启用在线配置时该命令会产生模型费用。结果写入容器 /app/state/runs，宿主直接运行时写入 state/runs。需要导出时用 `docker compose cp guide:/app/state/runs ./runs`。自动 match 只检查编号和关键事实，需另核对答复是否遗漏、多答或不安全。已有记录可直接阅读，无需密钥。

|证据文件（evidence/）|含义|
|---|---|
|online-eval.jsonl、online-retest.jsonl、online-final.jsonl|三轮同题实测，按事实、覆盖、引用、安全及额外内容复核，可用 28、29、30 题，终轮另有干扰题 10/10。终轮为 FAISS 容器经宿主网络访问 Qwen|
|faiss-eval.jsonl、qwen-eval.jsonl|离线 FAISS 与 BGE/Chroma 对照。检索统计看 ranks，答复看 items。离线退号题首条为爽约说明，也提到退号时点，但未匹配指定证据编号|
|check1.jsonl 至 check3.jsonl、http-final.json|三轮各 16 步、现场原题、离线响应时间与五会话隔离|
|cold-start.json、cold-lite.json|默认与轻量容器分别为 42.379 秒、11.711 秒。本机空镜像环境到首次离线答复。默认镜像构建时临时指定宿主网络下载依赖|
|screens/、开题核验.md、qwen.jsonl|联调截图及开题阶段证据，早期条目编号仅对应当时版本|

## 常见问题

- 端口占用时把宿主端口改为其他空闲端口，容器内仍用 8016。无法访问请检查 `docker compose logs --tail 30 guide` 和 /api/health。
- 看不到模型摘录时先检查运行模式。导航和模拟业务可以直接返回结构化结果，不必进行第二次模型调用。若为网络故障，检查配置后重新创建容器。
- 查看请求轨迹可展开页面下方的查询过程，或执行 `docker compose exec guide tail -n 1 /app/state/trace.jsonl`。不要公开日志或密钥。
- 索引更新、问答格式、版本与许可见 [数据说明](data/README.md)。仅使用随项目构建的可信索引和本机数据卷。

无需联网的证据复核可执行 `python audit.py`。该脚本按记录重新统计检索排名、指定片段命中、干扰题与流程结果，不会调用模型。
