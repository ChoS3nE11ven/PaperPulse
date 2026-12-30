![PaperPulse](assets/banner.svg)

# PaperPulse 中文指南

每天从近期 arXiv 论文里挑选零到三篇。可以只输入关键词，也可以结合 Zotero 近 60 天的收藏。默认只生成本地预览。

[项目展示](docs/showcase.html) · [虚构日报](examples/preview.html) · [英文 README 和架构图](README.md) · [数据边界](docs/privacy.md)

## 离线看效果

下载并解压源码，在含有 `paperpulse.py` 的目录打开终端。基础版需要 Python 3.9 或更新版本，无需安装 Python 依赖。

```sh
python3 paperpulse.py demo
```

打开 `runs/demo/digest.html`。示例使用虚构论文和固定评分，不调用模型、不读取个人文库。也可直接打开 `examples/preview.html`。

## 两步获取真实论文

新用户可以先运行下面两条命令。已有配置时直接用第二条。

```sh
python3 paperpulse.py init --defaults --preset robotics --language zh
python3 paperpulse.py run
```

本地规则模式会从 arXiv 获取论文，生成摘要摘录。主接口返回 429 或 503 时，预览和每日任务会改用官方 Atom 最新一期公告，并标明检索范围缩小。公告没有可用数据时停止，不更新历史。

## 用自己的 Codex 精筛

先安装 [Codex CLI](https://developers.openai.com/codex/cli/)。在终端运行 `codex login status` 确认登录方式，需要登录时运行 `codex login` 并按提示使用自己的账号。请确认 `codex exec --help` 支持 `--ephemeral`、`--ignore-user-config` 和 `--output-schema`。不需要把密钥填进 PaperPulse。每次真实评审会使用个人账号可用额度。

已有配置时先执行 `python3 paperpulse.py prefs --reviewer codex --language zh`，然后执行 `run`。未初始化时可使用下面两条命令。示例使用机器人方向，输出中文日报。

```sh
python3 paperpulse.py init --defaults --preset robotics --reviewer codex --language zh
python3 paperpulse.py run
```

第一条只在本地创建配置。第二条联网查询 arXiv，有候选时最多启动一次 Codex 评审。完成后打开终端显示的 HTML 路径。预览不发信、不记入已处理历史。候选为零或模型认为没有值得读的论文时，会跳过日报。

想自己选方向，可用 `python3 paperpulse.py init` 代替第一条。默认模式为规则摘录。输入英文关键词，用逗号分开。没有 Zotero 可以直接回车跳过。向导只需运行一次。

## 后续调整

```sh
python3 paperpulse.py prefs --topics "tactile sensing,robot learning" --categories cs.RO,cs.CV
python3 paperpulse.py prefs --reviewer codex --language zh --limit 20
python3 paperpulse.py doctor
```

- `--topics` 替换额外关键词，模板词仍保留。要完全替换模板、调整权重或时间窗口，可编辑私有目录 `~/.paperpulse/settings.json` 里的 research。
- 用 `prefs --zotero ~/Zotero` 接入文库，按提示为每个方向填写分类，多个名称用 `|` 分开。子目录需单独填写。只有选中的分类参与计算。`prefs --zotero ""` 断开文库。
- 用 `prefs --reviewer rules` 切换为摘要摘录。用 `prefs --reviewer ollama --model LOCAL_NAME --limit 6` 连接已启动的本地 Ollama，替换模型名。语义检索额外安装方法见[英文说明](README.md#optional-semantic-search)。
- `doctor` 检查本地配置和可执行文件。有文库时会读临时快照。不会发起登录、模型调用或投递。
- `run` 只预览。`daily` 按天记录处理历史。发给自己需要显式加 `--send`。参见[投递和定时指南](docs/automation.md)。

如果需要单独的实验配置，请把 `--home 路径` 放在命令名之前。不要将配置、文库、输出或邮件加入公开仓库。当前以 macOS 为目标，模型和投递使用模拟接口验收。
