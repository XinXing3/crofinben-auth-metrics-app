* [ ] 数据库中存在 `llm_models` 表，且包含 `Baichuan-7B` 初始化记录

* [ ] 导入批次可关联 leaderboard/task/dataset/model，并在导入失败时记录 error\_msg

* [ ] results 文本解析器可正确解析 Markdown 表格，且支持 Task 列留空沿用规则

* [ ] 文本片段（results.txt#L52-59）可解析出 acc/f1/macro\_f1/mcc 的数值结果

* [ ] `POST /api/import/json` 支持上传 FilACL18.json（dry\_run 与非 dry\_run 均可用）

* [ ] 组合导入时 results 文本优先作为入榜聚合指标来源，JSON 作为样本级追溯数据

* [ ] 导入成功后可通过导入历史接口查询到批次记录与状态

