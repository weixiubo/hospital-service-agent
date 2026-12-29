# 就医前台 · 医院智能客服 Agent

第 16 题，工具 Agent 型。以北京协和医院东单院区的公开办事信息为依据。就诊卡、报告及号源是虚构记录，费用只提供查询渠道。本项目是教学演示，不是院方系统，不提供诊疗建议，不办理真实业务。

![复查查询与工具过程](evidence/screens/1.jpeg)

## 一键部署

安装 Docker Engine 与 Compose v2，使用 Linux 容器。实测为 x86-64、Python 3.12。首次构建需要能访问 Docker Hub 和可用的 Python 包源。在包含 docker-compose.yml 的目录执行以下命令。

首次部署建议先设置下载源。在项目根目录新建 .env 并写入以下非敏感配置。另一台 Linux 主机实测使用清华镜像源 14.481 秒，默认源 535.436 秒。两次都使用已有的 Python 基础镜像。本机空镜像环境使用构建阶段宿主网络另测 34.343 秒。计时均止于离线首答，随网络变化。

```text
GUIDE_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
GUIDE_PORT=8016
```

完整模型演示需在启动前另外配置 GUIDE_API_KEY，详见下文。未配置时只使用本地检索与业务工具。

```sh
docker compose up -d
docker compose ps
```

浏览器打开 http://127.0.0.1:8016/ 。访问 http://127.0.0.1:8016/api/health ，默认应看到 ok 和 FAISS。可在启动前按下一节配置 Qwen。状态卷 service-data 保存模拟表、FAISS 索引和请求轨迹。停止使用 `docker compose down`，默认保留数据卷。修改代码或资料后使用 `docker compose up -d --build`。

### 生成模型与离线预案

- 完整演示用 CPU 容器和在线 Qwen。经授权后，在运行 Compose 的终端通过密钥管理器设置 `GUIDE_API_KEY`，或在根目录的 .env 中单独增加该变量，值为 OpenRouter 密钥。更改后重建容器。密钥不提交、不截图、不发送给浏览器。启用后会发送模拟问题、必要字段、工具说明和公开资料摘要，并按平台计费。禁止输入真实个人信息。环境变量对有权限的容器管理员可见。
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
7. 一次问“明天呼吸内科复查，报到带什么，放射科怎么走？还有号吗？”检查三个工具的目标。再问“把刚才的安排放在一起”，检查公开资料和排班回顾。
8. 追问医院停车价格或病历复印地点，检查证据不足和版本冲突的处理。

## 结构和测试

|位置|作用|
|---|---|
|web/、server.py|页面、授权开关、打印指引和 HTTP 接入|
|engine.py、routing.py、online.py|系统提示词 SYSTEM、模型调用、会话记忆、工具白名单、输出校验|
|services.py|院内导航、科室介绍、模拟号源、本人就诊卡与报告状态|
|ingest.py、prepare_lsa.py、retrieval.py、evidence_rules.py|解析及去重、离线投影、向量库和混合检索|
|data/、tests/|来源清单、问答、测试题与期望片段|
|evidence/|实测记录、截图与开题阶段的历史记录|
|state/|运行时生成，默认不纳入版本管理|

先在源码目录离线复算随包记录、运行 28 个测试和 85 道题。仅需 Python 3.12，不用密钥。直接执行的轻量路径使用同一批 LSA 投影与归一化内积。

```sh
python audit.py
python -m unittest discover -s tests -v
python evaluate.py
```

在离线容器已启动的情况下，按以下顺序运行。第一项在容器中走 FAISS。后三项从宿主发出 HTTP 请求。若修改映射端口，请同步设置 CHECK_URL。

```sh
docker compose exec guide python evaluate.py
python smoke.py
python tests/challenges.py
python verify_http.py
```

真实模型复测需要独立授权及额度。只有在配置 GUIDE_API_KEY 并确认费用后才执行 `docker compose exec guide python evaluate.py --online`。会按顺序处理 75 道公开题和 10 道干扰题，结果写在 /app/state/runs。运行 `docker compose cp guide:/app/state/runs ./runs` 可导出。模型输出有波动，需逐项复核。评估编号绑定当前数据版本。

## V2 实测与复核

|文件（evidence/）|用途|
|---|---|
|v2-online.jsonl|前 85 行是 Qwen 联调问答，后 16 行是流程。业务查询仅访问模拟表。干扰题不请求模型。原始题第 05 题命中同源的另一条报到说明，保留严格计分差异|
|v2-offline.jsonl|FAISS 初排与规则重排，含 30 道原题、10 道干扰题、30 道扩展题及 15 道补充题|
|v2-run1.jsonl 至 v2-run3.jsonl、v2-challenges.jsonl|三次离线流程和另外 16 条组合测试，包含拒绝代查、补问、时段与跨科室目标|
|v2-cold.json、v2-http.json、v2-remote.json|本机启动、请求延迟及两种下载源下的异机部署。异机只使用 CPU|
|screens/|浏览器截图，包括三个工具同时执行和就诊卡、报告联合查询|

保留未以 v2- 开头的旧记录用于追溯。原型的 G 编号、历史计时和旧题结果仅对应生成时版本。曾使用同一批题调整规则，所有数字属于开发回归，不能估计陌生用户总体准确率。

## 证据、参数和失败路径

系统提示词全文见 engine.py 中的 SYSTEM。应用先检查风险与越权，按子句拆分诉求。每个会话最多保留三个回合的排班条件和公开指引，不回顾私人记录。公开问题允许模型建议调用顺序。私密任务只能由本轮显式意图和本人模拟授权触发。服务仅供本机课堂练习，不可作为真实鉴权。

搜索按 Top-3 及 0.18 门槛取候选，核对实词和限制条件，再使用问句覆盖率、同义词、业务与人群特征排序。重排分只用于比较先后，可大于 1。模型摘录的编号与完整句子必须可回查。模型明确无答案或返回未知编号时拒答，通信异常时回到本地依据。瞬时工具异常重试一次，失败不抹去其他成功项。

## 常见问题

- 端口占用时把宿主端口改为其他空闲端口，容器内仍用 8016。无法访问请检查 `docker compose logs --tail 30 guide` 和 /api/health。
- 看不到模型摘录时先检查运行模式。导航和模拟业务可以直接返回结构化结果，不必进行第二次模型调用。若为网络故障，检查配置后重新创建容器。
- 查看请求轨迹可展开页面下方的查询过程，或执行 `docker compose exec guide tail -n 1 /app/state/trace.jsonl`。不要公开日志或密钥。
- 索引更新、问答格式、版本与许可见 [数据说明](data/README.md)。仅使用随项目构建的可信索引和本机数据卷。

无需联网的证据复核可执行 `python audit.py`。该脚本按记录重新统计检索排名、指定片段命中、干扰题与流程结果，不会调用模型。
