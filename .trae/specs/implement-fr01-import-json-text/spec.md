# FR-01 文件导入（JSON + 结果文本解析）Spec

## Why
当前系统依赖固定目录扫描与人工整理指标，缺少“用户上传/提交结果即可入库并更新排行榜”的标准入口与可追溯批次记录，需要补齐 FR-01 文件导入能力以支持后续自动排序与可视化刷新。

## What Changes
- 新增大模型实体与初始化数据：建立 `llm_models` 数据结构，并初始化 `Baichuan-7B`。
- 增强导入批次与结果入库：导入记录与结果数据需要关联到用户的 `leaderboard`、已创建的 `task` 与 `dataset`，支持追溯与后续计算。
- 增加“JSON + 结果文本”组合导入：开源模型支持上传样本级 JSON，同时提交一段 `results.txt` 的 Markdown 表格文本作为聚合指标来源。
- 增加“仅结果文本”导入：闭源模型或无样本明细时，仅提交 results 文本即可入榜。
- 支持预检查（dry-run）：只校验/解析不入库，返回可操作的错误信息。
- 解析器能力：实现 results.txt Markdown 表格解析，支持 Task 列“首行给出、后续留空沿用上一条 Task”的规则。
- 首个验收用例：以 `FilACL18.json` 为样本级 JSON 导入测试，以用户提供的 `results.txt#L52-59` 片段作为文本解析测试样例。

## Impact
- Affected specs: FR-01 文件导入（JSON/文本；预检查；批次留痕）
- Affected code:
  - 后端：`backend/src/routes/import_route.py`、`backend/src/services/import_service.py`
  - 模型：`backend/src/models/*`（新增/扩展模型）
  - 数据库：`database/schema.sql`、`database/seed.sql`
  - 测试：`test/test_api.py` 或新增对应导入测试脚本

## ADDED Requirements
### Requirement: 大模型数据结构
系统 SHALL 提供“大模型”数据结构，用于导入与展示。

- 字段：
  - `name`（唯一）
  - `params`（参数规模/描述，如 “7B”）
  - `release_date`（发行时间，可为空）
  - `cost_description`（费用描述，可为空）

#### Scenario: 初始化 Baichuan-7B
- **WHEN** 系统执行初始化脚本/种子数据
- **THEN** 数据库中存在 `Baichuan-7B` 的模型记录，且可被导入流程引用

### Requirement: 导入结果批次（Import Batch）
系统 SHALL 为每次导入创建一条批次记录，以支持追溯、错误报告与后续回滚能力的基础数据。

- 批次记录至少包含：
  - `batch_no`、`upload_time`、`uploader`
  - `file_name`、`file_hash`
  - `status`（success/failed/pending）
  - `error_msg`
  - 关联信息：`leaderboard_id`、`task_id`、`dataset_id`、`llm_model_id`
  - `import_mode`（json_only / text_only / combo）

#### Scenario: 预检查（dry-run）
- **WHEN** 用户以 `dry_run=true` 提交导入
- **THEN** 服务返回解析结果与校验信息，但不写入任何批次与结果数据

### Requirement: results.txt 文本解析与聚合结果入库
系统 SHALL 支持从用户提交的 results 文本中解析出聚合指标，并写入结果表用于排名。

#### Scenario: 解析用户提供的文本片段
- **GIVEN** 用户提交的文本符合 Markdown 表格最小格式（包含表头与 Value 列）
- **WHEN** 系统解析 `results.txt#L52-59` 类型片段
- **THEN** 输出至少包含：`acc`、`f1`、`macro_f1`、`mcc` 的数值（忽略或保留 `missing` 但不作为主指标）

### Requirement: JSON 样本级数据导入（FilACL18）
系统 SHALL 支持导入样本级 JSON（列表结构），并将样本级数据与导入批次关联，以支持后续“样本级查询与追溯”能力。

#### Scenario: FilACL18.json 导入（样本级）
- **GIVEN** 用户选择任务 `FinSP`、数据集 `FilACL18`、语言 `菲力宾语`
- **WHEN** 用户上传 `Results_json/SEA/Baichuan-7B/FilACL18.json`
- **THEN** 系统保存样本级记录（至少包含 `doc_id/prompt_0/logit_0/truth` 与原始指标字段），并返回导入成功与样本条数

## MODIFIED Requirements
### Requirement: 现有 /api/import/json 行为
当前实现仅支持上传 JSON 且从简化字段中提取指标。系统 SHALL 改为支持以下输入并提供更严格的校验：

- 输入：
  - `file`：JSON 文件（必填，multipart）
  - `leaderboard_id`：目标排行榜（必填）
  - `task_name` 或 `task_id`：目标任务（必填）
  - `dataset_name` 或 `dataset_id`：目标数据集（必填）
  - `model_name` 或 `llm_model_id`：模型标识（必填）
  - `results_text`：聚合指标文本（可选；用于 combo 模式）
  - `dry_run`：预检查（可选，默认 false）

**BREAKING**：接口将不再接受“缺少上下文元数据”的导入请求（或在缺省情况下进入失败并返回可操作提示）。

## REMOVED Requirements
### Requirement: 仅靠 JSON 文件内部字段推断 task/dataset/model
**Reason**：真实业务流程中任务/数据集/模型来源于用户选择与系统配置，且 JSON 样本级文件不包含稳定的聚合元信息。
**Migration**：调用方在上传时显式传递 `leaderboard_id/task/dataset/model`，系统侧通过名称或 ID 解析到数据库实体。 

