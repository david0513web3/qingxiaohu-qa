# 星球问答工作台 · V2.4.0

[下载 V2.4.0 部署包](downloads/planet-qa-v2.4.0.zip?raw=true) · [SHA-256 校验](downloads/SHA256SUMS) · [部署咨询](https://github.com/david0513web3/qingxiaohu-qa/issues/new?template=deploy.yml)

用于知识星球问答的本机工作台。先检查提问范围和答复边界，再用授权材料查证、起草、复核。审核通过后，运营者在原帖发布并回读。仓库带虚构样题和最小配置示例。

## 一分钟体验

1. 在仓库点 **Code → Download ZIP**，解压。
2. 双击 `workbench.html`，点击「体验虚构样题」。浏览器即可运行。
3. 如果想体验命令行，在解压目录运行 `python3 -B planetqa.py demo`。演示使用固定的测试响应，不联网。

## 本机部署

macOS 或 Linux 上使用 Python 3.9 及以上。可直接运行源目录里的 `python3 -B planetqa.py`，也可以执行 `sh install.sh`，把当前版本装到用户目录。安装会运行一次离线演示，已有授权材料和配置保留。

```sh
sh install.sh
~/.local/bin/planet-qa init
```

打开命令输出的配置文件，按自己的环境填写。

| 配置 | 填写方式 |
|---|---|
| `account_id`、`group_id`、`tag_id` | 自己已授权的账号、星球与官方标签 ID。正文手打同名标签无法通过校验。 |
| `excluded_topic_ids` | 填入口公告、已带答案的展示帖 ID。 |
| `zsxq_cli` | 自己安装且通过授权登录的兼容 CLI 命令或本地路径。适配器只调用 `get_self_info` 和 `get_topic_info`。如当前账号和平台提供的权限无法满足，只使用离线工作台。 |
| `endpoint`、`model` | 本机已启用的 MLX 或 OpenAI 兼容服务，地址需为回环接口的 `/chat/completions`，填服务中实际登记的模型名称。 |
| `materials` | 同目录的 `materials.json`。按示例填作者已授权的材料，只有 `approved: true` 的条目参与取证。 |
| `question_bank`、`official_evidence` | 可留空。要加入检索索引，可参考 `examples/question-bank.json`。涉及平台规则时，提供已人工核验的官方材料数组，字段含 `title`、`url`、`date`、`text`。 |

模型端点和星球登录由使用者配置。浏览器离线工作台可导入 `[{ "approved": true, "locator": "已授权的出处", "quote": "可引原文" }]`。命令行使用 `examples/materials.json` 对应的字段，支持 `history`、`note`、`video`。

用自己星球内已打官方标签的试题验收。

```sh
~/.local/bin/planet-qa run --topic 你的普通主题ID
```

命令输出本地结果路径。`ready_for_human_review` 才进入审核。遇到边界异常、模型超时或无证据时，查看本机失败事件并由人处理。工具没有评论提交入口。经本人确认后，用已授权账号在原帖发布并回读。

## 部署咨询

在仓库的 **Issues → New issue → 部署咨询** 留下系统、版本、卡住的步骤和脱敏错误信息。可复现的错误用「缺陷反馈」。账号凭据、原始私域资料和客户数据保留在自己机器上。

## 版本与回退

下载需要的版本标签并重新运行该版本的安装脚本，可以切换启动入口。配置、问答材料、初审库和待审记录保存在用户配置的目录。恢复工作状态前先备份该目录，按原帖 ID 对照星球评论回执，避免重复发布。
