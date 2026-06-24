<template>
  <div class="page">
    <div class="head">
      <div>
        <h1>{{ leaderboard ? leaderboard.name : '排行榜' }}</h1>
        <div class="small" v-if="leaderboard">{{ leaderboard.description || '' }}</div>
      </div>
      <div class="head-actions">
        <button @click="goBack">返回工作台</button>
        <button type="button" @click="workflowOpen = true">导入/更新</button>
        <button type="button" @click="openDeleteModal">删除</button>
        <button :disabled="loading" @click="refreshAll">{{ loading ? '刷新中...' : '刷新' }}</button>
      </div>
    </div>

    <div v-if="error" class="error">{{ error }}</div>

    <div class="section-tabs">
      <button
        type="button"
        class="section-tab"
        :class="{ active: topSection === 'main' }"
        @click="setTopSection('main')"
      >
        主界面
      </button>
      <button
        type="button"
        class="section-tab"
        :class="{ active: topSection === 'language' }"
        @click="setTopSection('language')"
      >
        语言
      </button>
      <button
        type="button"
        class="section-tab"
        :class="{ active: topSection === 'task_type' }"
        @click="setTopSection('task_type')"
      >
        任务类型
      </button>
    </div>

    <div v-show="topSection === 'main'" class="section">
    <div class="card tall">
      <div class="head-row">
        <h2>全数据集 × 全模型雷达图（{{ overviewMetric }}）</h2>
        <div class="chart-actions">
          <button type="button" @click="exportMainRadarImage">导出图像</button>
          <button type="button" @click="exportMainRadarCsv">导出结果</button>
        </div>
      </div>
      <div class="form-grid bar-controls">
        <label>
          指标
          <select v-model="overviewMetric">
            <option v-for="m in overviewMetricOptions" :key="`radar-m-${m}`" :value="m">{{ m }}</option>
          </select>
        </label>
      </div>
      <div class="chart-wrap">
        <canvas ref="radarCanvas"></canvas>
      </div>
    </div>

    <div class="card tall">
      <div class="head-row">
        <h2>条形图</h2>
      </div>

      <div class="viz-tabs">
        <button
          v-for="t in vizTabs"
          :key="t.key"
          type="button"
          class="viz-tab"
          :class="{ active: vizTab === t.key }"
          @click="selectVizTab(t.key)"
        >
          {{ t.label }}
        </button>
      </div>

      <div v-show="vizTab === 'overall'">
        <div class="form-grid bar-controls">
          <label>
            模型排序
            <select v-model="barSort">
              <option value="value_desc">按值降序</option>
              <option value="value_asc">按值升序</option>
              <option value="name_asc">按名称 A-Z</option>
              <option value="name_desc">按名称 Z-A</option>
            </select>
          </label>
        </div>
        <div class="chart-actions chart-actions-standalone">
          <button type="button" @click="exportMainBarImage">导出图像</button>
          <button type="button" @click="exportMainBarCsv">导出结果</button>
        </div>
        <div class="chart-wrap" :style="{ height: overallBarHeight }">
          <canvas ref="barCanvas"></canvas>
        </div>
      </div>

      <div v-show="vizTab !== 'overall'">
        <div class="form-grid bar-controls">
          <label>
            指标（包含 avg）
            <select v-model="taskBarMetric" :disabled="vizLoading || !taskBarMetricOptions.length">
              <option v-for="m in taskBarMetricOptions" :key="`task-m-${m}`" :value="m">{{ m }}</option>
            </select>
          </label>
        </div>

        <div class="small" v-if="vizLoading">加载中...</div>
        <div class="small" v-else-if="!vizTaskDatasets.length">当前任务下暂无数据集</div>

        <div class="viz-grid">
          <div v-for="ds in vizTaskDatasets" :key="`viz-ds-${ds.id}`" class="subcard">
            <div class="subcard-title-row">
              <div class="subcard-title">{{ ds.name }}（{{ taskBarMetric }}）</div>
              <div class="chart-actions">
                <button type="button" @click="exportVizDatasetImage(ds.id, ds.name)">导出图像</button>
                <button type="button" @click="exportVizDatasetCsv(ds.id, ds.name)">导出结果</button>
              </div>
            </div>
            <div class="chart-wrap" :style="{ height: vizDatasetHeight(ds.id) }">
              <canvas :ref="(el) => setVizDatasetCanvas(ds.id, el)"></canvas>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="head-row">
        <h2>JSON 对比（按 prompt）</h2>
        <div class="head-actions">
          <button :disabled="importingAllJson" @click="importAllJsonLibrary">
            {{ importingAllJson ? '索引中...' : '索引本地 Results_json' }}
          </button>
        </div>
      </div>

      <div class="form-grid">
        <label>
          数据集
          <select v-model="jsonCompareDatasetKey">
            <option value="">请选择</option>
            <option v-for="d in overviewDatasets" :key="`jc-ds-${d.id}`" :value="d.name">{{ d.name }}</option>
          </select>
        </label>
        <label>
          查询字段
          <select v-model="jsonCompareQueryField">
            <option value="prompt_0">prompt_0</option>
            <option value="truth">truth</option>
            <option value="doc_id">doc_id</option>
          </select>
        </label>
        <button :disabled="queryingJsonCompare || !jsonCompareDatasetKey" @click="runJsonCompare">
          {{ queryingJsonCompare ? '查询中...' : '生成对比表格' }}
        </button>
      </div>

      <div class="form-grid">
        <label class="full">
          prompt（子串匹配）
          <input v-model="jsonCompareQueryText" placeholder="可输入或从示例选择" />
        </label>
      </div>

      <div class="form-grid">
        <label class="full">
          prompt 示例
          <select v-model="jsonCompareSelectedExample" :disabled="!jsonComparePromptExamples.length || !jsonCompareDatasetKey">
            <option value="">请选择</option>
            <option v-for="p in jsonComparePromptExamples" :key="`jc-p-${p}`" :value="p">{{ p }}</option>
          </select>
        </label>
      </div>

      <div class="small" v-if="jsonCompareMessage">{{ jsonCompareMessage }}</div>

      <div class="table-wrap" v-if="jsonCompareColumns.length">
        <table class="table">
          <thead>
            <tr>
              <th v-for="c in jsonCompareColumns" :key="`jc-col-${c}`">{{ c }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, idx) in jsonCompareRows" :key="`jc-row-${idx}`">
              <td v-for="c in jsonCompareColumns" :key="`jc-cell-${idx}-${c}`">{{ r[c] }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <div class="head-row">
        <h2>模型汇总表（Overall）</h2>
      </div>
      <div class="small" v-if="modelSummaryMessage">{{ modelSummaryMessage }}</div>
      <div class="small" v-if="modelSummaryLoading">加载中...</div>
      <div class="table-wrap" v-if="modelSummaryRows.length">
        <table class="table">
          <thead>
            <tr>
              <th>排名</th>
              <th>模型名称</th>
              <th>开源/闭源</th>
              <th>参数量</th>
              <th>总分(avg均值)</th>
              <th>任务数</th>
              <th>数据集数</th>
              <th>发布日期</th>
              <th>面向对象</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in modelSummaryRows" :key="`ms-${r.model_id}`">
              <td>{{ r.rank }}</td>
              <td>{{ r.model_name }}</td>
              <td>{{ r.is_open_source === null ? '未知' : (r.is_open_source ? '开源' : '闭源') }}</td>
              <td>{{ r.params || '' }}</td>
              <td>{{ r.overall === null || r.overall === undefined ? '' : Number(r.overall).toFixed(4) }}</td>
              <td>{{ r.tasks_count }}</td>
              <td>{{ r.datasets_count }}</td>
              <td>{{ r.release_date || '' }}</td>
              <td>{{ r.object_oriented || '' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    </div>

    <div v-show="topSection === 'language'" class="section">
      <div class="card tall">
        <h2>语言维度聚合可视化（{{ overviewMetric }}）</h2>
        <div class="form-grid bar-controls">
          <label>
            指标
            <select v-model="overviewMetric">
              <option v-for="m in overviewMetricOptions" :key="`lang-m-${m}`" :value="m">{{ m }}</option>
            </select>
          </label>
        </div>
        <!-- 拆掉 grid，直接上下排列 -->
        <div class="subcard">
          <div class="subcard-title-row">
            <div class="subcard-title">雷达图（按语言聚合）</div>
            <div class="chart-actions">
              <button type="button" @click="exportLanguageRadarImage">导出图像</button>
              <button type="button" @click="exportLanguageRadarCsv">导出结果</button>
            </div>
          </div>
          <div class="chart-wrap">
            <canvas ref="languageRadarCanvas"></canvas>
          </div>
        </div>

        <div class="subcard">
          <div class="subcard-title-row">
            <div class="subcard-title">条形图（Overall）</div>
            <div class="chart-actions">
              <button type="button" @click="exportLanguageBarImage">导出图像</button>
              <button type="button" @click="exportLanguageBarCsv">导出结果</button>
            </div>
          </div>
          <div class="chart-wrap" :style="{ height: languageBarHeight }">
            <canvas ref="languageBarCanvas"></canvas>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="head-row">
          <h2>语言</h2>
        </div>
        <div class="small">按 meta.datasets 展示数据集与语言</div>
        <div class="viz-grid">
          <div v-for="g in datasetLanguageGroups" :key="`lang-${g.language_id}`" class="subcard">
            <div class="subcard-title">{{ g.language_name }}（{{ g.datasets.length }}）</div>
            <div class="chip-row">
              <span class="chip" v-for="d in g.datasets" :key="`lang-ds-${g.language_id}-${d.id}`">{{ d.dataset_name }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-show="topSection === 'task_type'" class="section">
      <div class="card tall">
        <h2>任务类型维度聚合可视化（{{ overviewMetric }}）</h2>
        <div class="form-grid bar-controls">
          <label>
            指标
            <select v-model="overviewMetric">
              <option v-for="m in overviewMetricOptions" :key="`tt-m-${m}`" :value="m">{{ m }}</option>
            </select>
          </label>
        </div>
        
        <div class="subcard">
          <div class="subcard-title-row">
            <div class="subcard-title">雷达图（按任务类型聚合）</div>
            <div class="chart-actions">
              <button type="button" @click="exportTaskTypeRadarImage">导出图像</button>
              <button type="button" @click="exportTaskTypeRadarCsv">导出结果</button>
            </div>
          </div>
          <div class="chart-wrap">
            <canvas ref="taskTypeRadarCanvas"></canvas>
          </div>
        </div>

        <div class="subcard">
          <div class="subcard-title-row">
            <div class="subcard-title">条形图（Overall）</div>
            <div class="chart-actions">
              <button type="button" @click="exportTaskTypeBarImage">导出图像</button>
              <button type="button" @click="exportTaskTypeBarCsv">导出结果</button>
            </div>
          </div>
          <div class="chart-wrap" :style="{ height: taskTypeBarHeight }">
            <canvas ref="taskTypeBarCanvas"></canvas>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="head-row">
          <h2>任务类型</h2>
        </div>
        <div class="small">按 task_types 与 tasks 聚合展示</div>
        <div class="viz-grid">
          <div v-for="g in taskTypeGroups" :key="`tt-${g.task_type_id}`" class="subcard">
            <div class="subcard-title">{{ g.task_type_name }}（{{ g.tasks.length }}）</div>
            <div class="chip-row">
              <span class="chip" v-for="t in g.tasks" :key="`tt-task-${g.task_type_id}-${t.id}`">{{ t.task_name }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="workflowOpen" class="modal-mask">
      <div class="modal workflow-modal">
        <div class="head-row">
          <h2>导入/更新</h2>
          <div class="head-actions">
            <button type="button" @click="workflowOpen = false">关闭</button>
          </div>
        </div>

        <div class="workflow">
          <div class="step">
            <div class="step-title">1）任务类型 + 创建任务</div>

            <div class="form-grid">
              <label>
                任务类型
                <select v-model="taskTypeSelect" @change="onTaskTypeChange">
                  <option value="">请选择</option>
                  <option v-for="t in taskTypes" :key="t.id" :value="String(t.id)">{{ t.task_name }}</option>
                  <option value="__new__">+ 创建新任务类型</option>
                </select>
              </label>

              <label v-if="taskTypeSelect === '__new__'">
                新任务类型名称
                <input v-model="newTaskTypeName" placeholder="例如：CLS / REA / GEN" />
              </label>

              <button
                v-if="taskTypeSelect === '__new__'"
                :disabled="creatingTaskType || !newTaskTypeName.trim()"
                @click="createTaskType"
              >
                {{ creatingTaskType ? '创建中...' : '创建任务类型' }}
              </button>
            </div>

            <div class="form-grid">
              <label>
                任务名称
                <input v-model="newTaskName" placeholder="例如：FinSP" />
              </label>
              <button
                :disabled="creatingTask || !newTaskName.trim() || !effectiveTaskTypeId"
                @click="createTask"
              >
                {{ creatingTask ? '创建中...' : '创建任务' }}
              </button>
            </div>
          </div>

          <div class="step">
            <div class="step-title">2）点任务 → 创建多个数据集</div>

            <div class="form-grid">
              <label>
                选择任务
                <select v-model="selectedTaskId" @change="loadTaskDatasets">
                  <option value="">请选择</option>
                  <option v-for="t in tasks" :key="t.id" :value="String(t.id)">{{ t.task_name }}</option>
                </select>
              </label>
            </div>

            <div class="form-grid" v-if="selectedTaskId">
              <label>
                添加数据集
                <select v-model="existingDatasetId" @change="onExistingDatasetChange">
                  <option value="">请选择</option>
                  <option v-for="d in meta.datasets" :key="d.id" :value="String(d.id)">
                    {{ d.dataset_name }}
                  </option>
                  <option value="__new__">+ 创建新数据集</option>
                </select>
              </label>

              <label v-if="existingDatasetId === '__new__'">
                新数据集名称
                <input v-model="newDatasetName" placeholder="例如：ThaNA-2" />
              </label>

              <label v-if="existingDatasetId === '__new__'">
                语言
                <select v-model="newDatasetLanguageId">
                  <option value="">请选择语言</option>
                  <option v-for="lang in languages" :key="lang.id" :value="String(lang.id)">
                    {{ lang.language_name }}
                  </option>
                </select>
              </label>

              <button :disabled="addingDataset || !canAddDatasetToTask" @click="addExistingDatasetToTask">
                {{ addingDataset ? '添加中...' : '添加到任务' }}
              </button>
            </div>

            <div class="small" v-if="selectedTaskId">当前任务数据集：{{ taskDatasets.length }}</div>
            <div class="chip-row" v-if="taskDatasets.length">
              <span class="chip" v-for="d in taskDatasets" :key="`ds-${d.id}`">{{ d.dataset_name }}</span>
            </div>
          </div>

          <div class="step">
            <div class="step-title">3）导入（自动匹配数据池）</div>

            <div class="form-grid">
              <label>
                目标任务
                <select v-model="importTaskId">
                  <option value="">请选择</option>
                  <option v-for="t in tasks" :key="`import-task-${t.id}`" :value="String(t.id)">{{ t.task_name }}</option>
                </select>
              </label>

              <label>
                目标数据集
                <select v-model="importDatasetId">
                  <option value="">请选择</option>
                  <option v-for="d in importDatasetOptions" :key="`import-ds-${d.id}`" :value="String(d.id)">{{ d.dataset_name }}</option>
                </select>
              </label>

              <label>
                模型
                <select v-model="llmModelSelect" @change="onLlmModelChange">
                  <option value="">请选择</option>
                  <option v-for="m in llmModels" :key="m.id" :value="String(m.id)">{{ m.name }}</option>
                  <option value="__new__">+ 创建新模型</option>
                </select>
              </label>
            </div>

            <div class="form-grid" v-if="llmModelSelect === '__new__'">
              <label>
                新模型名称
                <input v-model="newModelName" placeholder="例如：Baichuan-7B" />
              </label>
              <button :disabled="creatingModel || !newModelName.trim()" @click="createModel">
                {{ creatingModel ? '创建中...' : '创建模型' }}
              </button>
            </div>

            <div class="head-row">
              <h3>{{ importContentTitle }}</h3>
              <div class="head-actions" v-if="hasDataPoolMatch && !overwriteImportMode">
                <label class="checkbox-inline">
                  <input type="checkbox" v-model="useDataPoolImport" />
                  数据池导入
                </label>
                <button type="button" :disabled="importing" @click="enableOverwriteImport">覆盖导入</button>
              </div>
            </div>

            <div class="small" v-if="dataPoolMatchLoading">正在查询数据池...</div>
            <div class="small" v-else-if="hasDataPoolMatch && !overwriteImportMode">已匹配数据池记录，当前内容只读。</div>

            <div class="form-grid">
              <label class="full">
                <textarea
                  v-model="resultsText"
                  rows="6"
                  :readonly="isResultsReadonly"
                  :placeholder="isResultsReadonly ? '已自动填充数据池评测结果（只读）' : '粘贴评测结果文本'"
                ></textarea>
              </label>
            </div>

            <div class="form-grid">
              <label>
                results_task_key（可选）
                <input v-model="resultsTaskKey" placeholder="例如：flare_fbp" />
              </label>
              <button
                :disabled="importing || !canStartImport"
                @click="startImportWithPrecheck"
              >
                {{ importing ? '导入中...' : '导入文本' }}
              </button>
            </div>

            <div class="step" v-if="showMetricConfigPanel">
              <div class="step-title">平均指标计算方式（写入 task_dataset_metric_configs）</div>
              <div class="small">
                检测到新任务/新数据集/新指标或未配置平均指标计算方式，请先配置后再导入。
              </div>
              <div class="small" v-if="pendingMetricNames.length">选择参与平均计算的指标（已选 {{ selectedMetricNames.length }} / {{ pendingMetricNames.length }}）</div>
              <div class="chip-row" v-if="pendingMetricNames.length">
                <button
                  type="button"
                  class="chip chip-toggle"
                  :class="{ off: !selectedMetricNames.includes(m) }"
                  v-for="m in pendingMetricNames"
                  :key="`cfg-m-${m}`"
                  @click="toggleMetricForAvg(m)"
                >
                  {{ m }}
                </button>
              </div>
              <div class="form-grid">
                <label>
                  聚合方式
                  <select v-model="configAggregationMethod">
                    <option value="average">平均</option>
                    <option value="weighted_average">权重</option>
                    <option value="custom_formula">自定义</option>
                  </select>
                </label>
                <button :disabled="savingMetricConfig || !canSaveMetricConfig" @click="saveMetricConfig">
                  {{ savingMetricConfig ? '保存中...' : '保存聚合配置' }}
                </button>
              </div>
              <div class="form-grid" v-if="configAggregationMethod === 'weighted_average'">
                <label v-for="m in selectedMetricNames" :key="`cfg-w-${m}`">
                  {{ m }} 权重
                  <input v-model="configWeights[m]" type="number" step="0.0001" min="0" />
                </label>
              </div>
              <div class="form-grid" v-if="configAggregationMethod === 'custom_formula'">
                <label class="full">
                  自定义公式
                  <input v-model="configAggregationFormula" placeholder="例如：(accuracy + f1 + macro_f1) / 3" />
                </label>
              </div>
              <div class="small" v-if="metricConfigMessage">{{ metricConfigMessage }}</div>
            </div>

            <div class="form-grid">
              <label class="full">
                JSON 文件本地路径（可选）
                <input v-model="jsonPath" placeholder="例如：D:\\ProgramData\\crofinben-auth-metrics-app\\Results_json\\SEA\\Baichuan-7B\\MayFPB.json" />
              </label>
              <button :disabled="importingJson || !canAttachJson" @click="attachJsonLocal">
                {{ importingJson ? '导入中...' : '导入JSON(本地路径)' }}
              </button>
            </div>

            <div class="step-title">4）JSON 查询（样本级）</div>
            <div class="form-grid">
              <label>
                查询字段
                <select v-model="jsonQueryField">
                  <option value="prompt_0">prompt_0</option>
                  <option value="truth">truth</option>
                  <option value="doc_id">doc_id</option>
                </select>
              </label>
              <label>
                查询内容（子串）
                <input v-model="jsonQueryText" placeholder="为空表示不筛选" />
              </label>
              <label>
                limit
                <input v-model="jsonLimit" type="number" min="0" />
              </label>
              <button :disabled="queryingJson || !canQueryJson" @click="runJsonQuery">
                {{ queryingJson ? '查询中...' : '查询JSON' }}
              </button>
            </div>

            <div class="small" v-if="jsonQueryMessage">{{ jsonQueryMessage }}</div>
            <div class="list" v-if="jsonRecords.length">
              <table class="table">
                <thead>
                  <tr>
                    <th v-for="c in jsonColumns" :key="`c-${c}`">{{ c }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(r, idx) in jsonRecords" :key="`r-${idx}`">
                    <td v-for="c in jsonColumns" :key="`r-${idx}-${c}`">{{ r[c] }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-if="deleteOpen" class="modal-mask">
      <div class="modal workflow-modal">
        <div class="head-row">
          <h2>删除</h2>
          <div class="head-actions">
            <button type="button" @click="deleteOpen = false">关闭</button>
          </div>
        </div>
        <div class="workflow">
          <div class="step">
            <div class="step-title">删除范围</div>
            <div class="small">
              删除规则：若删除的是用户创建导入（非数据池导入），会同时删除对应数据池记录和其他用户基于该数据池导入的数据；若删除的是数据池导入，仅删除当前导入。
            </div>

            <div class="form-grid">
              <label>
                任务
                <select v-model="deleteTaskId">
                  <option value="">请选择</option>
                  <option v-for="t in deleteTaskOptions" :key="`del-task-${t.id}`" :value="String(t.id)">{{ t.task_name }}</option>
                </select>
              </label>

              <label>
                数据集
                <select v-model="deleteDatasetId" :disabled="!deleteTaskId">
                  <option value="">请选择</option>
                  <option v-for="d in deleteDatasetOptions" :key="`del-ds-${d.id}`" :value="String(d.id)">{{ d.name }}</option>
                </select>
              </label>

              <label>
                模型
                <select v-model="deleteModelId" :disabled="!deleteTaskId || !deleteDatasetId">
                  <option value="">请选择</option>
                  <option v-for="m in deleteModelOptions" :key="`del-model-${m.id}`" :value="String(m.id)">{{ m.name }}</option>
                </select>
              </label>
            </div>

            <div class="form-grid">
              <button :disabled="deleting || !deleteTaskId" @click="deleteByScope('task')">
                {{ deleting ? '删除中...' : '删除任务' }}
              </button>
              <button :disabled="deleting || !deleteTaskId || !deleteDatasetId" @click="deleteByScope('task_dataset')">
                {{ deleting ? '删除中...' : '删除任务下数据集' }}
              </button>
              <button :disabled="deleting || !deleteTaskId || !deleteDatasetId || !deleteModelId" @click="deleteByScope('task_dataset_model')">
                {{ deleting ? '删除中...' : '删除任务-数据集-模型结果' }}
              </button>
            </div>

            <div class="small" v-if="deleteMessage">{{ deleteMessage }}</div>
          </div>
        </div>
      </div>
    </div>

  </div>
</template>

<script>
import axios from 'axios';
import {
  BarController,
  BarElement,
  CategoryScale,
  Chart,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  RadarController,
  RadialLinearScale,
  Tooltip,
} from 'chart.js';
import { computed, defineComponent, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';

Chart.register(
  BarController,
  BarElement,
  CategoryScale,
  LinearScale,
  Tooltip,
  Legend,
  RadarController,
  PointElement,
  LineElement,
  RadialLinearScale
);

Chart.defaults.color = '#e0e0e0';
Chart.defaults.borderColor = 'rgba(255, 255, 255, 0.12)';
Chart.defaults.plugins.legend.labels.color = '#e0e0e0';

export default defineComponent({
  name: 'LeaderboardHomeView',
  setup() {
    const router = useRouter();
    const route = useRoute();

    const leaderboardId = computed(() => String(route.params.id || ''));
    const leaderboard = ref(null);

    const normalizeTopSection = (v) => {
      const s = String(v || '').trim();
      if (s === 'language') return 'language';
      if (s === 'task_type') return 'task_type';
      return 'main';
    };
    const topSection = ref(normalizeTopSection(route.query.section));
    const syncTopSectionFromRoute = () => {
      topSection.value = normalizeTopSection(route.query.section);
    };
    const setTopSection = (key) => {
      const next = normalizeTopSection(key);
      topSection.value = next;
      router.replace({ query: { ...route.query, section: next } });
    };

    const error = ref('');
    const loading = ref(false);

    const overviewMetric = ref('avg');
    const overview = ref(null);

    const radarCanvas = ref(null);
    const barCanvas = ref(null);
    let radarChart = null;
    let barChart = null;

    const languageOverview = ref(null);
    const taskTypeOverview = ref(null);
    const languageRadarCanvas = ref(null);
    const languageBarCanvas = ref(null);
    const taskTypeRadarCanvas = ref(null);
    const taskTypeBarCanvas = ref(null);
    let languageRadarChart = null;
    let languageBarChart = null;
    let taskTypeRadarChart = null;
    let taskTypeBarChart = null;

    const barSort = ref('value_desc');

    const vizTab = ref('overall');
    const vizTasks = ref([]);
    const vizTaskDatasets = ref([]);
    const vizDatasetSeries = ref({});
    const vizLoading = ref(false);
    const vizDatasetCharts = {};
    const vizDatasetCanvasEls = {};
    const taskBarMetric = ref('avg');
    const taskBarMetricOptions = ref(['avg']);

    const overallBarBaseItems = ref([]);
    const overallBarCacheVersion = ref(0);
    const overallBarSortedCache = ref({});
    const logoImageCache = new Map();
    let logoUpdateScheduled = false;
    const BAR_LABEL_LEFT_PADDING = 260;
    const BAR_LABEL_ROW_HEIGHT = 24;
    const BAR_LABEL_LOGO_SIZE = 14;
    const BAR_LABEL_GAP = 8;
    const AI_FALLBACK_LOGO = require('../../figures/ai.png');

    const overallBarHeight = computed(() => {
      const n = Array.isArray(overallBarBaseItems.value) ? overallBarBaseItems.value.length : 0;
      return `${Math.max(560, n * 28 + 120)}px`;
    });
    const languageBarHeight = computed(() => {
      const items = (languageOverview.value && languageOverview.value.bar && Array.isArray(languageOverview.value.bar.items))
        ? languageOverview.value.bar.items
        : [];
      const n = items.length;
      return `${Math.max(520, n * 28 + 120)}px`;
    });
    const taskTypeBarHeight = computed(() => {
      const items = (taskTypeOverview.value && taskTypeOverview.value.bar && Array.isArray(taskTypeOverview.value.bar.items))
        ? taskTypeOverview.value.bar.items
        : [];
      const n = items.length;
      return `${Math.max(520, n * 28 + 120)}px`;
    });

    const brandLogoUrlByKey = {
      anthropic: 'https://cdn.simpleicons.org/anthropic/ffffff',
      openai: 'https://cdn.simpleicons.org/openai/ffffff',
      google: 'https://cdn.simpleicons.org/google/ffffff',
      meta: 'https://cdn.simpleicons.org/meta/ffffff',
      xai: 'https://cdn.simpleicons.org/x/ffffff',
      mistral: 'https://cdn.simpleicons.org/mistral/ffffff',
      tencent: 'https://cdn.simpleicons.org/tencentqq/ffffff',
      deepseek: 'https://www.google.com/s2/favicons?domain=deepseek.com&sz=128',
      alibaba: 'https://www.google.com/s2/favicons?domain=alibaba.com&sz=128',
      zhipu: 'https://www.google.com/s2/favicons?domain=bigmodel.cn&sz=128',
      moonshot: 'https://www.google.com/s2/favicons?domain=moonshot.cn&sz=128',
      baichuan: 'https://www.google.com/s2/favicons?domain=baichuan-ai.com&sz=128',
      bytedance: 'https://www.google.com/s2/favicons?domain=volcengine.com&sz=128',
      minimax: 'https://www.google.com/s2/favicons?domain=minimax.chat&sz=128',
      stepfun: 'https://www.google.com/s2/favicons?domain=stepfun.com&sz=128',
      iflytek: 'https://www.google.com/s2/favicons?domain=iflytek.com&sz=128',
    };

    const inferBrandKey = (modelName) => {
      const n = String(modelName || '').toLowerCase();
      if (!n) return '';
      if (n.includes('claude') || n.includes('anthropic')) return 'anthropic';
      if (n.includes('gpt') || n.includes('openai') || n.startsWith('o1') || n.startsWith('o3')) return 'openai';
      if (n.includes('gemini') || n.includes('google') || n.includes('palm')) return 'google';
      if (n.includes('llama') || n.includes('meta')) return 'meta';
      if (n.includes('grok') || n.includes('x.ai') || n.includes('xai')) return 'xai';
      if (n.includes('deepseek')) return 'deepseek';
      if (n.includes('qwen') || n.includes('tongyi') || n.includes('aliyun') || n.includes('alibaba')) return 'alibaba';
      if (n.includes('glm') || n.includes('zhipu') || n.includes('chatglm')) return 'zhipu';
      if (n.includes('kimi') || n.includes('moonshot')) return 'moonshot';
      if (n.includes('baichuan')) return 'baichuan';
      if (n.includes('mistral')) return 'mistral';
      if (n.includes('minimax')) return 'minimax';
      if (n.includes('step') && n.includes('flash')) return 'stepfun';
      if (n.includes('spark')) return 'iflytek';
      if (n.includes('mimo')) return 'iflytek';
      if (n.includes('doubao') || n.includes('bytedance') || n.includes('volc')) return 'bytedance';
      if (n.includes('hunyuan') || n.includes('tencent')) return 'tencent';
      return '';
    };

    const resolveDisplayLogoUrl = (modelName) => {
      // Priority 1: Use backend-provided `logo_src` if available (real HF Mirror avatars resolved by server)
      const dbUrl = (logoUrlByModelName.value || {})[String(modelName || '')];
      if (dbUrl) return dbUrl;

      // Priority 2: Fall back to brand logo mappings
      const key = inferBrandKey(modelName);
      if (key && brandLogoUrlByKey[key]) return brandLogoUrlByKey[key];

      // Default fallback: local asset under frontend/figures/ai.png
      return '/figures/ai.png';
    };

    const logoUrlByModelName = computed(() => {
      const out = {};
      for (const m of (llmModels.value || [])) {
        if (m && m.name) out[String(m.name)] = (m.logo_src || null);
      }
      return out;
    });

    const getLogoImage = (url) => {
      const raw = String(url || '').trim();
      const u = (raw === '/figures/ai.png') ? String(AI_FALLBACK_LOGO || '/figures/ai.png') : raw;
      if (!u) return null;
      const existing = logoImageCache.get(u);
      if (existing) return existing;
      const img = new Image();
      img.crossOrigin = 'anonymous';
      img.onerror = () => {
        const fallback = String(AI_FALLBACK_LOGO || '').trim();
        if (fallback && img.src !== fallback) {
          img.src = fallback;
        }
      };
      img.onload = () => {
        if (logoUpdateScheduled) return;
        logoUpdateScheduled = true;
        requestAnimationFrame(() => {
          logoUpdateScheduled = false;
          try { if (barChart) barChart.update(); } catch (e) {}
          try { if (languageBarChart) languageBarChart.update(); } catch (e) {}
          try { if (taskTypeBarChart) taskTypeBarChart.update(); } catch (e) {}
          try {
            for (const k of Object.keys(vizDatasetCharts)) {
              if (vizDatasetCharts[k]) vizDatasetCharts[k].update();
            }
          } catch (e) {}
        });
      };
      img.src = u;
      logoImageCache.set(u, img);
      return img;
    };

    const modelLogoPlugin = {
      id: 'modelLogoLabels',
      afterDraw(chart) {
        const y = chart && chart.scales && chart.scales.y;
        if (!y) return;
        const labels = (chart.data && chart.data.labels) || [];
        if (!Array.isArray(labels) || !labels.length) return;
        const ctx = chart.ctx;
        if (!ctx) return;

        const t = chartTheme();
        const left = Number(chart.chartArea?.left || 0);
        if (!(left > 8)) return;

        const logoSize = BAR_LABEL_LOGO_SIZE;
        const gap = BAR_LABEL_GAP;
        const frameX = 10;
        const frameSize = BAR_LABEL_ROW_HEIGHT;
        const xLogo = frameX + Math.max(0, (frameSize - logoSize) / 2);
        const xText = frameX + frameSize + gap;
        const maxTextWidth = Math.max(0, left - xText - 14);

        ctx.save();
        ctx.textBaseline = 'middle';
        ctx.textAlign = 'left';
        ctx.fillStyle = t.textMain;
        ctx.font = `700 ${Chart.defaults.font.size || 12}px ${Chart.defaults.font.family || 'sans-serif'}`;

        const ellipsis = '…';
        const roundRect = (x, y, w, h, r) => {
          const radius = Math.min(r, w / 2, h / 2);
          ctx.beginPath();
          ctx.moveTo(x + radius, y);
          ctx.arcTo(x + w, y, x + w, y + h, radius);
          ctx.arcTo(x + w, y + h, x, y + h, radius);
          ctx.arcTo(x, y + h, x, y, radius);
          ctx.arcTo(x, y, x + w, y, radius);
          ctx.closePath();
        };
        const fitText = (s) => {
          const raw = String(s || '');
          if (!maxTextWidth) return '';
          if (ctx.measureText(raw).width <= maxTextWidth) return raw;
          let out = raw;
          while (out.length > 1 && ctx.measureText(out + ellipsis).width > maxTextWidth) {
            out = out.slice(0, -1);
          }
          return out.length ? (out + ellipsis) : '';
        };

        // 👇 关键修复：用 chart 真实刻度位置，不再硬算行高
        for (let i = 0; i < labels.length; i += 1) {
          const name = String(labels[i] || '');
          const yy = y.getPixelForTick(i); // ✅ 这行是正确位置
          const badgeY = yy - frameSize / 2; 
          const badgeColor = modelColor(name);
          const brandUrl = resolveDisplayLogoUrl(name);

          // 背景色块
          ctx.save();
          roundRect(frameX, badgeY, frameSize, frameSize, 10);
          ctx.fillStyle = badgeColor.background;
          ctx.fill();
          ctx.lineWidth = 1;
          ctx.strokeStyle = badgeColor.border;
          ctx.stroke();
          ctx.restore();

          // Logo
          if (brandUrl) {
            const img = getLogoImage(brandUrl);
            if (img && img.complete && img.naturalWidth) {
              try {
                ctx.save();
                roundRect(xLogo - 1, yy - logoSize / 2 - 1, logoSize + 2, logoSize + 2, 3);
                ctx.clip();
                ctx.drawImage(img, xLogo, yy - logoSize / 2, logoSize, logoSize);
                ctx.restore();
              } catch (e) {}
            }
          }

          // 文字
          const text = fitText(name);
          if (text) {
            ctx.save();
            ctx.shadowColor = 'rgba(0,0,0,0.3)';
            ctx.shadowBlur = 4;
            ctx.fillText(text, xText, yy);
            ctx.shadowBlur = 0;
            ctx.restore();
          }
        }
        ctx.restore();
      },
    };

    const taskTypes = ref([]);
    const taskTypeSelect = ref('');
    const newTaskTypeName = ref('');
    const creatingTaskType = ref(false);

    const tasks = ref([]);
    const meta = ref({ datasets: [] });
    const languages = ref([]);
    const newTaskName = ref('');
    const creatingTask = ref(false);

    const selectedTaskId = ref('');
    const taskDatasets = ref([]);
    const existingDatasetId = ref('');
    const newDatasetName = ref('');
    const newDatasetLanguageId = ref('');
    const addingDataset = ref(false);

    const importTaskId = ref('');
    const importDatasetId = ref('');
    const llmModels = ref([]);
    const llmModelSelect = ref('');
    const newModelName = ref('');
    const creatingModel = ref(false);

    const resultsText = ref('');
    const resultsTaskKey = ref('');
    const importing = ref(false);
    const dataPoolMatchLoading = ref(false);
    const dataPoolMatchedEntry = ref(null);
    const useDataPoolImport = ref(false);
    const overwriteImportMode = ref(false);
    const showMetricConfigPanel = ref(false);
    const pendingMetricNames = ref([]);
    const selectedMetricNames = ref([]);
    const configAggregationMethod = ref('average');
    const configAggregationFormula = ref('');
    const configWeights = ref({});
    const savingMetricConfig = ref(false);
    const metricConfigMessage = ref('');
    const pendingConfigInfo = ref(null);

    const workflowOpen = ref(false);
    const deleteOpen = ref(false);
    const deleting = ref(false);
    const deleteMessage = ref('');
    const deleteTaskOptions = ref([]);
    const deleteTaskId = ref('');
    const deleteDatasetOptions = ref([]);
    const deleteDatasetId = ref('');
    const deleteModelOptions = ref([]);
    const deleteModelId = ref('');

    const jsonPath = ref('');
    const importingJson = ref(false);
    const jsonQueryField = ref('prompt_0');
    const jsonQueryText = ref('');
    const jsonLimit = ref(50);
    const queryingJson = ref(false);
    const jsonQueryMessage = ref('');
    const jsonColumns = ref([]);
    const jsonRecords = ref([]);

    const importingAllJson = ref(false);
    const jsonCompareDatasetKey = ref('');
    const jsonCompareQueryField = ref('prompt_0');
    const jsonCompareQueryText = ref('');
    const jsonComparePromptExamples = ref([]);
    const jsonCompareSelectedExample = ref('');
    const queryingJsonCompare = ref(false);
    const jsonCompareMessage = ref('');
    const jsonCompareColumns = ref([]);
    const jsonCompareRows = ref([]);

    const modelSummaryLoading = ref(false);
    const modelSummaryMessage = ref('');
    const modelSummaryRows = ref([]);

    const importDatasetOptions = computed(() => {
      const taskId = Number(importTaskId.value);
      if (!taskId) return meta.value.datasets || [];
      return taskDatasets.value || [];
    });

    const effectiveTaskTypeId = computed(() => {
      if (!taskTypeSelect.value) return '';
      if (taskTypeSelect.value === '__new__') return '';
      return taskTypeSelect.value;
    });

    const canStartImport = computed(() => {
      if (hasDataPoolMatch.value && !overwriteImportMode.value) {
        return (
          leaderboardId.value &&
          importTaskId.value &&
          importDatasetId.value &&
          llmModelSelect.value &&
          llmModelSelect.value !== '__new__' &&
          useDataPoolImport.value
        );
      }
      return (
        leaderboardId.value &&
        importTaskId.value &&
        importDatasetId.value &&
        llmModelSelect.value &&
        resultsText.value.trim() &&
        llmModelSelect.value !== '__new__'
      );
    });

    const hasDataPoolMatch = computed(() => !!(dataPoolMatchedEntry.value && dataPoolMatchedEntry.value.id));
    const isResultsReadonly = computed(() => hasDataPoolMatch.value && !overwriteImportMode.value);
    const importContentTitle = computed(() => (isResultsReadonly.value ? '数据池数据' : 'results.txt 文本'));

    const canAttachJson = computed(() => {
      return (
        leaderboardId.value &&
        importTaskId.value &&
        importDatasetId.value &&
        llmModelSelect.value &&
        llmModelSelect.value !== '__new__' &&
        jsonPath.value.trim()
      );
    });

    const canQueryJson = computed(() => {
      return (
        leaderboardId.value &&
        importTaskId.value &&
        importDatasetId.value &&
        llmModelSelect.value &&
        llmModelSelect.value !== '__new__'
      );
    });

    const canAddDatasetToTask = computed(() => {
      const tid = String(selectedTaskId.value || '').trim();
      const eid = String(existingDatasetId.value || '').trim();
      if (!tid || !eid) return false;
      if (eid !== '__new__') return true;
      const name = String(newDatasetName.value || '').trim();
      const lang = String(newDatasetLanguageId.value || '').trim();
      return !!name && !!lang;
    });

    const canSaveMetricConfig = computed(() => {
      if (!pendingMetricNames.value.length) return false;
      if (!selectedMetricNames.value.length) return false;
      if (configAggregationMethod.value === 'custom_formula') {
        return !!String(configAggregationFormula.value || '').trim();
      }
      if (configAggregationMethod.value === 'weighted_average') {
        for (const m of selectedMetricNames.value) {
          if (configWeights.value[m] === undefined || configWeights.value[m] === null || String(configWeights.value[m]).trim() === '') return false;
        }
      }
      return true;
    });

    const openDeleteModal = async () => {
      deleteOpen.value = true;
      deleteMessage.value = '';
      try {
        const resp = await axios.get(`/leaderboards/${leaderboardId.value}/tasks`);
        deleteTaskOptions.value = Array.isArray(resp.data) ? resp.data : [];
      } catch (e) {
        deleteTaskOptions.value = [];
        deleteMessage.value =
          (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载删除选项失败';
      }
    };

    const loadDeleteDatasets = async () => {
      deleteDatasetOptions.value = [];
      deleteDatasetId.value = '';
      deleteModelOptions.value = [];
      deleteModelId.value = '';
      if (!deleteTaskId.value) return;
      try {
        const resp = await axios.get(`/leaderboards/${leaderboardId.value}/tasks/${Number(deleteTaskId.value)}/datasets`);
        deleteDatasetOptions.value = (resp.data && resp.data.datasets) || [];
      } catch (e) {
        deleteMessage.value =
          (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载数据集失败';
      }
    };

    const loadDeleteModels = async () => {
      deleteModelOptions.value = [];
      deleteModelId.value = '';
      if (!deleteTaskId.value || !deleteDatasetId.value) return;
      try {
        const resp = await axios.get(
          `/leaderboards/${leaderboardId.value}/tasks/${Number(deleteTaskId.value)}/datasets/${Number(deleteDatasetId.value)}/models`
        );
        deleteModelOptions.value = (resp.data && resp.data.models) || [];
      } catch (e) {
        deleteMessage.value =
          (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载模型失败';
      }
    };

    const deleteByScope = async (scope) => {
      deleting.value = true;
      deleteMessage.value = '';
      try {
        const payload = {
          scope,
          task_id: deleteTaskId.value ? Number(deleteTaskId.value) : undefined,
          dataset_id: deleteDatasetId.value ? Number(deleteDatasetId.value) : undefined,
          llm_model_id: deleteModelId.value ? Number(deleteModelId.value) : undefined,
        };
        const resp = await axios.post(`/leaderboards/${leaderboardId.value}/delete_scope`, payload);
        const d = resp.data || {};
        deleteMessage.value = `删除完成：删除批次 ${d.deleted_count || 0}，级联删除 ${d.cascade_deleted_count || 0}，删除数据池记录 ${d.deleted_data_pool_entry_count || 0}`;
        popupImportMessage('success', deleteMessage.value);
        await refreshAll();
        await openDeleteModal();
      } catch (e) {
        const msg = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '删除失败';
        deleteMessage.value = msg;
        popupImportMessage('error', msg);
      } finally {
        deleting.value = false;
      }
    };

    const importAllJsonLibrary = async () => {
      importingAllJson.value = true;
      jsonCompareMessage.value = '';
      try {
        const resp = await axios.post('/json_library/import_all', { dry_run: false });
        const failed = (resp.data && resp.data.failed) || [];
        jsonCompareMessage.value = `索引完成：processed=${resp.data.processed_files} imported=${resp.data.imported_files} skipped=${resp.data.skipped_files} failed=${failed.length}`;
      } catch (e) {
        jsonCompareMessage.value =
          (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '索引失败';
      } finally {
        importingAllJson.value = false;
      }
    };

    const openMetricConfigPanel = (payload) => {
      const p = payload || {};
      pendingConfigInfo.value = p;
      showMetricConfigPanel.value = true;
      metricConfigMessage.value = '';

      const parsed = Array.isArray(p.parsed_metrics) && p.parsed_metrics.length ? p.parsed_metrics : [];
      const missing = Array.isArray(p.missing_metrics) && p.missing_metrics.length ? p.missing_metrics : [];
      const suggested = Array.isArray(p.suggested_metrics) && p.suggested_metrics.length ? p.suggested_metrics : [];

      pendingMetricNames.value = parsed.slice();
      selectedMetricNames.value = (suggested.length ? suggested : (missing.length ? missing : parsed)).slice();

      const method = p.current_method || p.suggested_method || 'average';
      configAggregationMethod.value = String(method);
      configAggregationFormula.value = p.current_formula || p.suggested_formula || '';
      configWeights.value = p.current_weights || {};
      for (const m of pendingMetricNames.value) {
        if (configWeights.value[m] === undefined) configWeights.value[m] = '';
      }
    };

    const toggleMetricForAvg = (metricName) => {
      const m = String(metricName || '').trim();
      if (!m) return;
      const list = selectedMetricNames.value.slice();
      const idx = list.indexOf(m);
      if (idx >= 0) list.splice(idx, 1);
      else list.push(m);
      selectedMetricNames.value = list;
    };

    const loadJsonComparePromptExamples = async () => {
      jsonComparePromptExamples.value = [];
      jsonCompareSelectedExample.value = '';
      if (!jsonCompareDatasetKey.value) return;
      try {
        const resp = await axios.get(`/leaderboards/${leaderboardId.value}/json_prompt_examples`, {
          params: {
            dataset_name: jsonCompareDatasetKey.value,
            limit: 20,
            per_model_limit: 5,
          },
        });
        jsonComparePromptExamples.value = (resp.data && resp.data.prompts) || [];
      } catch (e) {
        jsonComparePromptExamples.value = [];
      }
    };

    const runJsonCompare = async () => {
      queryingJsonCompare.value = true;
      jsonCompareMessage.value = '';
      jsonCompareColumns.value = [];
      jsonCompareRows.value = [];
      try {
        const resp = await axios.get(`/leaderboards/${leaderboardId.value}/json_compare`, {
          params: {
            dataset_name: jsonCompareDatasetKey.value,
            query_field: jsonCompareQueryField.value,
            query_text: jsonCompareQueryText.value,
          },
        });
        jsonCompareColumns.value = (resp.data && resp.data.columns) || [];
        jsonCompareRows.value = (resp.data && resp.data.rows) || [];
        jsonCompareMessage.value = `返回 ${jsonCompareRows.value.length} 行`;
      } catch (e) {
        jsonCompareMessage.value =
          (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '查询失败';
      } finally {
        queryingJsonCompare.value = false;
      }
    };

    const loadModelSummary = async () => {
      modelSummaryLoading.value = true;
      modelSummaryMessage.value = '';
      modelSummaryRows.value = [];
      try {
        const resp = await axios.get(`/leaderboards/${leaderboardId.value}/model_summary`, { params: { metric_name: 'avg' } });
        modelSummaryRows.value = (resp.data && resp.data.rows) || [];
        modelSummaryMessage.value = modelSummaryRows.value.length ? `共 ${modelSummaryRows.value.length} 个模型` : '暂无数据';
      } catch (e) {
        modelSummaryMessage.value =
          (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载失败';
      } finally {
        modelSummaryLoading.value = false;
      }
    };

    const overviewMetricOptions = computed(() => {
      const items = (meta.value && meta.value.metrics) || [];
      const set = new Set();
      set.add('avg');
      for (const m of items) {
        if (m && m.metric_name) set.add(String(m.metric_name));
      }
      const rest = Array.from(set).filter((x) => x !== 'avg').sort((a, b) => String(a).localeCompare(String(b)));
      return ['avg', ...rest];
    });

    const overviewDatasets = computed(() => {
      const ds = overview.value && overview.value.datasets;
      return Array.isArray(ds) ? ds : [];
    });

    const leaderboardDatasetIdSet = computed(() => {
      const set = new Set();
      for (const d of overviewDatasets.value || []) {
        if (d && d.id !== undefined && d.id !== null) set.add(String(d.id));
      }
      return set;
    });

    const datasetLanguageGroups = computed(() => {
      const listAll = (meta.value && meta.value.datasets) || [];
      const idSet = leaderboardDatasetIdSet.value;
      const list = idSet && idSet.size ? listAll.filter((d) => d && idSet.has(String(d.id))) : [];
      const langMap = {};
      for (const l of languages.value) {
        langMap[String(l.id)] = l.language_name;
      }

      const groups = {};
      for (const d of list) {
        if (!d) continue;
        const lid = d.dataset_language_id === null || d.dataset_language_id === undefined ? 'unknown' : String(d.dataset_language_id);
        if (!groups[lid]) groups[lid] = [];
        groups[lid].push(d);
      }
      const keys = Object.keys(groups).sort((a, b) => String(a).localeCompare(String(b)));
      return keys.map((k) => ({
        language_id: k,
        language_name: langMap[k] || (k === 'unknown' ? '未知' : `ID: ${k}`),
        datasets: groups[k].slice().sort((x, y) => String(x.dataset_name || '').localeCompare(String(y.dataset_name || ''))),
      }));
    });

    const leaderboardTaskIdSet = computed(() => {
      const set = new Set();
      for (const t of vizTasks.value || []) {
        if (t && t.id !== undefined && t.id !== null) set.add(String(t.id));
      }
      return set;
    });

    const taskTypeGroups = computed(() => {
      const types = Array.isArray(taskTypes.value) ? taskTypes.value : [];
      const typeNameById = {};
      for (const t of types) {
        if (!t || t.id === undefined || t.id === null) continue;
        typeNameById[String(t.id)] = String(t.task_name || `#${t.id}`);
      }
      const listAll = Array.isArray(tasks.value) ? tasks.value : [];
      const idSet = leaderboardTaskIdSet.value;
      const list = idSet && idSet.size ? listAll.filter((t) => t && idSet.has(String(t.id))) : [];
      const groups = {};
      for (const item of list) {
        if (!item) continue;
        const tid = item.task_type_id === null || item.task_type_id === undefined ? 'unknown' : String(item.task_type_id);
        if (!groups[tid]) groups[tid] = [];
        groups[tid].push(item);
      }
      const keys = Object.keys(groups).sort((a, b) => String(a).localeCompare(String(b)));
      return keys.map((k) => ({
        task_type_id: k,
        task_type_name: typeNameById[k] || (k === 'unknown' ? '未分类' : `#${k}`),
        tasks: groups[k].slice().sort((x, y) => String(x.task_name || '').localeCompare(String(y.task_name || ''))),
      }));
    });

    const modelTypeByName = computed(() => {
      const m = {};
      for (const item of llmModels.value || []) {
        if (!item || !item.name) continue;
        m[String(item.name)] = item.object_oriented || '';
      }
      return m;
    });

    const hash32 = (input) => {
      let h = 2166136261;
      const s = String(input || '');
      for (let i = 0; i < s.length; i += 1) {
        h ^= s.charCodeAt(i);
        h = Math.imul(h, 16777619);
      }
      return h >>> 0;
    };

    const clamp01 = (n) => {
      const x = Number(n);
      if (!Number.isFinite(x)) return 0;
      if (x < 0) return 0;
      if (x > 1) return 1;
      return x;
    };

    const hsla = (h, s, l, a) => {
      const hh = ((Number(h) % 360) + 360) % 360;
      const ss = Math.max(0, Math.min(100, Number(s)));
      const ll = Math.max(0, Math.min(100, Number(l)));
      const aa = clamp01(a);
      return `hsla(${hh}, ${ss}%, ${ll}%, ${aa})`;
    };

    const typeBaseHue = (type) => {
      const t = String(type || '').trim();
      if (t === '主流通用大语言模型') return 220;
      if (t === '面向低资源场景的通用大语言模型') return 150;
      if (t === '金融领域专用大语言模型') return 25;
      return 275;
    };

    const modelColor = (modelName) => {
      const name = String(modelName || '');
      const type = modelTypeByName.value[name] || '';
      const baseHue = typeBaseHue(type);
      const h1 = hash32(name);
      const h2 = hash32(`${name}|s`);
      const h3 = hash32(`${name}|l`);
      const hueOffset = (h1 % 61) - 30;
      const hue = baseHue + hueOffset;
      const sat = 82 + (h2 % 14);
      const light = 46 + (h3 % 12);
      return {
        background: hsla(hue, sat, light, 0.88),
        border: hsla(hue, sat, Math.max(18, light - 10), 1),
      };
    };

    const chartTheme = () => {
      const el = document && document.documentElement;
      if (!el || !window || !window.getComputedStyle) {
        return {
          textMain: '#ffffff',
          textMuted: '#e0e0e0',
          grid: 'rgba(255, 255, 255, 0.12)',
          gridSoft: 'rgba(255, 255, 255, 0.08)',
          tooltipBg: 'rgba(0, 0, 0, 0.92)',
        };
      }
      const cs = window.getComputedStyle(el);
      const textMain = (cs.getPropertyValue('--text-main') || '#ffffff').trim();
      const textMuted = (cs.getPropertyValue('--text-muted') || '#e0e0e0').trim();
      const border = (cs.getPropertyValue('--border') || 'rgba(255, 255, 255, 0.12)').trim();
      return {
        textMain,
        textMuted,
        grid: border || 'rgba(255, 255, 255, 0.12)',
        gridSoft: 'rgba(255, 255, 255, 0.08)',
        tooltipBg: 'rgba(0, 0, 0, 0.92)',
      };
    };

    const renderRadar = () => {
      if (!radarCanvas.value || !overview.value || !overview.value.radar) return;
      const ctx = radarCanvas.value.getContext('2d');
      if (!ctx) return;
      if (radarChart) radarChart.destroy();
      const t = chartTheme();

      const labels = overview.value.radar.labels || [];
      const series = overview.value.radar.series || [];
      const datasets = series.map((s) => {
        const c = modelColor(s.model_name);
        const data = Array.isArray(s.data) ? s.data.map((v) => (v === null || v === undefined ? 0 : Number(v))) : [];
        return {
          label: s.model_name,
          data,
          fill: false,
          borderColor: c.border,
          backgroundColor: 'transparent',
          pointBackgroundColor: c.border,
          pointBorderColor: c.border,
          pointRadius: 2,
          borderWidth: 1.2,
        };
      });

      radarChart = new Chart(ctx, {
        type: 'radar',
        data: { labels, datasets },
        options: {
          maintainAspectRatio: false,
          scales: {
            r: {
              beginAtZero: true,
              suggestedMax: 1,
              ticks: { backdropColor: 'transparent', color: t.textMuted },
              pointLabels: { color: t.textMuted },
              grid: { color: t.gridSoft },
              angleLines: { color: t.gridSoft },
            },
          },
          plugins: {
            legend: { position: 'right', labels: { color: t.textMuted } },
            tooltip: {
              backgroundColor: t.tooltipBg,
              titleColor: t.textMain,
              bodyColor: t.textMain,
              borderColor: t.grid,
              borderWidth: 1,
            },
          },
        },
      });
    };

    const renderBar = () => {
      if (!barCanvas.value || !overview.value || !overview.value.bar || !Array.isArray(overview.value.bar.items)) return;
      const ctx = barCanvas.value.getContext('2d');
      if (!ctx) return;
      const t = chartTheme();

      const cacheKey = String(barSort.value || 'value_desc');
      const cacheObj = overallBarSortedCache.value || {};
      let items = cacheObj[cacheKey];
      if (!items) {
        items = (overallBarBaseItems.value || []).slice();
        if (barSort.value === 'value_asc') items.sort((a, b) => Number(a.value ?? 0) - Number(b.value ?? 0));
        else if (barSort.value === 'name_asc') items.sort((a, b) => String(a.model_name).localeCompare(String(b.model_name)));
        else if (barSort.value === 'name_desc') items.sort((a, b) => String(b.model_name).localeCompare(String(a.model_name)));
        else items.sort((a, b) => Number(b.value ?? 0) - Number(a.value ?? 0));
        overallBarSortedCache.value = { ...cacheObj, [cacheKey]: items };
      }

      const labels = items.map((i) => i.model_name);
      const data = items.map((i) => (i.value === null || i.value === undefined ? 0 : Number(i.value)));
      const bgColors = labels.map((n) => modelColor(n).background);
      const borderColors = labels.map((n) => modelColor(n).border);

      if (barChart) {
        barChart.data.labels = labels;
        barChart.data.datasets[0].label = overviewMetric.value || 'overall';
        barChart.data.datasets[0].data = data;
        barChart.data.datasets[0].backgroundColor = bgColors;
        barChart.data.datasets[0].borderColor = borderColors;
        barChart.data.datasets[0].categoryPercentage = 0.9;
        barChart.data.datasets[0].barPercentage = 0.55;
        barChart.data.datasets[0].maxBarThickness = 14;
        barChart.data.datasets[0].barThickness = 12;
        barChart.options.scales.x.ticks.color = t.textMuted;
        barChart.options.scales.y.ticks.color = t.textMuted;
        barChart.options.scales.y.ticks.display = false;
        barChart.options.layout.padding.left = BAR_LABEL_LEFT_PADDING;
        barChart.options.scales.x.grid.color = t.gridSoft;
        barChart.options.scales.y.grid.color = t.gridSoft;
        barChart.update();
        return;
      }

      barChart = new Chart(ctx, {
          type: 'bar',
          data: {
            labels,
            datasets: [
              {
                label: overviewMetric.value || 'overall',
                data,
                backgroundColor: bgColors,
                borderColor: borderColors,
                borderWidth: 1,
                categoryPercentage: 0.9,
                barPercentage: 0.55,
                maxBarThickness: 14,
                barThickness: 12,
              },
            ],
          },
          plugins: [modelLogoPlugin],
          options: {
            maintainAspectRatio: false,
            indexAxis: 'y',
            layout: { padding: { left: BAR_LABEL_LEFT_PADDING } },
            plugins: {
              legend: { display: false },
              tooltip: {
                backgroundColor: t.tooltipBg,
                titleColor: t.textMain,
                bodyColor: t.textMain,
                borderColor: t.grid,
                borderWidth: 1,
              },
            },
            scales: {
              x: { beginAtZero: true, suggestedMax: 1, ticks: { color: t.textMuted }, grid: { color: t.gridSoft } },
              y: { beginAtZero: true, ticks: { display: false, color: t.textMuted }, grid: { color: t.gridSoft } },
            },
          },
        });
    };

    const renderLanguageRadar = () => {
      if (!languageRadarCanvas.value || !languageOverview.value || !languageOverview.value.radar) return;
      const ctx = languageRadarCanvas.value.getContext('2d');
      if (!ctx) return;
      if (languageRadarChart) languageRadarChart.destroy();
      const t = chartTheme();

      const labels = (languageOverview.value.radar && languageOverview.value.radar.labels) || [];
      const series = (languageOverview.value.radar && languageOverview.value.radar.series) || [];
      const datasets = (Array.isArray(series) ? series : []).map((s) => {
        const c = modelColor(s.model_name);
        const data = Array.isArray(s.data) ? s.data.map((v) => (v === null || v === undefined ? 0 : Number(v))) : [];
        return {
          label: s.model_name,
          data,
          fill: false,
          borderColor: c.border,
          backgroundColor: 'transparent',
          pointRadius: 2,
          borderWidth: 1.2,
        };
      });

      languageRadarChart = new Chart(ctx, {
        type: 'radar',
        data: { labels, datasets },
        options: {
          maintainAspectRatio: false,
          scales: {
            r: {
              beginAtZero: true,
              suggestedMax: 1,
              ticks: { backdropColor: 'transparent', color: t.textMuted },
              pointLabels: { color: t.textMuted },
              grid: { color: t.gridSoft },
              angleLines: { color: t.gridSoft },
            },
          },
          plugins: {
            legend: { position: 'right', labels: { color: t.textMuted } },
            tooltip: {
              backgroundColor: t.tooltipBg,
              titleColor: t.textMain,
              bodyColor: t.textMain,
              borderColor: t.grid,
              borderWidth: 1,
            },
          },
        },
      });
    };

    const renderLanguageBar = () => {
      if (!languageBarCanvas.value || !languageOverview.value || !languageOverview.value.bar || !Array.isArray(languageOverview.value.bar.items)) return;
      const ctx = languageBarCanvas.value.getContext('2d');
      if (!ctx) return;
      const t = chartTheme();

      const items = (languageOverview.value.bar.items || []).slice().sort((a, b) => Number(b.value ?? 0) - Number(a.value ?? 0));
      const labels = items.map((i) => i.model_name);
      const data = items.map((i) => (i.value === null || i.value === undefined ? 0 : Number(i.value)));
      const bgColors = labels.map((n) => modelColor(n).background);
      const borderColors = labels.map((n) => modelColor(n).border);

      if (languageBarChart) {
        languageBarChart.data.labels = labels;
        languageBarChart.data.datasets[0].label = overviewMetric.value || 'overall';
        languageBarChart.data.datasets[0].data = data;
        languageBarChart.data.datasets[0].backgroundColor = bgColors;
        languageBarChart.data.datasets[0].borderColor = borderColors;
        languageBarChart.data.datasets[0].categoryPercentage = 0.9;
        languageBarChart.data.datasets[0].barPercentage = 0.55;
        languageBarChart.data.datasets[0].maxBarThickness = 14;
        languageBarChart.data.datasets[0].barThickness = 12;
        languageBarChart.options.scales.x.ticks.color = t.textMuted;
        languageBarChart.options.scales.y.ticks.color = t.textMuted;
        languageBarChart.options.scales.y.ticks.display = false;
        languageBarChart.options.layout.padding.left = BAR_LABEL_LEFT_PADDING;
        languageBarChart.options.scales.x.grid.color = t.gridSoft;
        languageBarChart.options.scales.y.grid.color = t.gridSoft;
        languageBarChart.update();
        return;
      }

      languageBarChart = new Chart(ctx, {
        type: 'bar',
        data: {
          labels,
          datasets: [
            {
              label: overviewMetric.value || 'overall',
              data,
              backgroundColor: bgColors,
              borderColor: borderColors,
              borderWidth: 1,
              categoryPercentage: 0.9,
              barPercentage: 0.55,
              maxBarThickness: 14,
              barThickness: 12,
            },
          ],
        },
        plugins: [modelLogoPlugin],
        options: {
          maintainAspectRatio: false,
          indexAxis: 'y',
          layout: { padding: { left: BAR_LABEL_LEFT_PADDING } },
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: t.tooltipBg,
              titleColor: t.textMain,
              bodyColor: t.textMain,
              borderColor: t.grid,
              borderWidth: 1,
            },
          },
          scales: {
            x: { beginAtZero: true, suggestedMax: 1, ticks: { color: t.textMuted }, grid: { color: t.gridSoft } },
            y: { beginAtZero: true, ticks: { display: false, color: t.textMuted }, grid: { color: t.gridSoft } },
          },
        },
      });
    };

    const renderTaskTypeRadar = () => {
      if (!taskTypeRadarCanvas.value || !taskTypeOverview.value || !taskTypeOverview.value.radar) return;
      const ctx = taskTypeRadarCanvas.value.getContext('2d');
      if (!ctx) return;
      if (taskTypeRadarChart) taskTypeRadarChart.destroy();
      const t = chartTheme();

      const labels = (taskTypeOverview.value.radar && taskTypeOverview.value.radar.labels) || [];
      const series = (taskTypeOverview.value.radar && taskTypeOverview.value.radar.series) || [];
      const datasets = (Array.isArray(series) ? series : []).map((s) => {
        const c = modelColor(s.model_name);
        const data = Array.isArray(s.data) ? s.data.map((v) => (v === null || v === undefined ? 0 : Number(v))) : [];
        return {
          label: s.model_name,
          data,
          fill: false,
          borderColor: c.border,
          backgroundColor: 'transparent',
          pointRadius: 2,
          borderWidth: 1.2,
        };
      });

      taskTypeRadarChart = new Chart(ctx, {
        type: 'radar',
        data: { labels, datasets },
        options: {
          maintainAspectRatio: false,
          scales: {
            r: {
              beginAtZero: true,
              suggestedMax: 1,
              ticks: { backdropColor: 'transparent', color: t.textMuted },
              pointLabels: { color: t.textMuted },
              grid: { color: t.gridSoft },
              angleLines: { color: t.gridSoft },
            },
          },
          plugins: {
            legend: { position: 'right', labels: { color: t.textMuted } },
            tooltip: {
              backgroundColor: t.tooltipBg,
              titleColor: t.textMain,
              bodyColor: t.textMain,
              borderColor: t.grid,
              borderWidth: 1,
            },
          },
        },
      });
    };

    const renderTaskTypeBar = () => {
      if (!taskTypeBarCanvas.value || !taskTypeOverview.value || !taskTypeOverview.value.bar || !Array.isArray(taskTypeOverview.value.bar.items)) return;
      const ctx = taskTypeBarCanvas.value.getContext('2d');
      if (!ctx) return;
      const t = chartTheme();

      const items = (taskTypeOverview.value.bar.items || []).slice().sort((a, b) => Number(b.value ?? 0) - Number(a.value ?? 0));
      const labels = items.map((i) => i.model_name);
      const data = items.map((i) => (i.value === null || i.value === undefined ? 0 : Number(i.value)));
      const bgColors = labels.map((n) => modelColor(n).background);
      const borderColors = labels.map((n) => modelColor(n).border);

      if (taskTypeBarChart) {
        taskTypeBarChart.data.labels = labels;
        taskTypeBarChart.data.datasets[0].label = overviewMetric.value || 'overall';
        taskTypeBarChart.data.datasets[0].data = data;
        taskTypeBarChart.data.datasets[0].backgroundColor = bgColors;
        taskTypeBarChart.data.datasets[0].borderColor = borderColors;
        taskTypeBarChart.data.datasets[0].categoryPercentage = 0.9;
        taskTypeBarChart.data.datasets[0].barPercentage = 0.55;
        taskTypeBarChart.data.datasets[0].maxBarThickness = 14;
        taskTypeBarChart.data.datasets[0].barThickness = 12;
        taskTypeBarChart.options.scales.x.ticks.color = t.textMuted;
        taskTypeBarChart.options.scales.y.ticks.color = t.textMuted;
        taskTypeBarChart.options.scales.y.ticks.display = false;
        taskTypeBarChart.options.layout.padding.left = BAR_LABEL_LEFT_PADDING;
        taskTypeBarChart.options.scales.x.grid.color = t.gridSoft;
        taskTypeBarChart.options.scales.y.grid.color = t.gridSoft;
        taskTypeBarChart.update();
        return;
      }

      taskTypeBarChart = new Chart(ctx, {
        type: 'bar',
        data: {
          labels,
          datasets: [
            {
              label: overviewMetric.value || 'overall',
              data,
              backgroundColor: bgColors,
              borderColor: borderColors,
              borderWidth: 1,
              categoryPercentage: 0.9,
              barPercentage: 0.55,
              maxBarThickness: 14,
              barThickness: 12,
            },
          ],
        },
        plugins: [modelLogoPlugin],
        options: {
          maintainAspectRatio: false,
          indexAxis: 'y',
          layout: { padding: { left: BAR_LABEL_LEFT_PADDING } },
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: t.tooltipBg,
              titleColor: t.textMain,
              bodyColor: t.textMain,
              borderColor: t.grid,
              borderWidth: 1,
            },
          },
          scales: {
            x: { beginAtZero: true, suggestedMax: 1, ticks: { color: t.textMuted }, grid: { color: t.gridSoft } },
            y: { beginAtZero: true, ticks: { display: false, color: t.textMuted }, grid: { color: t.gridSoft } },
          },
        },
      });
    };

    const loadLeaderboard = async () => {
      const resp = await axios.get(`/leaderboards/${leaderboardId.value}`);
      leaderboard.value = resp.data;
    };

    const loadOverview = async (renderNow = true) => {
      const resp = await axios.get(`/leaderboards/${leaderboardId.value}/overview`, {
        params: { metric_name: overviewMetric.value },
      });
      overview.value = resp.data;
      overallBarBaseItems.value = (resp.data && resp.data.bar && Array.isArray(resp.data.bar.items)) ? resp.data.bar.items : [];
      overallBarCacheVersion.value = Number(resp.data && resp.data.data_version ? resp.data.data_version : 0);
      overallBarSortedCache.value = {};
      if (renderNow) {
        renderRadar();
        renderBar();
      }
    };

    const loadLanguageOverview = async (renderNow = true) => {
      const resp = await axios.get(`/leaderboards/${leaderboardId.value}/overview_by_language`, {
        params: { metric_name: overviewMetric.value },
      });
      languageOverview.value = resp.data;
      if (renderNow) {
        renderLanguageRadar();
        renderLanguageBar();
      }
    };

    const loadTaskTypeOverview = async (renderNow = true) => {
      const resp = await axios.get(`/leaderboards/${leaderboardId.value}/overview_by_task_type`, {
        params: { metric_name: overviewMetric.value },
      });
      taskTypeOverview.value = resp.data;
      if (renderNow) {
        renderTaskTypeRadar();
        renderTaskTypeBar();
      }
    };

    const loadVizTasks = async () => {
      const resp = await axios.get(`/leaderboards/${leaderboardId.value}/tasks`);
      vizTasks.value = Array.isArray(resp.data) ? resp.data : [];
    };

    const vizTabs = computed(() => {
      const tabs = [{ key: 'overall', label: 'Overall' }];
      for (const t of (vizTasks.value || [])) {
        tabs.push({ key: `task:${t.id}`, label: String(t.task_name || `Task ${t.id}`) });
      }
      return tabs;
    });

    const setVizDatasetCanvas = (datasetId, el) => {
      if (!datasetId) return;
      if (el) vizDatasetCanvasEls[String(datasetId)] = el;
      else delete vizDatasetCanvasEls[String(datasetId)];
    };

    const destroyVizDatasetCharts = () => {
      for (const k of Object.keys(vizDatasetCharts)) {
        try {
          vizDatasetCharts[k].destroy();
        } catch (e) {
        }
        delete vizDatasetCharts[k];
      }
    };

    const renderVizDatasetBar = (datasetId, title) => {
      const key = String(datasetId);
      const canvas = vizDatasetCanvasEls[key];
      const items = (vizDatasetSeries.value && vizDatasetSeries.value[key]) || [];
      if (!canvas || !items || !items.length) return;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      if (vizDatasetCharts[key]) vizDatasetCharts[key].destroy();
      const t = chartTheme();

      const sorted = items.slice().sort((a, b) => Number(b.value ?? 0) - Number(a.value ?? 0));
      const labels = sorted.map((i) => i.model_name);
      const data = sorted.map((i) => (i.value === null || i.value === undefined ? 0 : Number(i.value)));
      const bgColors = labels.map((n) => modelColor(n).background);
      const borderColors = labels.map((n) => modelColor(n).border);

      vizDatasetCharts[key] = new Chart(ctx, {
        type: 'bar',
        data: {
          labels,
          datasets: [
            {
              label: 'avg',
              data,
              backgroundColor: bgColors,
              borderColor: borderColors,
              borderWidth: 1,
            },
          ],
        },
        plugins: [modelLogoPlugin],
        options: {
          maintainAspectRatio: false,
          indexAxis: 'y',
          layout: { padding: { left: BAR_LABEL_LEFT_PADDING } },
          plugins: {
            legend: { display: false },
            tooltip: {
              callbacks: {
                title: () => String(title || ''),
              },
              backgroundColor: t.tooltipBg,
              titleColor: t.textMain,
              bodyColor: t.textMain,
              borderColor: t.grid,
              borderWidth: 1,
            },
          },
          scales: {
            x: { beginAtZero: true, suggestedMax: 1, ticks: { color: t.textMuted }, grid: { color: t.gridSoft } },
            y: { beginAtZero: true, ticks: { display: false, color: t.textMuted }, grid: { color: t.gridSoft } },
          },
        },
      });
    };

    const loadTaskBarMetricOptions = async (taskId) => {
      const resp = await axios.get(`/leaderboards/${leaderboardId.value}/tasks/${taskId}/metrics`);
      const metrics = (resp.data && resp.data.metrics) || [];
      taskBarMetricOptions.value = Array.isArray(metrics) && metrics.length ? metrics : ['avg'];
      if (!taskBarMetricOptions.value.includes(taskBarMetric.value)) {
        taskBarMetric.value = taskBarMetricOptions.value.includes('avg') ? 'avg' : taskBarMetricOptions.value[0];
      }
    };

    const loadVizTaskDatasetsAndCharts = async (taskId) => {
      vizLoading.value = true;
      error.value = '';
      vizTaskDatasets.value = [];
      vizDatasetSeries.value = {};
      destroyVizDatasetCharts();
      try {
        await loadTaskBarMetricOptions(taskId);
        const dsResp = await axios.get(`/leaderboards/${leaderboardId.value}/tasks/${taskId}/datasets`);
        const datasets = (dsResp.data && dsResp.data.datasets) || [];
        vizTaskDatasets.value = Array.isArray(datasets) ? datasets : [];

        const series = {};
        await Promise.all(
          vizTaskDatasets.value.map(async (ds) => {
            const r = await axios.get(`/leaderboards/${leaderboardId.value}/rankings`, {
              params: {
                task_id: Number(taskId),
                dataset_id: Number(ds.id),
                metric_name: taskBarMetric.value,
              },
            });
            const items = (r.data && r.data.rankings) || [];
            series[String(ds.id)] = (Array.isArray(items) ? items : []).map((x) => ({
              model_name: x.model_name,
              value: x.value,
            }));
          })
        );
        vizDatasetSeries.value = series;

        await nextTick();
        for (const ds of vizTaskDatasets.value) {
          renderVizDatasetBar(ds.id, ds.name);
        }
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载失败';
      } finally {
        vizLoading.value = false;
      }
    };

    const selectVizTab = async (key) => {
      vizTab.value = key;
      if (key === 'overall') {
        destroyVizDatasetCharts();
        await nextTick();
        if (barChart) barChart.resize();
        else renderBar();
        return;
      }
      const parts = String(key).split(':');
      const taskId = Number(parts[1] || 0);
      if (!taskId) return;
      await loadVizTaskDatasetsAndCharts(taskId);
    };

    const currentVizTaskId = computed(() => {
      if (vizTab.value === 'overall') return 0;
      const parts = String(vizTab.value).split(':');
      return Number(parts[1] || 0);
    });

    const vizDatasetHeight = (datasetId) => {
      const key = String(datasetId);
      const items = (vizDatasetSeries.value && vizDatasetSeries.value[key]) || [];
      const n = Array.isArray(items) ? items.length : 0;
      const px = Math.max(360, n * 22 + 120);
      return `${px}px`;
    };

    const loadTaskTypes = async () => {
      const resp = await axios.get('/task_types/');
      taskTypes.value = Array.isArray(resp.data) ? resp.data : [];
    };

    const loadTasks = async () => {
      const resp = await axios.get('/tasks/');
      tasks.value = Array.isArray(resp.data) ? resp.data : [];
    };

    const loadMeta = async () => {
      const resp = await axios.get('/tasks/meta');
      meta.value = resp.data || { datasets: [] };
    };

    const loadLanguages = async () => {
      const resp = await axios.get('/datasets/languages');
      languages.value = Array.isArray(resp.data) ? resp.data : [];
    };

    const loadModels = async () => {
      const resp = await axios.get('/llm_models/');
      llmModels.value = Array.isArray(resp.data) ? resp.data : [];
    };

    const loadTaskDatasets = async () => {
      taskDatasets.value = [];
      if (!selectedTaskId.value) return;
      const resp = await axios.get(`/tasks/${selectedTaskId.value}/datasets`);
      taskDatasets.value = (resp.data && resp.data.datasets) || [];
    };

    const loadDatasetsForTask = async (taskId) => {
      if (!taskId) return [];
      const resp = await axios.get(`/tasks/${taskId}/datasets`);
      return (resp.data && resp.data.datasets) || [];
    };

    const refreshAll = async () => {
      loading.value = true;
      error.value = '';
      try {
        await loadLeaderboard();
        await Promise.all([loadTaskTypes(), loadTasks(), loadMeta(), loadLanguages(), loadModels(), loadVizTasks(), loadModelSummary()]);
        await loadOverview(topSection.value === 'main');
        if (selectedTaskId.value) await loadTaskDatasets();
        await nextTick();
        if (topSection.value === 'main') renderBar();
        if (topSection.value === 'language') await loadLanguageOverview(true);
        if (topSection.value === 'task_type') await loadTaskTypeOverview(true);
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载失败';
      } finally {
        loading.value = false;
      }
    };

    const goBack = () => {
      router.push('/leaderboards');
    };

    const sanitizeFileName = (s) => {
      const raw = String(s || '').trim();
      const cleaned = raw.replace(/[\\/:*?"<>|]+/g, '_').replace(/\s+/g, ' ').trim();
      return cleaned || 'export';
    };

    const triggerDownload = (href, filename) => {
      const a = document.createElement('a');
      a.href = href;
      a.download = String(filename || 'export');
      document.body.appendChild(a);
      a.click();
      a.remove();
    };

    const downloadBlob = (blob, filename) => {
      const url = URL.createObjectURL(blob);
      try {
        triggerDownload(url, filename);
      } finally {
        setTimeout(() => URL.revokeObjectURL(url), 2500);
      }
    };

    const exportChartImage = (chart, canvasEl, filename) => {
      const fname = sanitizeFileName(filename || 'chart.png');
      try {
        const srcCanvas = (canvasEl && typeof canvasEl.getContext === 'function')
          ? canvasEl
          : ((chart && chart.canvas) ? chart.canvas : null);
        if (srcCanvas && typeof srcCanvas.toDataURL === 'function') {
          const w = srcCanvas.width;
          const h = srcCanvas.height;
          const outCanvas = document.createElement('canvas');
          outCanvas.width = w;
          outCanvas.height = h;
          const outCtx = outCanvas.getContext('2d');
          if (outCtx) {
            outCtx.fillStyle = '#000000';
            outCtx.fillRect(0, 0, w, h);
            outCtx.drawImage(srcCanvas, 0, 0);
            const dataUrl = outCanvas.toDataURL('image/png');
            if (dataUrl) {
              triggerDownload(dataUrl, fname);
              return;
            }
          }
        }
        error.value = '导出图像失败：图表未就绪';
      } catch (e) {
        error.value = '导出图像失败：可能存在跨域图片导致 Canvas 无法导出';
      }
    };

    const exportCsv = async (path, params, filename) => {
      const fname = sanitizeFileName(filename || 'export.csv');
      try {
        const resp = await axios.get(path, { params: params || {}, responseType: 'blob' });
        const blob = resp && resp.data ? resp.data : null;
        if (!blob) {
          error.value = '导出结果失败：无返回数据';
          return;
        }
        downloadBlob(blob, fname);
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '导出结果失败';
      }
    };

    const exportBaseName = () => sanitizeFileName((leaderboard.value && leaderboard.value.name) ? leaderboard.value.name : `leaderboard_${leaderboardId.value}`);

    const exportMainRadarImage = () => {
      exportChartImage(radarChart, radarCanvas.value, `${exportBaseName()}_overview_radar_${overviewMetric.value}.png`);
    };
    const exportMainRadarCsv = async () => {
      await exportCsv(`/leaderboards/${leaderboardId.value}/export/overview/radar.csv`, { metric_name: overviewMetric.value }, `${exportBaseName()}_overview_radar_${overviewMetric.value}.csv`);
    };
    const exportMainBarImage = () => {
      exportChartImage(barChart, barCanvas.value, `${exportBaseName()}_overview_bar_${overviewMetric.value}_${barSort.value}.png`);
    };
    const exportMainBarCsv = async () => {
      await exportCsv(`/leaderboards/${leaderboardId.value}/export/overview/bar.csv`, { metric_name: overviewMetric.value, sort: barSort.value }, `${exportBaseName()}_overview_bar_${overviewMetric.value}_${barSort.value}.csv`);
    };

    const exportVizDatasetImage = (datasetId, datasetName) => {
      const chart = vizDatasetCharts[String(datasetId)];
      const el = vizDatasetCanvasEls[String(datasetId)];
      const taskId = Number(currentVizTaskId.value || 0);
      exportChartImage(chart, el, `${exportBaseName()}_task_${taskId}_dataset_${sanitizeFileName(datasetName)}_${taskBarMetric.value}.png`);
    };
    const exportVizDatasetCsv = async (datasetId, datasetName) => {
      const taskId = Number(currentVizTaskId.value || 0);
      if (!taskId) {
        error.value = '导出结果失败：当前未选择任务';
        return;
      }
      await exportCsv(
        `/leaderboards/${leaderboardId.value}/export/rankings.csv`,
        { task_id: taskId, dataset_id: Number(datasetId), metric_name: taskBarMetric.value },
        `${exportBaseName()}_task_${taskId}_dataset_${sanitizeFileName(datasetName)}_${taskBarMetric.value}.csv`
      );
    };

    const exportLanguageRadarImage = () => {
      exportChartImage(languageRadarChart, languageRadarCanvas.value, `${exportBaseName()}_overview_by_language_radar_${overviewMetric.value}.png`);
    };
    const exportLanguageRadarCsv = async () => {
      await exportCsv(`/leaderboards/${leaderboardId.value}/export/overview_by_language/radar.csv`, { metric_name: overviewMetric.value }, `${exportBaseName()}_overview_by_language_radar_${overviewMetric.value}.csv`);
    };
    const exportLanguageBarImage = () => {
      exportChartImage(languageBarChart, languageBarCanvas.value, `${exportBaseName()}_overview_by_language_bar_${overviewMetric.value}.png`);
    };
    const exportLanguageBarCsv = async () => {
      await exportCsv(`/leaderboards/${leaderboardId.value}/export/overview_by_language/bar.csv`, { metric_name: overviewMetric.value }, `${exportBaseName()}_overview_by_language_bar_${overviewMetric.value}.csv`);
    };

    const exportTaskTypeRadarImage = () => {
      exportChartImage(taskTypeRadarChart, taskTypeRadarCanvas.value, `${exportBaseName()}_overview_by_task_type_radar_${overviewMetric.value}.png`);
    };
    const exportTaskTypeRadarCsv = async () => {
      await exportCsv(`/leaderboards/${leaderboardId.value}/export/overview_by_task_type/radar.csv`, { metric_name: overviewMetric.value }, `${exportBaseName()}_overview_by_task_type_radar_${overviewMetric.value}.csv`);
    };
    const exportTaskTypeBarImage = () => {
      exportChartImage(taskTypeBarChart, taskTypeBarCanvas.value, `${exportBaseName()}_overview_by_task_type_bar_${overviewMetric.value}.png`);
    };
    const exportTaskTypeBarCsv = async () => {
      await exportCsv(`/leaderboards/${leaderboardId.value}/export/overview_by_task_type/bar.csv`, { metric_name: overviewMetric.value }, `${exportBaseName()}_overview_by_task_type_bar_${overviewMetric.value}.csv`);
    };

    const onExistingDatasetChange = () => {
      if (existingDatasetId.value !== '__new__') {
        newDatasetName.value = '';
        newDatasetLanguageId.value = '';
      }
    };

    const onTaskTypeChange = () => {
      if (taskTypeSelect.value !== '__new__') newTaskTypeName.value = '';
    };

    const createTaskType = async () => {
      creatingTaskType.value = true;
      error.value = '';
      try {
        const resp = await axios.post('/task_types/', { task_name: newTaskTypeName.value.trim() });
        const t = resp && resp.data && resp.data.task_type;
        await loadTaskTypes();
        if (t && t.id) taskTypeSelect.value = String(t.id);
        newTaskTypeName.value = '';
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '创建失败';
      } finally {
        creatingTaskType.value = false;
      }
    };

    const createTask = async () => {
      creatingTask.value = true;
      error.value = '';
      try {
        await axios.post('/tasks/', { task_name: newTaskName.value.trim(), task_type_id: Number(effectiveTaskTypeId.value), datasets: [] });
        newTaskName.value = '';
        await loadTasks();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '创建失败';
      } finally {
        creatingTask.value = false;
      }
    };

    const addExistingDatasetToTask = async () => {
      addingDataset.value = true;
      error.value = '';
      try {
        let payload = {};
        if (existingDatasetId.value === '__new__') {
          payload = {
            dataset_name: newDatasetName.value.trim(),
            dataset_language_id: Number(newDatasetLanguageId.value),
          };
        } else {
          const ds = (meta.value.datasets || []).find((d) => String(d.id) === String(existingDatasetId.value));
          if (!ds) throw new Error('dataset not found');
          payload = {
            dataset_name: ds.dataset_name,
            dataset_language_id: ds.dataset_language_id,
          };
        }
        await axios.post(`/tasks/${selectedTaskId.value}/datasets`, payload);
        existingDatasetId.value = '';
        newDatasetName.value = '';
        newDatasetLanguageId.value = '';
        await loadTaskDatasets();
        await loadMeta();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '添加失败';
      } finally {
        addingDataset.value = false;
      }
    };

    const onLlmModelChange = () => {
      if (llmModelSelect.value !== '__new__') newModelName.value = '';
    };

    const createModel = async () => {
      creatingModel.value = true;
      error.value = '';
      try {
        const resp = await axios.post('/llm_models/', { name: newModelName.value.trim(), params: 'unknown' });
        const m = resp && resp.data && resp.data.model;
        await loadModels();
        if (m && m.id) llmModelSelect.value = String(m.id);
        newModelName.value = '';
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '创建失败';
      } finally {
        creatingModel.value = false;
      }
    };

    const attachJsonLocal = async () => {
      importingJson.value = true;
      jsonQueryMessage.value = '';
      try {
        await axios.post('/import/json_local', {
          json_path: jsonPath.value,
          leaderboard_id: Number(leaderboardId.value),
          task_id: Number(importTaskId.value),
          dataset_id: Number(importDatasetId.value),
          llm_model_id: Number(llmModelSelect.value),
          dry_run: false,
        });
        jsonQueryMessage.value = 'JSON 导入成功';
        popupImportMessage('success', 'JSON 导入成功');
      } catch (e) {
        const msg =
          (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || 'JSON 导入失败';
        jsonQueryMessage.value = msg;
        popupImportMessage('error', msg);
      } finally {
        importingJson.value = false;
      }
    };

    const runJsonQuery = async () => {
      queryingJson.value = true;
      jsonQueryMessage.value = '';
      jsonColumns.value = [];
      jsonRecords.value = [];
      try {
        const resp = await axios.get(`/leaderboards/${leaderboardId.value}/json_records`, {
          params: {
            task_id: Number(importTaskId.value),
            dataset_id: Number(importDatasetId.value),
            llm_model_id: Number(llmModelSelect.value),
            query_field: jsonQueryField.value,
            query_text: jsonQueryText.value,
            limit: Number(jsonLimit.value) || 50,
          },
        });
        const data = resp && resp.data ? resp.data : {};
        const records = Array.isArray(data.records) ? data.records : [];
        jsonRecords.value = records;
        jsonColumns.value = Array.isArray(data.output_fields) && data.output_fields.length ? data.output_fields : Object.keys(records[0] || {});
        jsonQueryMessage.value = data.message || `返回 ${records.length} 条`;
      } catch (e) {
        jsonQueryMessage.value =
          (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || 'JSON 查询失败';
      } finally {
        queryingJson.value = false;
      }
    };

    const findTaskNameById = (taskId) => {
      const hit = (tasks.value || []).find((x) => String(x.id) === String(taskId));
      return hit ? String(hit.task_name || '') : '';
    };

    const formatDataPoolMetricsText = (taskName, metrics) => {
      const rows = Array.isArray(metrics) ? metrics : [];
      if (!rows.length) return '';
      const lines = ['| Task | Metric | Value |', '| --- | --- | --- |'];
      for (const it of rows) {
        const m = String((it && it.metric_name) || '').trim();
        const v = Number((it && it.metric_value) || 0);
        if (!m) continue;
        lines.push(`| ${taskName} | ${m} | ${v.toFixed(6)} |`);
      }
      return lines.join('\n');
    };

    const resetDataPoolMatchState = () => {
      dataPoolMatchedEntry.value = null;
      useDataPoolImport.value = false;
      overwriteImportMode.value = false;
    };

    const loadDataPoolMatch = async () => {
      resetDataPoolMatchState();
      if (!leaderboardId.value || !importTaskId.value || !importDatasetId.value || !llmModelSelect.value || llmModelSelect.value === '__new__') {
        return;
      }
      dataPoolMatchLoading.value = true;
      try {
        const dupResp = await axios.get('/data_pool/duplicates', {
          params: {
            task_id: Number(importTaskId.value),
            dataset_id: Number(importDatasetId.value),
            llm_model_id: Number(llmModelSelect.value),
          },
        });
        const entries = (dupResp.data && dupResp.data.entries) || [];
        if (!entries.length) return;
        const entry = entries[0];
        dataPoolMatchedEntry.value = entry;
        useDataPoolImport.value = true;
        overwriteImportMode.value = false;

        const mResp = await axios.get(`/data_pool/${entry.id}/metrics`);
        const mList = (mResp.data && mResp.data.metrics) || [];
        if (!Array.isArray(mList) || !mList.length) {
          resetDataPoolMatchState();
          resultsText.value = '';
          error.value = '已匹配到数据池记录，但该记录没有可用指标数据（model_results 为空）。请使用“覆盖导入”重新导入 results.txt。';
          return;
        }
        const taskName = findTaskNameById(importTaskId.value) || String(importTaskId.value);
        resultsText.value = formatDataPoolMetricsText(taskName, mList);
      } catch (e) {
        resetDataPoolMatchState();
      } finally {
        dataPoolMatchLoading.value = false;
      }
    };

    const enableOverwriteImport = () => {
      overwriteImportMode.value = true;
      useDataPoolImport.value = false;
      resultsText.value = '';
    };

    const popupImportMessage = (kind, text) => {
      const msg = String(text || '').trim();
      if (!msg) return;
      const title = kind === 'success' ? '导入成功' : (kind === 'duplicate' ? '检测到重复数据' : '导入失败');
      window.alert(`${title}\n${msg}`);
    };

    const doFileImport = async () => {
      const model = llmModels.value.find((m) => String(m.id) === String(llmModelSelect.value));
      const payload = {
        results_text: resultsText.value,
        file_name: 'results.txt',
        leaderboard_id: Number(leaderboardId.value),
        task_id: Number(importTaskId.value),
        dataset_id: Number(importDatasetId.value),
        llm_model_id: Number(llmModelSelect.value),
        model_name: model ? model.name : undefined,
        results_task_key: resultsTaskKey.value || undefined,
        dry_run: false,
        overwrite: overwriteImportMode.value,
      };
      return await axios.post('/import/text', payload);
    };

    const startImportWithPrecheck = async () => {
      importing.value = true;
      error.value = '';
      try {
        showMetricConfigPanel.value = false;
        pendingMetricNames.value = [];
        selectedMetricNames.value = [];
        pendingConfigInfo.value = null;

        if (hasDataPoolMatch.value && !overwriteImportMode.value) {
          if (!useDataPoolImport.value) {
            popupImportMessage('duplicate', '请勾选“数据池导入”或点击“覆盖导入”。');
            importing.value = false;
            return;
          }
        }

        const pre = await axios.post('/import/text/precheck_config', {
          results_text: resultsText.value,
          leaderboard_id: Number(leaderboardId.value),
          task_id: Number(importTaskId.value),
          dataset_id: Number(importDatasetId.value),
          results_task_key: resultsTaskKey.value || undefined,
        });
        const preData = (pre && pre.data) || {};
        if (preData.need_config) {
          openMetricConfigPanel(preData);
          popupImportMessage('duplicate', '请先配置“平均指标计算方式”，再执行导入。');
          importing.value = false;
          return;
        }

        if (hasDataPoolMatch.value && !overwriteImportMode.value) {
          await importFromPoolSelected(Number(dataPoolMatchedEntry.value.id));
          importing.value = false;
          return;
        }

        const resp = await doFileImport();
        const data = (resp && resp.data) || {};
        if (data && data.need_config) {
          openMetricConfigPanel(data);
          popupImportMessage('duplicate', '请先配置“平均指标计算方式”，再执行导入。');
          importing.value = false;
          return;
        }

        resultsText.value = '';
        await refreshAll();
        await loadDataPoolMatch();
        popupImportMessage('success', '导入成功');
      } catch (e) {
        const msg = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '导入失败';
        const dup = (e && e.response && e.response.data && e.response.data.duplicates) || [];
        if (Array.isArray(dup) && dup.length) {
          await loadDataPoolMatch();
          popupImportMessage('duplicate', msg);
          importing.value = false;
          return;
        }
        error.value = msg;
        popupImportMessage('error', msg);
      } finally {
        importing.value = false;
      }
    };

    const importFromPoolSelected = async (entryIdArg) => {
      try {
        const entryId = Number(entryIdArg || (dataPoolMatchedEntry.value && dataPoolMatchedEntry.value.id) || 0);
        if (!entryId) throw new Error('未找到可导入的数据池记录');
        const resp = await axios.post('/import/from_pool', {
          data_pool_entry_id: entryId,
          leaderboard_id: Number(leaderboardId.value),
          task_id: Number(importTaskId.value),
          dataset_id: Number(importDatasetId.value),
        });
        const data = (resp && resp.data) || {};
        if (data && data.need_config) {
          openMetricConfigPanel(data);
          popupImportMessage('duplicate', '请先配置“平均指标计算方式”，再执行导入。');
          return;
        }
        await refreshAll();
        await loadDataPoolMatch();
        popupImportMessage('success', '从数据池导入成功');
      } catch (e) {
        const msg = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '导入失败';
        error.value = msg;
        popupImportMessage('error', msg);
      }
    };

    const saveMetricConfig = async () => {
      savingMetricConfig.value = true;
      metricConfigMessage.value = '';
      try {
        const weights = {};
        if (configAggregationMethod.value === 'weighted_average') {
          for (const m of selectedMetricNames.value) {
            weights[m] = Number(configWeights.value[m]);
          }
        }
        await axios.post('/import/configure_metric_config', {
          task_id: Number(importTaskId.value),
          dataset_id: Number(importDatasetId.value),
          metric_names: selectedMetricNames.value,
          aggregation_method: configAggregationMethod.value,
          aggregation_formula: configAggregationMethod.value === 'custom_formula' ? String(configAggregationFormula.value || '').trim() : null,
          weights,
        });
        metricConfigMessage.value = '已保存：平均指标计算方式已更新，并已尝试补齐历史导入的 avg。现在可以重新导入/刷新查看图表。';
        showMetricConfigPanel.value = false;
        await refreshAll();
      } catch (e) {
        metricConfigMessage.value =
          (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '保存失败';
      } finally {
        savingMetricConfig.value = false;
      }
    };

    onMounted(async () => {
      try {
        syncTopSectionFromRoute();
        await axios.get('/auth/me');
        await refreshAll();
      } catch (e) {
        router.replace('/login');
      }
    });

    watch(
      () => route.query.section,
      () => {
        syncTopSectionFromRoute();
      }
    );

    watch(topSection, async () => {
      try {
        await nextTick();
        if (topSection.value === 'language') await loadLanguageOverview(true);
        else if (topSection.value === 'task_type') await loadTaskTypeOverview(true);
        else await loadOverview(true);
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载失败';
      }
    });

    watch(overviewMetric, async () => {
      try {
        if (topSection.value === 'language') {
          await loadLanguageOverview();
        } else if (topSection.value === 'task_type') {
          await loadTaskTypeOverview();
        } else {
          await loadOverview();
        }
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载失败';
      }
    });

    watch(barSort, async () => {
      try {
        renderBar();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '渲染失败';
      }
    });

    watch(taskBarMetric, async () => {
      try {
        const taskId = Number(currentVizTaskId.value || 0);
        if (!taskId) return;
        await loadVizTaskDatasetsAndCharts(taskId);
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载失败';
      }
    });

    watch(
      [importTaskId, importDatasetId, llmModelSelect],
      async () => {
        jsonQueryMessage.value = '';
        jsonColumns.value = [];
        jsonRecords.value = [];
        await loadDataPoolMatch();
      },
      { immediate: true }
    );

    watch([jsonCompareDatasetKey], async () => {
      jsonCompareMessage.value = '';
      jsonCompareColumns.value = [];
      jsonCompareRows.value = [];
      await loadJsonComparePromptExamples();
    });

    watch(jsonCompareSelectedExample, async () => {
      if (jsonCompareSelectedExample.value) jsonCompareQueryText.value = jsonCompareSelectedExample.value;
    });

    watch(importTaskId, async () => {
      try {
        if (!importTaskId.value) return;
        taskDatasets.value = await loadDatasetsForTask(importTaskId.value);
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载失败';
      }
    });

    watch(deleteTaskId, async () => {
      await loadDeleteDatasets();
    });

    watch(deleteDatasetId, async () => {
      await loadDeleteModels();
    });

    onBeforeUnmount(() => {
      if (radarChart) radarChart.destroy();
      if (barChart) barChart.destroy();
      if (languageRadarChart) languageRadarChart.destroy();
      if (languageBarChart) languageBarChart.destroy();
      if (taskTypeRadarChart) taskTypeRadarChart.destroy();
      if (taskTypeBarChart) taskTypeBarChart.destroy();
      destroyVizDatasetCharts();
    });

    return {
      leaderboard,
      error,
      loading,
      topSection,
      setTopSection,
      overviewMetric,
      overviewMetricOptions,
      radarCanvas,
      barCanvas,
      overallBarHeight,
      languageBarHeight,
      taskTypeBarHeight,
      languageRadarCanvas,
      languageBarCanvas,
      taskTypeRadarCanvas,
      taskTypeBarCanvas,
      overviewDatasets,
      barSort,
      vizTab,
      vizTabs,
      vizLoading,
      vizTaskDatasets,
      taskBarMetric,
      taskBarMetricOptions,
      selectVizTab,
      setVizDatasetCanvas,
      vizDatasetHeight,
      refreshAll,
      goBack,
      exportMainRadarImage,
      exportMainRadarCsv,
      exportMainBarImage,
      exportMainBarCsv,
      exportVizDatasetImage,
      exportVizDatasetCsv,
      exportLanguageRadarImage,
      exportLanguageRadarCsv,
      exportLanguageBarImage,
      exportLanguageBarCsv,
      exportTaskTypeRadarImage,
      exportTaskTypeRadarCsv,
      exportTaskTypeBarImage,
      exportTaskTypeBarCsv,
      taskTypes,
      taskTypeSelect,
      newTaskTypeName,
      creatingTaskType,
      onTaskTypeChange,
      createTaskType,
      tasks,
      meta,
      languages,
      newTaskName,
      creatingTask,
      createTask,
      selectedTaskId,
      taskDatasets,
      loadTaskDatasets,
      existingDatasetId,
      onExistingDatasetChange,
      newDatasetName,
      newDatasetLanguageId,
      addingDataset,
      addExistingDatasetToTask,
      canAddDatasetToTask,
      importTaskId,
      importDatasetId,
      importDatasetOptions,
      llmModels,
      llmModelSelect,
      newModelName,
      creatingModel,
      onLlmModelChange,
      createModel,
      resultsText,
      resultsTaskKey,
      importing,
      dataPoolMatchLoading,
      hasDataPoolMatch,
      isResultsReadonly,
      importContentTitle,
      useDataPoolImport,
      overwriteImportMode,
      enableOverwriteImport,
      workflowOpen,
      deleteOpen,
      deleting,
      deleteMessage,
      deleteTaskOptions,
      deleteTaskId,
      deleteDatasetOptions,
      deleteDatasetId,
      deleteModelOptions,
      deleteModelId,
      openDeleteModal,
      deleteByScope,
      datasetLanguageGroups,
      taskTypeGroups,
      canStartImport,
      startImportWithPrecheck,
      jsonPath,
      importingJson,
      canAttachJson,
      attachJsonLocal,
      jsonQueryField,
      jsonQueryText,
      jsonLimit,
      queryingJson,
      canQueryJson,
      runJsonQuery,
      jsonQueryMessage,
      jsonColumns,
      jsonRecords,
      importingAllJson,
      jsonCompareDatasetKey,
      jsonCompareQueryField,
      jsonCompareQueryText,
      jsonComparePromptExamples,
      jsonCompareSelectedExample,
      queryingJsonCompare,
      jsonCompareMessage,
      jsonCompareColumns,
      jsonCompareRows,
      importAllJsonLibrary,
      runJsonCompare,
      showMetricConfigPanel,
      pendingMetricNames,
      selectedMetricNames,
      configAggregationMethod,
      configAggregationFormula,
      configWeights,
      canSaveMetricConfig,
      savingMetricConfig,
      metricConfigMessage,
      saveMetricConfig,
      toggleMetricForAvg,
      modelSummaryLoading,
      modelSummaryMessage,
      modelSummaryRows,
      effectiveTaskTypeId,
    };
  },
});
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 24px;
  background: radial-gradient(1200px 600px at 10% 0%, rgba(139, 61, 255, 0.18), transparent 55%),
    radial-gradient(900px 500px at 85% 10%, rgba(0, 200, 255, 0.12), transparent 55%);
}
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  background: rgba(139, 61, 255, 0.12);
  padding: 24px 32px;
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  border: 1px solid rgba(139, 61, 255, 0.22);
  backdrop-filter: blur(10px);
}
.head h1 {
  margin: 0 0 4px;
  font-size: 24px;
  font-weight: 800;
  color: var(--text-main);
}
.head .small {
  margin: 0;
  color: var(--text-muted);
  font-size: 14px;
}
.head-actions {
  display: flex;
  gap: 12px;
}
.head-actions button {
  padding: 8px 16px;
  font-size: 14px;
  font-weight: 600;
  border-radius: var(--radius-sm);
  transition: all 0.2s;
  background: var(--surface);
  color: var(--text-main);
  border: 1px solid var(--border);
}
.head-actions button:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.06);
}
.head-actions button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.head-actions button:nth-child(2) {
  background: var(--primary);
  color: white;
  border: none;
}
.head-actions button:nth-child(2):hover {
  background: var(--primary-hover);
  box-shadow: var(--shadow-sm);
}

.chip-toggle {
  border: 1px solid rgba(139, 61, 255, 0.35);
  background: rgba(139, 61, 255, 0.18);
  color: var(--text-main);
}

.chip-toggle.off {
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(255, 255, 255, 0.06);
  color: rgba(224, 224, 224, 0.7);
}

.grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
}

.section-tabs {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  padding: 10px 12px;
  border-radius: var(--radius-lg);
  background: rgba(15, 23, 42, 0.8);
  border: 1px solid rgba(139, 61, 255, 0.2);
  box-shadow: 0 0 0 1px rgba(139, 61, 255, 0.12), 0 10px 30px rgba(0, 0, 0, 0.55);
  backdrop-filter: blur(10px);
}
.section-tab {
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(0, 0, 0, 0.22);
  color: var(--text-main);
  font-weight: 800;
  font-size: 13px;
  transition: all 0.2s;
}
.section-tab:hover:not(.active) {
  background: rgba(255, 255, 255, 0.06);
}
.section-tab.active {
  background: var(--primary);
  border-color: rgba(139, 61, 255, 0.95);
  box-shadow: 0 0 0 3px rgba(139, 61, 255, 0.2);
}
.section {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.viz-tabs {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin: 18px 0 24px;
}
.viz-tab {
  padding: 8px 14px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.12);
  background: rgba(0, 0, 0, 0.24);
  color: var(--text-main);
  font-weight: 700;
  font-size: 13px;
  transition: all 0.2s;
}
.viz-tab:hover:not(.active) {
  background: rgba(255, 255, 255, 0.06);
}
.viz-tab.active {
  background: rgba(139, 61, 255, 0.8);
  border-color: rgba(139, 61, 255, 0.9);
  color: var(--text-main);
}
.viz-stack {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.viz-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-top: 16px;
}
.viz-grid .subcard {
  margin-top: 0;
}

.subcard {
  border: 1px solid rgba(139, 61, 255, 0.22);
  border-radius: var(--radius-lg);
  background: rgba(139, 61, 255, 0.1);
  padding: 16px 16px 20px;
  margin-top: 16px;
  backdrop-filter: blur(10px);
}
.subcard-title {
  font-weight: 800;
  font-size: 14px;
  margin: 0 0 12px;
  color: var(--text-main);
}

@media (max-width: 1024px) {
  .grid {
    grid-template-columns: 1fr;
  }
  .viz-grid {
    grid-template-columns: 1fr;
  }
}

.card {
  background: rgba(139, 61, 255, 0.1);
  border: 1px solid rgba(139, 61, 255, 0.22);
  border-radius: var(--radius-lg);
  padding: 24px;
  box-shadow: var(--shadow-sm);
  display: flex;
  flex-direction: column;
  backdrop-filter: blur(10px);
}
.card h2 {
  margin: 0 0 20px;
  font-size: 18px;
  font-weight: 700;
  color: var(--text-main);
}
.tall {
  min-height: 480px;
}
.chart-wrap {
  flex: 1;
  min-height: 340px;
  position: relative;
}
.workflow {
  display: grid;
  grid-template-columns: 1fr;
  gap: 24px;
  margin-top: 16px;
}
.step-title {
  font-weight: 700;
  font-size: 16px;
  margin-bottom: 12px;
  color: var(--primary);
}
.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr auto;
  gap: 16px;
  align-items: end;
  margin-bottom: 16px;
}
.bar-controls {
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  margin-bottom: 20px;
}
.form-grid .full {
  grid-column: 1 / -1;
}

label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
}
input, select {
  padding: 10px 12px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: var(--radius-sm);
  transition: all 0.2s;
  background: rgba(0, 0, 0, 0.25);
  color: var(--text-main);
}
input:focus, select:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(139, 61, 255, 0.1);
}
button {
  padding: 10px 16px;
  background: rgba(0, 0, 0, 0.25);
  color: var(--text-main);
  border: 1px solid rgba(255, 255, 255, 0.14);
  border-radius: var(--radius-sm);
  font-weight: 600;
  transition: all 0.2s;
}
button:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.06);
}
button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
}
.chip {
  font-size: 13px;
  font-weight: 500;
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid var(--border);
  border-radius: 999px;
  padding: 4px 12px;
  color: var(--text-main);
}
.error {
  color: #ffb4b4;
  background: rgba(239, 68, 68, 0.12);
  padding: 12px;
  border-radius: var(--radius-sm);
  text-align: center;
  font-weight: 500;
}
.small {
  font-size: 13px;
  color: var(--text-muted);
}
.modal-mask {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.72);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  z-index: 1000;
}
.modal {
  width: min(800px, 100%);
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 32px;
  box-shadow: var(--shadow-hover);
}
.workflow-modal {
  max-height: 90vh;
  overflow: auto;
}
.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 24px;
}
.primary {
  background: var(--primary);
  color: white;
  border: none;
}
.primary:hover:not(:disabled) {
  background: var(--primary-hover);
}
.list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 12px;
}
.radio {
  display: flex;
  gap: 8px;
  align-items: center;
  font-size: 14px;
  cursor: pointer;
}
.table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  text-align: left;
}
.table th,
.table td {
  border-bottom: 1px solid var(--border);
  padding: 12px 16px;
  vertical-align: top;
  word-break: break-word;
}
.table th {
  background: rgba(255, 255, 255, 0.06);
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  font-size: 12px;
  letter-spacing: 0.5px;
}
.table tbody tr:hover {
  background: rgba(255, 255, 255, 0.04);
}
.head-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 20px;
}
.head-row h2 {
  margin: 0;
}
.head-row h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--text-main);
}
.checkbox-inline {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-main);
}
.table-wrap {
  overflow: auto;
  max-height: 500px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  margin-top: 16px;
}
</style>
