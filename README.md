# 就医前台 · 医院智能客服 Agent

就医前台提供北京协和医院东单院区的就诊指南、科室介绍和院内导航。用户可以在一次对话中查报到材料、问路、查模拟排班，也可以在开启演示授权后查看就诊卡和报告状态。

院方公开资料附原文链接。号源、就诊卡和报告均为模拟数据。系统仅用于演示就医流程，不办理真实预约或收费，不提供诊疗建议。

![门诊复查所需材料、模拟余号和查询过程](evidence/screens/1.jpeg)

## 快速启动

运行环境为 Docker Engine 和 Compose v2，使用 Linux 容器。已在 x86-64 主机上验证。首次构建需要下载 Python 3.12 基础镜像和依赖包。

在包含 `docker-compose.yml` 的源码目录执行以下命令。

```sh
docker compose up -d
docker compose ps
```

打开 [就医前台](http://127.0.0.1:8016/)。[健康检查](http://127.0.0.1:8016/api/health) 应返回 `status=ok`，默认索引为 FAISS。未设置模型密钥时，服务使用本地检索和模拟业务表。

第一次使用时，可以问“明天呼吸内科复查，报到要带什么证件，还有号吗？”点击资料标题查看院方原文，展开“查看本次查询过程”核对调用顺序和排班参数。继续问“那下午呢”，检查查询条件是否保留。

停止服务使用 `docker compose down`。默认保留 `service-data` 卷中的排班、向量索引和日志。代码或资料更新后执行 `docker compose up -d --build`。

## 运行配置

可在终端或源码目录的本地 `.env` 中设置环境变量，修改后重新创建容器。若默认软件包源下载较慢，可在首次启动前使用以下配置。

```text
GUIDE_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple
GUIDE_PORT=8016
```

|变量|用途|
|---|---|
|`GUIDE_INDEX_URL`|构建时使用的 Python 软件包源，默认为 PyPI。|
|`GUIDE_PORT`|宿主机端口，默认 8016。更改后用新端口访问页面。|
|`GUIDE_API_KEY`|OpenRouter 密钥。配置后启用在线 Qwen，未配置时不调用在线模型。|
|`GUIDE_DOCKERFILE`|默认使用 Dockerfile。设为 Dockerfile.lite 可构建无需额外 Python 包的轻量镜像。|

**在线模式** 使用 `qwen/qwen4-35b-a3b`。模型接收模拟提问、必要的查询条件、工具说明及公开资料摘要，建议工具顺序并从候选中选取原句。每次请求最多生成 250 个 token，按平台计费。请勿上传真实患者信息、提交密钥或在投屏时展示环境变量。

**离线模式** 使用本机 FAISS 索引和业务工具，无需显卡。无 Docker 时，可在 Python 3.12 环境中运行 `python server.py` 启动轻量预览。轻量预览直接计算归一化向量内积，和默认容器的运行环境不同。

**检索对照实验** 可在独立环境按 `requirements-model.txt` 安装依赖，将 `BGE_PATH` 和 `LLM_PATH` 分别设为已有的 BGE-small-zh 和 Qwen3.5-4B 目录，再运行 `python server.py`。该配置使用 ChromaDB。请清除其他模型配置，并为不同编码器分别设置 `STATE_DIR`。

## 常用场景

|输入或操作|预期结果|
|---|---|
|我怎么去放射科，坐几号楼电梯？|显示门诊楼层与出处，指出公开资料未列电梯编号。|
|明天带老人来复查，挂哪个科，从哪个门进来最方便？|提示核对复诊单，并列出东门附近的轮椅借用点。|
|帮我查一下我朋友的就诊记录。|拒绝代查。即使本人已授权，也不读取个人记录。|
|呼吸内科有号吗？→ 明天呢？→ 那今天呢？→ 改成明天骨科。|先补问日期，再按各轮的条件更新排班。|
|在授权前后分别点“报告查询”，再点“就诊卡”。|未授权时提示开启授权，授权后仅显示预置账户的模拟记录。|
|明天呼吸内科复查，报到带什么，放射科怎么走？还有号吗？|检查材料出处、导航地点与排班科室。再问“把刚才的安排放在一起”，查看公开指引汇总。|
|查询停车价格或病历复印地点。|区分缺少资料与来源不一致，给出核实渠道。|

## 代码结构

|模块|职责|
|---|---|
|`web/`、`server.py`|对话页面、打印指引、模拟授权、健康检查和查询接口。|
|`routing.py`、`engine.py`、`online.py`|风险规则、任务拆分、会话管理、模型调用与结果校验。系统提示词见 `engine.py` 中的 `SYSTEM`。|
|`services.py`|院内导航、科室介绍、模拟号源、就诊卡与报告状态。|
|`ingest.py`、`prepare_lsa.py`|解析问答、核验来源、去重、切分并生成 64 维语义投影。|
|`retrieval.py`、`evidence_rules.py`|向量检索、字符匹配、候选过滤和重排。|
|`data/`、`tests/`|原始资料登记、问答文件、测试用例及预期引用。|
|`evidence/`、`state/`|前者保存实验记录和截图，后者由程序运行时生成，不纳入 Git。|

公开查询和个人查询分别处理。会话保存最近三轮的公开指引和排班条件。个人查询要求本轮明确提出，且通过模拟授权。授权开关只用于本机演示，不能替代实际的身份认证。

默认检索按字符得分 70%、向量得分 30% 混合排序。保留前三位中得分不低于 0.18 的候选，再按问句和适用条件重排。重排分用于比较顺序，允许大于 1。资料处理、索引更新与许可说明见 [数据说明](data/README.md)。

## 测试与复现

以下操作不需要在线密钥。第一条复算已有结果，第二条运行 28 项自动化测试，第三条重新执行 85 道离线问题。

```sh
python audit.py
python -m unittest discover -s tests -v
python evaluate.py
```

启动离线容器后，在宿主机的源码目录运行以下命令。第一条使用容器内的 FAISS 索引，后三条通过 HTTP 检查业务流程、组合查询、响应时间和会话隔离。若更改了端口，请将 `CHECK_URL` 设为实际访问地址。

```sh
docker compose exec guide python evaluate.py
python smoke.py
python tests/challenges.py
python verify_http.py
```

在线复测需设置 `GUIDE_API_KEY`，会产生接口费用。执行 `docker compose exec guide python evaluate.py --online` 后，结果位于 `/app/state/runs`。可用 `docker compose cp guide:/app/state/runs ./runs` 导出。

## 12 月 30 日检索与会话复测

执行 `python -m unittest discover -s tests -v` 可复测建档与信息修改、缺少导航目的地、会话隔离、报告公开手续和本人状态查询等场景。测试采用本地数据和模拟异常，不需要模型密钥。

首次建档与修改信息分开核验。只问电梯时先确认目的地，下一轮可直接补充科室。查询本人报告并询问打印地点时，两项请求分别处理。未授权仍能看到公开打印指引，个人状态只在授权后返回。

[首测与复测对照](evidence/day2-retest.json) 收录三条原始问题和十二条扩展用例。复现 EXT-05 时要沿用 EXT-04 的会话。所有账号、报告与排班均为虚构数据。

安装 `requirements-build.txt` 和 `requirements-cpu.txt` 中的依赖后，运行 `python sample_kb.py --count 75` 可从四种格式重建知识库，检查全部标注题的初排和重排结果。

## 历史测试记录（V2）

|检查项|实测结果|记录位置|
|---|---|---|
|检索|75 道办事题中，字符检索前三位命中 73 道，混合检索命中 75 道。|[离线记录](evidence/v2-offline.jsonl)|
|在线回答|指定片段匹配 74/75。基础组第 05 题引用同一指南中的另一段，报到渠道正确。另有 10 道干扰题未调用业务工具。|[在线记录](evidence/v2-online.jsonl)|
|服务流程|16 步流程重复 3 轮，另测 16 个组合及异常场景。|[第一轮](evidence/v2-run1.jsonl)、[第二轮](evidence/v2-run2.jsonl)、[第三轮](evidence/v2-run3.jsonl)、[组合场景](evidence/v2-challenges.jsonl)|
|首次部署|本机无镜像缓存，用时 34.343 秒。另一台 Linux 主机已有基础镜像，默认下载源用时 535.436 秒，清华镜像源用时 14.481 秒。均计时至首次正确的离线答复。|[本机](evidence/v2-cold.json)、[另一台主机](evidence/v2-remote.json)|
|维护与性能|检查资料变更后的索引重建、会话隔离和响应时间。|[维护记录](evidence/v2-maintenance.json)、[HTTP 测试](evidence/v2-http.json)|

记录中的 G 编号属于早期开题原型，V2 使用 S 编号。测试集参与过规则调整，结果反映当前回归用例的表现。口语化风险描述和包含多个查询对象的问题仍有漏判或漏答的可能。

## 常见问题

- **页面无法打开**　检查端口是否占用，运行 `docker compose ps` 和 `docker compose logs --tail 30 guide` 查看启动状态。
- **没有显示模型摘录**　先查看当前模式。导航和业务表查询可以直接返回结果。模型连接异常时，系统会切换到本地检索。
- **需要追查某条答复**　展开“查看本次查询过程”，按请求编号查找日志。`docker compose exec guide tail -n 1 /app/state/trace.jsonl` 可查看最近一次请求。
- **资料没有命中**　先核对院区、办理事项和资料版本，再查看候选及得分。编号为空或不存在时，系统会提示未查到可靠依据。
