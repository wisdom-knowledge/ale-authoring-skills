# Evaluator 交接：只定义目标与证据，不接管实现

按需阅读。依据收到的 `write-evaluator-main(1).zip`（归档注释 8e87dc48f747e904caaece73d9489b279f88df8c，2026-11-24 文件时间）；实际评分仓库及题包未随附。以下是上游接口约定，不替代下游权威代码。

## 业务准入与工程就绪分开

7+3只统计专家确认的真实、独立且有题面依据的质量差异。合法表示差异、无实际影响的测量偏差和取证故障不计作缺陷。真实差异不会因为当前评分器缺工具而失效。
业务 PASS 后允许生成 `rubric.draft.json`（六字段）及内部 `review.json`、`handoff.json`，即使工具能力或容差未知也可保留草案交下游处理；明确标为草案，禁止自动投产。不要让专家为工具缺口重新找7+3。正式 `rubric.json` 只在 [金标验收](reference-check.md) 和新交接检查通过且语义覆盖核对完成后交付。金标冲突/缺证保留草案及原因。正式对外接口仍只含六字段，不要求专家填写内部记录。

## 每条标准如何交接

写清实体（对象）与关系（要求），把实质合格边界和取证方法分开：先确定什么叫完成，再考虑如何取得事实。不把金标的图层名、存储类型、坐标或单次测量值变成题面没有规定的约束。题面明确要求某种表示则按原文执行。对合理等价表示列出必要的支持或缺口；不要求提前穷举整个软件。证据定位和方法建议可直接供下游定判法及共审使用。

- 文件存在/名称/数量、真实格式、可读性和可编辑性分层检查；不从其中一层推出其他层。确认不满足与未取到证据分开，未知只影响相关对象/判据。
- 明确规格按题面及已有公差验收；视觉效果按实际使用影响决定边界。没有确认的量化容差只作为候选，不引入正式标准；同尺度截图、同口径测量优先用于确认。金标不是唯一实现。
- 优先使用题包实际可用的确定性取证；允许建议测量 + 有限模型异常修正，但只要模型参与，整条计入30%预算。硬门槛只用纯代码。工具缺口不等于主观项。
- `capability-hints.json` 仅记录下游文档提到的能力，不证明本题版本可用。只有读取实际题包工具入口、核实调用链及版本（留下会话内真实源码/检查记录）才能在 `review.json` 写 confirmed=true。实际运行与静态核对仍需区分。不要为了满足预检制造源码、确认或测量证据。
- 建议下游验证金标全部通过且硬门槛通过、A模型/B模型可正常评分、无取证异常。等价表示/局部缺陷用例属于开发回归建议，不增加下游正式验收样本。原下游时限为单条900s、单份3000s、整任务3300s；能力和时限最终以实际仓库及产线为准。上游不写评分器、运行生产VM或发布。

## 内部 handoff.json

与 eligibility、rubric（可以是草案文件名）、review 同目录。以下角色键和原始证据路径仅用于内部接口，按材料映射对应 A模型/B模型，不交付给专家；解释检查结果时遵守入口匿名规则。所有哈希为实际文件字节的 SHA256；任何证据改判或文件改动后重查并刷新相关记录。每个 Rubric ID 有一条记录；`point_ids` 引用已确认、已采纳且两边状态明确的准入候选ID（包括共同成功及反向优势），非候选补全项可用空列表。允许合理合并/拆分，程序只检映射覆盖，不代替语义覆盖检查或重复计分审查。

```json
{
  "schema_version": 1,
  "task_id": "当前题目ID",
  "input_sha256": {"eligibility": "实际哈希", "rubric": "实际哈希", "review": "实际哈希"},
  "items": {
    "r1": {
      "point_ids": ["p1"],
      "object": "题目要求的交付对象",
      "condition": "对象应满足的任务关系或约束",
      "boundary": "相同的通过/失败边界及允许差异",
      "evidence": [
        {"role":"gold","status":"observed","file":"evidence/gold.txt","locator":"对应对象或区域","observation":"真实观察"},
        {"role":"sota","status":"observed","file":"evidence/sota.txt","locator":"对应对象或区域","observation":"真实观察"},
        {"role":"seed","status":"unknown","file":"","locator":"","observation":"具体缺证原因"}
      ],
      "representations": ["合法表示或不适用原因"],
      "candidate_method": "如何定位对象、取证、比较；不宣称已实现",
      "capability": {"status":"documented_unverified","source":"下游文档路径与归档版本；本题接口未核实","file":"","locator":""},
      "tolerance": {"status":"requires_calibration","basis":"候选容差与待确认依据"},
      "blockers": ["待下游确认的具体工具或判法缺口"]
    }
  }
}
```

示例仅说明结构。实际 evidence 文件必须在会话内存在、实读并可追溯；role 可为 gold/sota/seed/query/input，每项至少记录前三种角色的证据状态。status 为 observed/unknown/not_produced；后者仅适用于实际未交付的模型，文件引用原始记录。unknown 不伪造文件。capability 为 verified/documented_unverified/unknown；verified 需要会话内真实版本化源码或检查记录及 locator，其他两类必须与 review 中 unknown/false 一致。tolerance 为 explicit/expert_confirmed/not_applicable/requires_calibration，basis 始终写依据。blockers 无缺口时为 []。

```text
python -B -X utf8 <skill-dir>/scripts/check_handoff.py <work-dir>/eligibility.json <work-dir>/rubric.draft.json <work-dir>/review.json <work-dir>/handoff.json
```

默认同时校验同目录 reference.json，REFERENCE_CONFLICT / REFERENCE_BLOCKED 为金标冲突或缺证，禁止正式交付。状态：INELIGIBLE / ELIGIBILITY_BLOCKED（业务未通过）；IMPLEMENTATION_FAIL（已知Rubric预检失败）、IMPLEMENTATION_BLOCKED（业务已过但仍有未核实方法/证据/容差）、INVALID_HANDOFF（记录无效或陈旧）、READY_FOR_EVALUATOR（声明层就绪，可以进入下游实现，不是评分器验收）。退出码0仅对应最后一种，1为已知不合格或预检失败，2为阻塞。业务状态独立保留。缺工具时交接具体草案和缺口，不用“题目不合格”代替。正式交付前可将草案更名为 rubric.json（字节不变）再跑一次检查。

下游实际反馈以 Rubric ID 定位对象识别、取证、容差、判法或执行缺口；上游只在评价标准本身确有问题时修订，涉及准入证据变化重新确认7+3。不要因下游取证缺陷或目标分数擅改标准、权重或准入数量。
