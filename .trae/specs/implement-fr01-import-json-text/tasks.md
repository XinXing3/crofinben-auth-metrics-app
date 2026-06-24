# Tasks
- [ ] 1. 数据库结构：新增大模型表并扩展导入相关表
  - [ ] 1.1 新增 `llm_models` 表（name/params/release_date/cost_description）
  - [ ] 1.2 为 `import_batches` 增加关联字段：leaderboard_id/task_id/dataset_id/llm_model_id/import_mode
  - [ ] 1.3 设计并新增样本级入库表（如 `imported_samples`），可存储 `doc_id/prompt/logit/truth/raw_json`
  - [ ] 1.4 更新 `database/schema.sql` 与必要的迁移执行方式（沿用当前项目 SQL 执行方式）

- [ ] 2. 种子数据：补齐 FilACL18 测试所需基础数据
  - [ ] 2.1 增加语言：菲力宾语
  - [ ] 2.2 增加数据集：FilACL18（语言=菲力宾语），并确保与任务 FinSP 可关联
  - [ ] 2.3 增加指标：acc/f1/macro_f1/mcc（若沿用现有指标表，需补齐这些 metric_name）
  - [ ] 2.4 初始化大模型：Baichuan-7B（params=7B；release_date 可为空；cost_description 可为空）

- [ ] 3. 解析器：实现 results 文本（Markdown 表格）解析
  - [ ] 3.1 支持 Task 列“留空沿用上一条 Task”的规则
  - [ ] 3.2 解析 Metric/Value 为 float；忽略 `±`、Stderr 等列
  - [ ] 3.3 提供“按 Task 选择一段结果”的能力（默认取首段/或由调用方传入 task_key）

- [ ] 4. 导入服务：实现 FR-01 的导入主流程（最小可用）
  - [ ] 4.1 JSON 样本级导入：读取 `FilACL18.json` 结构并写入样本表（支持 dry_run）
  - [ ] 4.2 文本聚合导入：从 results 文本解析 acc/f1/macro_f1/mcc 并写入 `model_results`（支持 dry_run）
  - [ ] 4.3 组合导入：同一次请求既入样本明细也入聚合指标（results.txt 文本优先作为入榜指标）
  - [ ] 4.4 批次记录：成功/失败状态、错误信息与 file_hash 记录完整

- [ ] 5. 接口层：扩展导入 API 参数与返回
  - [ ] 5.1 `POST /api/import/json` 支持 multipart + 表单元数据（leaderboard/task/dataset/model/results_text/dry_run）
  - [ ] 5.2 新增 `POST /api/import/text`（或等价接口）用于仅文本导入与预检查
  - [ ] 5.3 返回结构统一：batch_no、导入条数（samples_count/metrics_count）、解析到的聚合指标

- [ ] 6. 测试：先完成 FilACL18 的 JSON 导入测试与文本解析测试
  - [ ] 6.1 增加/更新测试脚本，上传 `Results_json/SEA/Baichuan-7B/FilACL18.json`
  - [ ] 6.2 测试提交 `results.txt#L52-59` 片段可解析出 acc/f1/macro_f1/mcc
  - [ ] 6.3 验证 dry_run 不入库；非 dry_run 入库并可在 history/结果表中查询到

# Task Dependencies
- 4 depends on 1
- 5 depends on 3 and 4
- 6 depends on 2 and 5

