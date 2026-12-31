![PaperPulse 每日论文精选](assets/banner.svg)

<p align="center">
  <img src="assets/badges.svg" width="480" alt="版本 0.4.0 · Python 3.9+ · macOS · Apache 2.0">
</p>

**让最近读过的论文帮你筛选下一篇。** PaperPulse 从 arXiv 收集新论文，结合关键词和可选的 Zotero 收藏生成候选清单。你可以让自己的 Codex 比较论文的新意、实验依据和局限，每天最多选三篇。

[下载源码包](https://github.com/ChoS3nE11ven/PaperPulse/releases/download/v0.4.0/PaperPulse-v0.4.0.zip) · [快速开始](#快速开始) · [用 Codex 精筛](#用-codex-精筛) · [English](README.md) · [版本说明](RELEASE.md)

## 一期日报是什么样的

<p align="center">
  <a href="assets/digest.png"><img src="assets/digest.png" width="490" alt="虚构日报示例。三篇候选中选出两篇，分别讨论触觉抓取和机器人导航。"></a>
</p>

这份[中文示例](examples/preview.html)中的论文、署名、机构与评分均为虚构。第一篇展示多人署名，第二篇展示团队署名。

**谁做了这项研究？** 论文标题下方列出作者与所属机构。作者达到 8 位时，保留前 3 位、最后 2 位，以及能从原文确认的共同一作和通讯作者。识别出团队署名时，只显示团队名。

在 macOS 上，正式运行时会按需从 arXiv 临时下载最多 3 篇入选论文的 PDF，在本地读取首页。机构无法确认时显示“暂未核实”。这个步骤不会增加模型调用，详见[数据边界](docs/privacy.md)。

## 为什么用 PaperPulse

- **兴趣随收藏变化。** 可选接入 Zotero，指定分类里近 60 天的新收藏会提高对应研究方向的权重。只用关键词也能开始。
- **知道论文为什么值得读。** Codex 或 Ollama 可以比较方法、证据和局限。默认规则模式直接展示作者摘要节选。
- **不按方向凑数。** 模型可以从同一方向选多篇，也可以一篇都不选。没有入选论文时不发邮件。

## 筛选流程

![从 arXiv、关键词和可选的 Zotero 收藏开始，先在本地过滤和去重，再选择规则、Codex 或 Ollama 生成日报。可单独启用发给自己的邮件。](assets/architecture.png)

初筛会查重、匹配主题并寻找摘要中的评估线索。精筛按相关性 30%、创新性 25%、研究启发性 20%、实验证据 15%、可复现性 10% 计分。可复现性未知时，其他四项按比例分配权重。[查看评分规则和手动评审方法](docs/design.md)

## 快速开始

解压源码，在含有 `paperpulse.py` 的目录打开终端。基础版在 macOS 上只需要 Python 3.9 或更新版本，无需安装额外依赖。

**先离线看效果。** 这条命令无需账号，不联网、不读取个人文库。

```sh
python3 paperpulse.py demo --language zh
```

打开 `runs/demo/digest.html`。再次体验时加上 `--out runs/another-demo`，避免覆盖上次结果。也可以在解压目录里打开 `docs/showcase.html`，了解不同的评审方式。

**两步获取真实论文。** 新用户可以直接使用机器人模板。已初始化的用户只需执行第二条命令。

```sh
python3 paperpulse.py init --defaults --preset robotics --language zh
python3 paperpulse.py run
```

想自己选方向，可把第一条换成 `python3 paperpulse.py init`，按提示输入英文关键词和 arXiv 分类。没有 Zotero 可以按回车跳过。`run` 会联网检索，有入选论文时打印本地预览路径，不发信、不更新处理历史。

## 用 Codex 精筛

先安装 [Codex CLI](https://developers.openai.com/codex/cli/)，用 `codex login status` 确认登录状态。需要登录时运行 `codex login`。请确认 `codex exec --help` 支持 `--ephemeral`、`--ignore-user-config` 和 `--output-schema`。

**已经初始化**，切换评审方式即可。

```sh
python3 paperpulse.py prefs --reviewer codex --language zh
python3 paperpulse.py run
```

**第一次使用**，可以直接选择 Codex 和机器人模板。

```sh
python3 paperpulse.py init --defaults --preset robotics --reviewer codex --language zh
python3 paperpulse.py run
```

每次有候选时会请求一次模型评审，默认最多提交 20 篇候选的标题、摘要和兴趣信号。预览也会使用个人账号额度。`demo`、`init` 和 `doctor` 不会调用模型。开启前请阅读[数据边界](docs/privacy.md)。

## 个性化配置

| 目的 | 命令 |
| --- | --- |
| 替换额外关键词和检索分类 | `python3 paperpulse.py prefs --topics "tactile sensing,robot learning" --categories cs.RO,cs.CV` |
| 把候选上限调至 12 篇 | `python3 paperpulse.py prefs --limit 12` |
| 按提示映射 Zotero 分类 | `python3 paperpulse.py prefs --zotero ~/Zotero` |
| 断开文库和语义检索 | `python3 paperpulse.py prefs --zotero ""` |
| 切回规则摘录 | `python3 paperpulse.py prefs --reviewer rules` |
| 连接已启动的本地 Ollama，替换模型名 | `python3 paperpulse.py prefs --reviewer ollama --model LOCAL_NAME --limit 6` |
| 检查本地配置 | `python3 paperpulse.py doctor` |

`--topics` 保留模板词。要完全替换模板、调整权重或时间窗口，可编辑 `~/.paperpulse/settings.json` 中的 research。映射文库时，多个分类名称用 `|` 分隔，子目录需单独填写。可选的 Paperfind 与 MiniLM 安装步骤见[英文指南](README.md#optional-semantic-search)。

默认检索近五天的论文。主接口返回 429 或 503 时，`run` 和 `daily` 会使用 arXiv 最新一期公告，并标明覆盖范围缩小。公告没有可用数据时停止，不更新历史。

## 定时与投递

`run` 用于预览。`daily` 会按天记录候选处理历史。`python3 paperpulse.py schedule --at 14:00` 只导出 macOS 定时配置，不自动安装。发给自己的 Gmail 需要单独配置凭据并显式启用 `--send`。详见[投递和定时指南](docs/automation.md#中文操作)。

## 隐私与许可

Zotero 查询在临时快照上进行。如需独立配置，把 `--home 路径` 放在命令名之前。请把文库、配置、输出和账号凭据放在公开仓库之外。当前主要支持 macOS，模型和邮件接口使用模拟数据测试。

[隐私说明](docs/privacy.md) · [Apache 2.0 许可证](LICENSE) · [第三方声明](THIRD_PARTY.md)
