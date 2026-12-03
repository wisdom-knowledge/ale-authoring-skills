# ver0.4-release 适配与测试报告

## 基线与变更

- 宿主基线：[ale-authoring-skills/main/skills/ale-rubric-builder](https://github.com/wisdom-knowledge/ale-authoring-skills/tree/main/skills/ale-rubric-builder)，`ver0.3-release02`（2026-11-30）；业务基线为独立版 `ale-rubric-assistant-v4.zip`。
- 保留六字段、网页 `reply` / `ale-rubric-result/v1` 接口、宿主签名职责、草案导出及版本锁约定。保留 GitHub 版读取环境标识，不带独立版飞书取数及鉴权。
- 迁移主动研判、固定方向7+3、金标候选与最终条目验收、Evaluator 判法交接。会话内材料角色映射由助手维护，非新增宿主 API 或专家必填字段。
- 严格导出实际复跑 V4 准入、金标及交接检查；原草案通道保留，reply 增加未验收状态，stderr 保留诊断。严格导出不得覆盖草案。

## 测试结果（2026-12-03）

串行执行因环境超时未完成，随后按模块并行重跑全部用例，七组退出码均为0。下表为实际执行结果；耗时为各模块运行时间，不相加推导墙钟时间。

| 测试模块 | 数量 | 秒 | 结果 |
| --- | ---: | ---: | --- |
| `test_check_eligibility.py` | 28 | 26.003 | PASS |
| `test_check_handoff.py` | 18 | 18.892 | PASS |
| `test_check_reference.py` | 21 | 24.598 | PASS |
| `test_check_rubric.py` | 31 | 12.659 | PASS |
| `test_export_json.py` | 3 | 0.029 | PASS |
| `test_prepare_readers.py` | 25 | 9.205 | PASS |
| `test_release.py` | 16 | 0.371 | PASS |
| 合计 | 142 | — | PASS |

其中 GitHub 基础测试59项（31+25+3），独立 V4 迁移测试67项（28+18+21），新增 Workbench 集成测试16项。独立版37项取数相关测试不随此版本迁移。

新增用例覆盖完整严格导出、角色映射缺失或不一致、无关宿主 session.json、非金标角色、金标缺失/冲突/过期、7+3不足、交接缺失、混合 Judge 超限、可编辑草案的明确状态和覆盖保护。

## 复跑

```sh
python -B -m unittest discover -s scripts -p "test_*.py"
```

在解压后的 ale-rubric-builder 目录运行。

## 验证边界

本次仅验证离线脚本、合成材料与声明式记录。未运行实际 Workbench 宿主、生产模型、真实 ALE 题包或下游 Evaluator；不能证明生成效果不退化或金标实际评分满分。材料角色、专家确认和语义证据仍由助手与专家核实。Workbench 原草案接口可导入结构有效的未验收草案，宿主是否拦截人工提交需由宿主代码及上线测试确认；本地严格导出不等同宿主端强制准入。

以上为原始 V4 适配测试记录；下列为发布前追加验收。

## 发布前验收 | 2026-12-03

- 已确认严格导出采用新增的7+3、金标和 Evaluator 交接门槛，保留 `--draft` 草案通道。
- 修复自动草案提示挤占 reply 长度导致的失败：长度允许时附提示，超限时保留原 reply 全文、提示写入 stderr。
- Rubric 全量 143 项：142 通过，1 项因 Windows 不允许创建测试符号链接跳过。另两个 Skill 的根目录导出回归 6 项全部通过。
- 新增边界覆盖：提示刚好可容纳、追加后超过上限、原 reply 恰好30000字符、原 reply 超限拒绝、重复导出相同内容。
- 普通草案和完整 V4 严格输出均通过 Workbench 实际 `rubricAgentResultSchema` / `rubricNativeSchema`，并成功转换为阶段二条目；真实模型生成质量和生产 Evaluator 执行不在本次验收范围内。
- 安装包与发布提交对应，宿主版本锁及安装动作独立于 GitHub Release，不宣称现有会话自动升级。
