# 塔罗速成博主 · Skill V2.2

以用户确认的《小红书大众占卜工作流提示词 V2.2》为规范，主入口为 `SKILL.md`。适合支持本地 Agent Skills 或能读取目录、执行 Python 的智能体。包内不包含图片生成模型、平台账号接口或自动发布功能。

## 安装

1. 解压并保持 `tarot-creator/` 目录结构完整；在支持 Agent Skills 的客户端，通过其技能管理界面导入目录，或放入该客户端配置的技能搜索路径。不同客户端的导入方式与权限不同，本包未在各客户端实机安装测试。
2. Python 3.10+。在虚拟环境执行 `python -m pip install -r requirements.txt`。抽牌及文稿/确认步骤只需要 Python 标准库；图片渲染需要 Pillow。
3. 渲染需要系统中文字形。脚本自动查找 Linux 的 Noto Sans CJK 或 macOS PingFang。若未找到或索引不正确，配置字体：`TAROT_FONT_REGULAR`、`TAROT_FONT_BOLD`（字体绝对路径），`TAROT_FONT_INDEX`（TTC 字体集合索引，默认0；请按实际字体调整）。macOS 默认使用同一系统字体文件，粗体效果需视字体索引和配置确认；可提供独立粗体文件。Windows 需配置可用的中文字体。无字体文件随包分发。
4. 在具备代码与图像生成能力的宿主中调用「使用塔罗速成博主 Skill，开始今天的工作流」。如果宿主不能识别 Skill，可直接要求它读取 SKILL.md 和相应参考文件，但是否能生成图片取决于宿主能力。

## 使用方式

- 开始今天的工作流 → 三个选题与风格 → 用户选题 → 三张图、抽牌、文稿 → 用户确认 → 发布图片与 ZIP。
- 修改文稿 / 换图 / 调整排版 / 复盘：按 SKILL.md 的阶段执行，保留已锁定牌面。

## 命令（在技能目录内执行，RUN 是当期工作目录）

```sh
python scripts/draw.py "$RUN/records/抽牌记录.json"
python scripts/publish.py draft "$RUN"
# 用户明确确认当前完整初稿后才执行：
python scripts/publish.py approve "$RUN"
python scripts/publish.py render "$RUN"
# 查看图片与文稿，并记录发布前检查.json 中实际质检状态
python scripts/publish.py package "$RUN"
```

重抽（仅在用户明确要求或规则/程序故障时）：

```sh
python scripts/draw.py "$RUN/records/抽牌记录-重抽01.json" --previous "$RUN/records/抽牌记录.json" --group 壹 --reason '用户明确要求重抽壹组'
```

省略 `--group` 则整套重抽。新记录包含原结果和原因；将 content.json 的 draw_file 指向新记录并同步三组牌面，重新生成、确认文稿。重抽脚本要求上一份记录合法；若程序失败且没有合法旧记录，保留故障文件、用新路径重新执行首次抽牌并另记原因。

## 文件与测试边界

`examples/` 提供既有案例文稿、结构化正文及历史抽牌记录；不含视觉原图，复现时需要另行提供三张原图（按 01.png/02.png/03.png 命名）。它仅用于理解结构与测试，不可作为新一期随机抽牌。脚本无联网或平台调用能力；由宿主负责资料搜索、图片生成和牌意创作。确认命令记录摘要，实际确认由执行者负责。机器校验不能替代语义与视觉复核。
