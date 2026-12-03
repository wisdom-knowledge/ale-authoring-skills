# 金标验收（V4）

Reference 是金标，不是额外的需求来源。沿用 V3 的分析、访谈、判据和权重原则，只增加两次验证：

1. 在确认候选点时用同一合格标准核对 Reference/SOTA/Seed。计入7+3的点必须有 Reference 达标的证据；已采纳且两边状态明确的共同成功与反向优势也核对金标。先自行检查，只有专业疑点才问专家。原始7+3结果保留；金标失败或未知的点不计入经金标验证的7+3，不能进入正式生成。
2. 完整草案生成后，按最终六字段 Rubric 逐条重新核对 Reference 是否满足最高分条件（包括合并项、模型补全项和硬门槛），不是沿用候选点的结论。按完整描述逐项查实际内容；不得因为其金标身份而默认通过。已有实读证据可复用，不要求重复下载、重新访谈或指定固定工具路径。

若发现冲突，先判断是标准错误、金标违反明确题意还是证据不足。只修有问题的标准，尽量保留原 ID、其余已确认标准和权重。涉及候选标准或证据变化时重新核对三方并确认受影响点；真实题面冲突或缺证未解决时保留草案和具体原因。不得为了满分删除必要要求、放宽无依据阈值、改变权重或设置金标专属例外。取证失败不能记为 fail。下游实际执行扣分须区分评分器缺陷与标准缺陷；此处是语义验收，不是实际 Evaluator 满分证明。

## 内部 reference.json

由助手维护，不增加专家必填项。与 eligibility.json 等文件同目录。候选阶段填 points，rubric_sha256 为 null、items 为 {}；最终阶段对实际草案字节填哈希，并按所有 Rubric ID 填 items。points 的键恰好覆盖 V3 计入四个确定类别的点（不含 unresolved）；items 的键恰好覆盖全部最终 Rubric ID。两种记录行使用同样结构：

```json
{
  "task_id": "当前任务标识",
  "eligibility_sha256": "eligibility.json 实际 SHA256",
  "rubric_sha256": null,
  "points": {
    "p1": {
      "state": "pass",
      "reason": "按该候选点完整标准核对，金标满足合格边界",
      "evidence": [
        {"file": "files/reference/001-answer.csv", "sha256": "原始文件实际 SHA256", "locator": "最后一行", "observation": "实读结果及满足要求的具体事实"}
      ]
    }
  },
  "items": {}
}
```

state 为 pass / fail / unknown；最终 pass 表示该项所有最高分条件均满足，不只是最低合格。reason 写判断依据。pass/fail 至少一条实读证据，unknown 允许空 evidence 并说明缺口。证据路径为会话相对路径，指向金标原始文件或实际展开的归档成员；Workbench 与直接材料入口按 `rubric-materials.json` 的 reference_files 校验角色，须由助手根据宿主输入确认文件确实来自本次 Reference。预览/解析结果用于观察，在 locator/observation 记录原文件位置和具体发现。不能用虚构摘要或模型产物冒充金标。哈希可以批量计算，同一文件只需计算一次。禁止修改金标。文件或判据变化后重新核对受影响项、刷新哈希；不要只更新哈希来绕过复查。

候选阶段：

```text
python -B -X utf8 <skill-dir>/scripts/check_reference.py <work-dir>/eligibility.json <work-dir>/reference.json
```

REFERENCE_PASS 才表示7+3同时通过金标校验；原 V3 的 PASS 只是双边准入声明。REFERENCE_CONFLICT 表示存在金标不满足的点，REFERENCE_BLOCKED 表示未知或缺少/无效/陈旧记录，两者退出码2，均不等同于原始7+3 FAIL。真实7+3不足仍由原检查给出 INELIGIBLE 或 ELIGIBILITY_BLOCKED。原始计数与经金标确认的计数分别报告。

最终阶段仍调用 V3 原交接命令，默认读取同目录 reference.json，另可用 --reference 指定同目录记录。只有金标候选与最终项均通过、V3 交接检查也通过才返回 READY_FOR_EVALUATOR。`--diagnostic-v3` 仅用于复跑历史测试与定位旧版问题，不能作为正式交付。保留业务、金标及工程状态的区分。

脚本只验证声明、证据文件、角色清单（如有）、哈希与覆盖，不独立理解设计产物或证明观察真实性。最终实际 Evaluator 金标满分仍须由下游执行验证。
