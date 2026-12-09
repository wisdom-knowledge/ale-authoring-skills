# 7+3 准入与内部记录

固定 A/B 身份；至少7个 A模型做到、B模型未做到的独立有效点，同时至少3个双方未做到的独立有效点。GSB 不参与计数。每点必须有 Query/Input 依据、实质质量意义、同一标准下的实际证据及专家确认。不要把同一根因引起的不可独立判断的派生缺陷拆成多个点。先由助手发现差异，再请专家确认、纠正、补充。专家无需填表。专家沉默、模型自评或合成数据不算确认；标准或证据变更后重新确认。

## 内部记录

在本次会话目录维护 `eligibility.json`。task_id 必须与 `rubric-materials.json` 一致，使用宿主明确提供的任务标识；无则使用本次唯一标识。内部沿用 `sota`（A模型）、`seed`（B模型）键和原证据路径，不改脚本计数方向。下面仅演示内部结构，不是实际确认，也不交给专家；脚本诊断须按入口匿名规则转述必要状态。

```json
{
  "task_id": "本次任务标识",
  "outputs": {"sota": "provided", "seed": "provided"},
  "review_complete": false,
  "review_note": "记录已研判范围、剩余疑点或充分研判结束的依据",
  "points": [
    {
      "id": "p1",
      "criterion": "交付表包含题面明确要求的总计行，允许合理布局",
      "independence_key": "summary.total_row",
      "basis": [
        {"source": "query", "file": "prompt.txt", "locator": "第1条", "quote": "必须提供总计行", "justification": "直接要求总计行"}
      ],
      "sota": {"state": "pass", "kind": "artifact", "file": "files/sota_output/001-summary.csv", "locator": "最后一行", "observation": "已实读，存在总计行"},
      "seed": {"state": "fail", "kind": "artifact", "file": "files/seed_output/001-summary.csv", "locator": "完整表格", "observation": "已实读全表，缺总计行"},
      "expert_confirmation": {"status": "pending", "note": "尚未询问专家"},
      "disposition": "pending",
      "reason": "独立的明确交付要求，待确认"
    }
  ]
}
```

- outputs 为 provided / not_produced / unknown，对应实际获得产物、明确未交付、读取障碍。与 `rubric-materials.json` 保持一致；解决障碍后据事实更新。直接材料的未交付须有明确原始声明，不能从未上传推断。
- id 唯一；independence_key 是语义独立检查单位，不是为凑数分配的流水号。语义重复项合并并说明目标点。disposition 为 accepted / pending / merged / excluded。只有 accepted 且专家确认、来源与两边证据通过声明检查的确定状态项计数。
- basis 同 review.json 单项，至少一条实际 Query/Input 引文；路径为会话相对路径，引文必须存在。不可伪造提取文本。
- state 为 pass / fail / unknown；已确定状态 kind 为 artifact / trace / empty_output，文件为本会话真实材料或可追溯的实读证据，填写具体 locator 和 observation。核对角色、实读范围与事实。trace 只证明可由过程证实的要求；不能用日志自述替代成品。empty_output 仅在明确未交付、且该独立要求必须在最终交付实现时可记 fail，引用宿主提供的原始记录或直接输入声明；不得批量派生全失败。unknown 使用 kind=unknown，file/locator 可为空，observation 写原因。
- expert_confirmation.status 为 confirmed / pending / rejected，note 保留实际确认或否决依据。只有专家实际确认才填 confirmed。待确认项标 pending；未知状态不计数。
- review_complete 表示充分研判且无须进一步补充影响准入的证据，不是对话结束的同义词。review_note 说明覆盖及缺口。

## 执行

```text
python -B -X utf8 <skill-dir>/scripts/check_eligibility.py <session-dir>/eligibility.json
```

PASS / 0：原双边两门槛均达到；另须通过 [金标验收](reference-check.md) 的候选阶段才能正式生成 Rubric。FAIL / 1：充分研判结束、无未决点且任一门槛不足。BLOCKED / 2：数量不足且尚未充分研判或有未决点/产物状态未知，或记录/证据缺失、不合法。反向优势、共同成功分别统计，不抵消缺口。

正式交付前运行 V4 交接检查（含金标复核）（见 evaluator-handoff.md）；工程阻塞不更改业务准入结果。助手另核对正式 Rubric 对所有有效准入点的实质覆盖、完整题意及合理替代解法；允许合适的合并，但不得丢失质量维度。证据变更或专家改判后重新运行。旧 check_rubric.py 的 PASS_DRAFT 不表示准入通过。

脚本检查声明结构、证据文件存在、引文存在、固定角色计数、明确重复键/文本及材料映射状态一致性；无法独立证明语义重复、证据真伪、实际专家身份或评分器效果。这些必须由助手与专家核实，不凭脚本 PASS 推导真实分数或金标满分。
