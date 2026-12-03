# 版本记录

当前版本：ver0.4-release

## ver0.4-release | 2026-12-03

以 GitHub `main/skills/ale-rubric-builder` 的 `ver0.3-release02` 为宿主契约基线，迁移独立助手 V4 的主动研判、固定方向7+3、金标双阶段验收与 Evaluator 交接。保留六字段、原网页响应、`ale-rubric-result/v1` 及 `--draft` 草案通道。严格导出重跑 V4 校验。材料由 Workbench 提供，不迁移飞书取数，宿主签名、提交及版本锁不变。仅分发此 Skill 目录，不改动另外两个 Skill。测试见 TEST_REPORT.md。

## ver0.3-release02 | 2026-11-30

增加 Workbench 可编辑草案导出模式 `--draft`，保持结构校验；质量预检未完成时输出诊断，
不再阻止草案交付。严格模式仍要求 `PASS_DRAFT`。自动创建输出目录；重复导出相同内容可成功，
不同内容不得覆盖已有文件。对齐阶段二接受的 `ale-rubric-result/v1`，签名仍由网页宿主负责。

## ver0.3-release01 | 2026-11-27

三个 ALE 出题 Skill 统一使用此版本号，供客户端从 SKILL.md 正文查询。

## ver0.1-ew / 分发 v1.2.0

在上游六字段 Rubric 与预检流程之外增加网页输出适配脚本，不改变判据或预算规则。
版本和防篡改签名由宿主添加，不在 Skill 中放入密钥。

后续更新使用新提交和新 release，不覆盖已有标签。宿主固定提交和归档 SHA256，
显式测试、升级版本锁后为新会话安装；进行中的会话保留其原版本。
