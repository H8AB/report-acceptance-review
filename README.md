# 报告验收与复核

把任务书、报告和底稿一起交给 AI，逐条查验交付要求，找出会影响决策的错算、漏项与证据缺口，最后生成一段可以直接发给作者的修改意见。

[下载 WorkBuddy 版](https://github.com/H8AB/report-acceptance-review/releases/latest/download/report-acceptance-review-workbuddy.zip) · [下载通用版](https://github.com/H8AB/report-acceptance-review/releases/latest/download/report-acceptance-review.zip) · [查看示例记录](examples/)

## 一份报告可以交齐了，数字却仍有错

任务书只要求列出两季订单量。初稿列出本季 50 单，缺少上季数据。修订稿补上了上季 40 单，却仍称增长 20%。

| 检查项 | 初稿 | 修订稿 |
| --- | --- | --- |
| R1 披露本季订单量 | 满足，50 单 | 满足，50 单 |
| R2 列出上季订单量 | 未满足 | 满足，40 单 |
| 需求符合度 | 未通过 | 通过 |
| 使用风险 | 无法复算增幅 | 实际增长 25%，摘要少算 5 个百分点 |

> 可以引用两期订单数。请把摘要的增幅改为 (50 − 40) ÷ 40 = 25%，同步核对正文和图注。更正前请暂缓用摘要决定是否追加预算。

## 使用方法

在 WorkBuddy 的技能页选择「添加技能 → 上传技能」，导入 WorkBuddy 版 ZIP。使用支持 SKILL.md 的其他客户端时，将通用版解压至该客户端的技能目录，保留 report-acceptance-review 文件夹。

提供原始任务、当前报告和有权限使用的底稿，然后试试下面的说法。

- **首次验收**　按任务书逐项检查调研报告。每个站点至少 100 条有效评论，请按站点去重核算并列出缺口。
- **缺少任务书**　只检查表格与摘要是否一致，标出无法复算的指标，不判断是否符合最初要求。
- **复验**　对照上次记录和本次修订稿，复查旧问题，检查图表是否同步，生成离线验收单并保留本次 JSON。

## 本地体验

在仓库根目录用 Python 3.9 或以上版本运行。无需安装第三方库。

```sh
python3 scripts/render_review.py examples/initial.json
python3 scripts/render_review.py examples/revised.json review.html --previous examples/initial.json
```

打开生成的 review.html，查看条款变化、按状态筛选、复制返修意见或打印完整清单。重复运行请换用新文件名。两份示例均为虚构数据。

脚本接收[结构化验收记录](references/output.md)，校验关联关系并生成页面。阅读原件、取证与复算由使用技能的 AI 或审阅者完成。请复查关键判断，分享前检查两版记录中的敏感内容。脚本和生成的页面均无联网请求。

开发者可运行 `python3 -m unittest discover -s tests` 验证行为，用 `python3 tools/package_skill.py dist` 在空目录中构建两个发行包。WorkBuddy 版额外包含[市场展示字段](tools/workbuddy.yaml)，通用版保留 Codex 界面配置。
