<template>
  <main class="page">
    <header class="hero">
      <h1>LLM Leaderboard · 模型排序</h1>
      <p>
        当前先实现排序相关的第一个前端功能集：
        1) 所有数据集 x 所有模型 avg 雷达图；
        2) 指定数据集的 avg 排序柱状图；
        3) 指定数据集 + 指标的排序柱状图（指标随数据集类型变化）。
      </p>
    </header>

    <section class="panel">
      <div class="panel-head">
        <h2>1. 全模型全数据集雷达图（avg）</h2>
        <p>线段代表模型，雷达顶点代表数据集，值使用 avg。模型较多时图会更密集，这是全量展示的预期表现。</p>
      </div>
      <div class="controls radar-controls">
        <label class="small-control">
          Top-N 模型
          <input
            v-model.number="radarTopN"
            type="number"
            min="1"
            :max="modelNames.length || 1"
            :disabled="radarShowAll"
            @change="renderRadar"
          >
        </label>
        <label class="toggle-inline">
          <input v-model="radarShowAll" type="checkbox" @change="renderRadar">
          显示全部模型（{{ modelNames.length }}）
        </label>
      </div>
      <div class="chart-wrap tall">
        <canvas id="radarChart" ref="radarCanvasRef"></canvas>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>2. 输入数据集名称，输出模型 avg 排序</h2>
      </div>
      <div class="controls one-line">
        <label>
          数据集
          <select v-model="datasetForAvg" @change="onDatasetForAvgChange">
  <option value="__CREATE_NEW_DATASET__">创建新数据集</option>
  <option v-for="ds in datasetKeys" :key="ds" :value="ds">{{ ds }}</option>
</select>
        </label>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>模型</th>
              <th>数据集</th>
              <th>avg</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, idx) in avgRanking" :key="`avg-${row.model}-${row.dataset}`">
              <td>{{ idx + 1 }}</td>
              <td>{{ row.model }}</td>
              <td>{{ row.dataset }}</td>
              <td>{{ formatMetric(row.value) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="chart-wrap">
        <canvas id="avgRankingChart"></canvas>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>3. 输入数据集 + 指标类型，输出模型排序</h2>
        <p>
          指标会按数据集类型联动：
          生成任务显示 rouge1/rouge2/rougeL/bert/bart/avg；
          Headlines 仅显示 avg_f1；
          其他数据集显示 acc/f1/macro_f1/avg。
        </p>
      </div>

      <div class="controls">
        <label>
          数据集
          <select v-model="datasetForMetric" @change="onDatasetForMetricChange">
            <option value="__CREATE_NEW_DATASET__">创建新数据集</option>
            <option v-for="ds in datasetKeys" :key="`metric-${ds}`" :value="ds">{{ ds }}</option>
          </select>
        </label>

        <div v-if="showCreateNewDatasetInput" class="create-dataset-input">
          <input
            type="text"
            v-model="newDatasetName"
            placeholder="输入新数据集名称"
            @keyup.enter="createNewDataset"
          >
          <label>
            语言
            <select v-model="selectedLanguage">
              <option v-for="lang in availableLanguages" :key="lang" :value="lang">{{ lang }}</option>
            </select>
          </label>
          <button class="btn" @click="createNewDataset" :disabled="!newDatasetName.trim()">创建</button>
        </div>

        <label>
          指标
          <select v-model="metricForRanking" @change="renderMetricRankingBar">
            <option v-for="metric in metricOptionsForSelectedDataset" :key="metric" :value="metric">{{ metric }}</option>
          </select>
        </label>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>#</th>
              <th>模型</th>
              <th>数据集</th>
              <th>指标</th>
              <th>值</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, idx) in metricRanking" :key="`metric-${row.model}-${row.dataset}-${row.metric}`">
              <td>{{ idx + 1 }}</td>
              <td>{{ row.model }}</td>
              <td>{{ row.dataset }}</td>
              <td>{{ row.metric }}</td>
              <td>{{ formatMetric(row.value) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="chart-wrap">
        <canvas id="metricRankingChart"></canvas>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>4. JSON Prompt 跨模型查询</h2>
        <p>输入一个 prompt，返回所有包含该记录的模型结果，并按任务类型展示完整指标字段。</p>
      </div>

      <div class="controls">
        <label>
          资源类型
          <select v-model="jsonResourceType" @change="onJsonResourceTypeChange">
            <option v-for="res in jsonResourceOptions" :key="res" :value="res">{{ res }}</option>
          </select>
        </label>

        <label>
          数据集
          <select v-model="jsonDatasetKey" @change="onJsonDatasetKeyChange">
            <option v-for="ds in jsonDatasetOptions" :key="`json-${ds}`" :value="ds">{{ ds }}</option>
          </select>
        </label>
      </div>

      <div class="controls">
        <label>
          样例 Prompt（来自 JSON 文件）
          <select v-model="selectedPromptExample" @change="applyPromptExample(selectedPromptExample)">
            <option value="">请选择样例 prompt</option>
            <option v-for="(item, idx) in jsonPromptExamples" :key="`prompt-${idx}`" :value="item">
              {{ truncatePrompt(item) }}
            </option>
          </select>
        </label>
      </div>

      <div class="controls one-line">
        <label class="full-width">
          Prompt
          <textarea
            v-model="jsonQueryText"
            rows="5"
            placeholder="输入要查询的 prompt，建议直接从样例下拉中选择"
          ></textarea>
        </label>
      </div>

      <div class="actions-row">
        <button class="btn" @click="loadPromptExamples">刷新样例</button>
        <button class="btn primary" @click="runJsonQuery" :disabled="jsonLoading || !jsonQueryText.trim()">
          {{ jsonLoading ? '查询中...' : '跨模型查询' }}
        </button>
      </div>

      <p v-if="jsonError" class="error-msg">{{ jsonError }}</p>

      <div v-if="jsonQueryRows.length" class="table-wrap json-results">
        <table>
          <thead>
            <tr>
              <th class="index-col">#</th>
              <th class="model-col">model_name</th>
              <th v-for="field in jsonResultFields" :key="`field-${field}`">{{ field }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, idx) in jsonQueryRows" :key="`json-row-${idx}-${row.model_name}`">
              <td class="index-col">{{ idx + 1 }}</td>
              <td class="model-col">{{ row.model_name }}</td>
              <td v-for="field in jsonResultFields" :key="`value-${idx}-${field}`">{{ row[field] ?? '-' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <section class="panel">
      <div class="panel-head">
        <h2>5. 导入文本结果</h2>
        <p>粘贴原始文本结果，导入到排行榜。如果需要配置指标计算方式，将会弹出配置界面。</p>
      </div>

      <div class="controls one-line">
        <label class="full-width">
          结果文本
          <textarea
            v-model="textImportResultsText"
            rows="10"
            placeholder="粘贴从模型输出中复制的原始结果文本"
          ></textarea>
        </label>
      </div>

      <div class="controls">
        <label> 排行榜 ID:
          <input type="number" v-model.number="textImportLeaderboardId">
        </label>
        <label> 任务 ID:
          <input type="number" v-model.number="textImportTaskId">
        </label>
        <label> 数据集 ID:
          <input type="number" v-model.number="textImportDatasetId">
        </label>
        <label> LLM 模型 ID:
          <input type="number" v-model.number="textImportLlmModelId">
        </label>
        <label> 文件名:
          <input type="text" v-model="textImportFileName">
        </label>
      </div>

      <div class="actions-row">
        <button class="btn primary" @click="importText" :disabled="textImportLoading || !textImportResultsText.trim()">
          {{ textImportLoading ? '导入中...' : '导入文本结果' }}
        </button>
      </div>

      <p v-if="textImportError" class="error-msg">{{ textImportError }}</p>
      <p v-if="textImportSuccess" class="success-msg">{{ textImportSuccess }}</p>
    </section>

    <!-- Metric Configuration Modal -->
    <div v-if="showMetricConfigModal" class="modal-overlay">
      <div class="modal">
        <h3>配置指标计算方法</h3>
        <p>检测到新的任务、数据集或指标组合，请选择平均指标的计算方法。</p>

        <div class="form-group">
          <label>任务 ID: {{ metricConfigTaskId }}</label>
          <label>数据集 ID: {{ metricConfigDatasetId }}</label>
        </div>

        <div class="form-group">
          <label>可用指标: {{ metricConfigParsedMetrics.join(', ') }}</label>
        </div>

        <div class="form-group">
          <label>选择计算方法:</label>
          <label>
            <input type="radio" value="average" v-model="selectedAggregationMethod"> 平均值
          </label>
          <label>
            <input type="radio" value="weighted" v-model="selectedAggregationMethod"> 加权平均
          </label>
          <label>
            <input type="radio" value="custom_formula" v-model="selectedAggregationMethod"> 自定义公式
          </label>
        </div>

        <div v-if="selectedAggregationMethod === 'weighted'" class="form-group">
          <h4>设置指标权重 (总和应为 1.0)</h4>
          <div v-for="metric in metricConfigParsedMetrics" :key="`weight-${metric}`">
            <label>{{ metric }}:
              <input type="number" step="0.01" v-model.number="metricWeights[metric]">
            </label>
          </div>
        </div>

        <div v-if="selectedAggregationMethod === 'custom_formula'" class="form-group">
          <label>自定义公式 (使用指标名称作为变量, 例如: (rouge1 + rouge2) / 2):
            <textarea v-model="customFormula" rows="3"></textarea>
          </label>
        </div>

        <p v-if="metricConfigError" class="error-msg">{{ metricConfigError }}</p>
        <p v-if="metricConfigSuccess" class="success-msg">{{ metricConfigSuccess }}</p>

        <div class="actions-row">
          <button class="btn primary" @click="submitMetricConfig">保存配置</button>
          <button class="btn" @click="cancelMetricConfig">取消</button>
        </div>
      </div>
    </div>
  </main>
</template>

<script setup>
import {
  BarController,
  BarElement,
  CategoryScale,
  Chart,
  Legend,
  LinearScale,
  LineController,
  LineElement,
  PointElement,
  RadarController,
  RadialLinearScale,
  Title,
  Tooltip,
} from 'chart.js';
import { computed, nextTick, onMounted, ref, watch } from 'vue';

Chart.register(
  CategoryScale,
  LinearScale,
  BarController,
  BarElement,
  LineController,
  LineElement,
  RadarController,
  RadialLinearScale,
  PointElement,
  Tooltip,
  Legend,
  Title,
);

const GEN_DATASET_KEYS = new Set(['NA', 'EDTSUM', 'URLSum', 'ThaNA']);
const HEADLINES_DATASET_KEYS = new Set(['Headlines']);
const CLASSIFICATION_FIELDS = ['doc_id', 'prompt_0', 'logit_0', 'truth', 'acc', 'f1', 'macro_f1', 'mcc'];
const GENERATION_FIELDS = ['doc_id', 'prompt_0', 'logit_0', 'truth', 'rouge1', 'rouge2', 'rougeL', 'bert_score_f1', 'bart_score'];
const jsonResourceOptions = ['Mainstream', 'SEA'];
const RESOURCE_TO_DATASET_TYPE = {
  Mainstream: '高资源',
  SEA: '低资源',
};

const allRows = ref([]);
const datasetDefinitions = ref([]);
const radarCanvasRef = ref(null);

const availableDatasetNames = ref([]); // Stores all dataset names fetched from /api/datasets
const datasetKeys = ref([]);
const modelNames = ref([]);

const datasetForAvg = ref('');
const datasetForMetric = ref('');
const metricForRanking = ref('avg');
const radarTopN = ref(10);
const radarShowAll = ref(false);
const jsonResourceType = ref('Mainstream');
const jsonDatasetKey = ref('');
const jsonQueryText = ref('');
const selectedPromptExample = ref('');
const jsonPromptExamples = ref([]);
const jsonQueryRows = ref([]);
const jsonResultFields = ref([]);
const jsonLoading = ref(false);
const jsonError = ref('');

const showCreateNewDatasetInput = ref(false); // New ref for controlling visibility
const newDatasetName = ref(''); // New ref for the new dataset name input
const availableLanguages = ref([]); // New ref to store available languages
const selectedLanguage = ref('Unknown'); // New ref for the selected language for new dataset

// New refs for metric configuration modal
const showMetricConfigModal = ref(false);
const metricConfigTaskId = ref(null);
const metricConfigDatasetId = ref(null);
const metricConfigParsedMetrics = ref([]);
const selectedAggregationMethod = ref('average'); // 'average', 'weighted', 'custom_formula'
const customFormula = ref('');
const metricWeights = ref({}); // { metric_name: weight }
const metricConfigError = ref('');
const metricConfigSuccess = ref('');

const textImportResultsText = ref('');
const textImportLeaderboardId = ref(1); // Default to 1 for convenience
const textImportTaskId = ref(1); // Default to 1 for convenience
const textImportDatasetId = ref(1); // Default to 1 for convenience
const textImportLlmModelId = ref(1); // Default to 1 for convenience
const textImportFileName = ref('results.txt');
const textImportLoading = ref(false);
const textImportError = ref('');
const textImportSuccess = ref('');

let radarChart = null;
let avgRankingChart = null;
let metricRankingChart = null;

const metricOptionsForSelectedDataset = computed(() => getMetricOptionsByDataset(datasetForMetric.value));
const jsonDatasetOptions = computed(() => {
  const type = RESOURCE_TO_DATASET_TYPE[jsonResourceType.value];
  const fromDefs = datasetDefinitions.value
    .filter((d) => !type || d.resource_type === type)
    .map((d) => d.dataset_key);
  const unique = [...new Set(fromDefs)];

  return unique.length ? unique : datasetKeys.value;
});

const rowsByDataset = computed(() => {
  const map = {};
  for (const row of allRows.value) {
    const key = row.dataset;
    if (!map[key]) map[key] = [];
    map[key].push(row);
  }
  return map;
});

const avgRanking = computed(() => {
  const dataset = datasetForAvg.value;
  const rows = rowsByDataset.value[dataset] || [];

  return rows
    .map((row) => ({
      model: row.model,
      dataset: row.dataset,
      value: resolveMetricValue(row, 'avg'),
    }))
    .filter((r) => r.value !== null)
    .sort((a, b) => b.value - a.value);
});

const metricRanking = computed(() => {
  const dataset = datasetForMetric.value;
  const metric = metricForRanking.value;
  const rows = rowsByDataset.value[dataset] || [];

  return rows
    .map((row) => ({
      model: row.model,
      dataset: row.dataset,
      metric,
      value: resolveMetricValue(row, metric),
    }))
    .filter((r) => r.value !== null)
    .sort((a, b) => b.value - a.value);
});

const radarModelOrder = computed(() => {
  const modelStats = {};

  for (const row of allRows.value) {
    const value = resolveAvg(row);
    if (value === null) continue;

    if (!modelStats[row.model]) {
      modelStats[row.model] = { sum: 0, count: 0 };
    }

    modelStats[row.model].sum += value;
    modelStats[row.model].count += 1;
  }

  return [...modelNames.value].sort((a, b) => {
    const avgA = modelStats[a] ? modelStats[a].sum / modelStats[a].count : -Infinity;
    const avgB = modelStats[b] ? modelStats[b].sum / modelStats[b].count : -Infinity;
    if (avgB !== avgA) return avgB - avgA;
    return a.localeCompare(b);
  });
});

const radarVisibleModels = computed(() => {
  if (radarShowAll.value) return radarModelOrder.value;

  const maxCount = radarModelOrder.value.length || 1;
  const n = Math.max(1, Math.min(maxCount, Number(radarTopN.value) || 10));
  return radarModelOrder.value.slice(0, n);
});

function toNumber(v) {
  if (v === null || v === undefined || v === '') return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function resolveAvg(row) {
  return toNumber(row.avg);
}

function resolveMetricValue(row, metric) {
  if (metric === 'avg') return resolveAvg(row);
  return toNumber(row[metric]);
}

function getMetricOptionsByDataset(dataset) {
  if (HEADLINES_DATASET_KEYS.has(dataset)) return ['avg_f1'];
  if (GEN_DATASET_KEYS.has(dataset)) return ['avg', 'rouge1', 'rouge2', 'rougeL', 'bert', 'bart'];
  return ['avg', 'acc', 'f1', 'macro_f1'];
}

function formatMetric(v) {
  if (v === null || v === undefined || Number.isNaN(v)) return '-';
  return Number(v).toFixed(4);
}

function truncatePrompt(text, maxLength = 90) {
  if (!text) return '';
  return text.length > maxLength ? `${text.slice(0, maxLength)}...` : text;
}

function getDatasetOrder() {
  const ordered = [];
  const inRows = new Set(datasetKeys.value);
  for (const ds of datasetDefinitions.value) {
    if (inRows.has(ds.dataset_key) && !ordered.includes(ds.dataset_key)) {
      ordered.push(ds.dataset_key);
    }
  }
  for (const ds of datasetKeys.value) {
    if (!ordered.includes(ds)) ordered.push(ds);
  }
  return ordered;
}

function buildRadarData() {
  const orderedDatasets = getDatasetOrder();
  const modelToDataset = {};

  for (const row of allRows.value) {
    if (!modelToDataset[row.model]) modelToDataset[row.model] = {};
    modelToDataset[row.model][row.dataset] = resolveAvg(row);
  }

  const datasets = radarVisibleModels.value.map((model, idx) => {
    const hue = (idx * 37) % 360;
    return {
      label: model,
      data: orderedDatasets.map((dataset) => modelToDataset[model]?.[dataset] ?? 0),
      showLine: true,
      fill: false,
      borderColor: `hsla(${hue}, 78%, 46%, 0.38)`,
      backgroundColor: 'transparent',
      pointRadius: 2,
      pointHoverRadius: 3,
      pointBackgroundColor: `hsla(${hue}, 78%, 46%, 0.72)`,
      borderWidth: 1.2,
      tension: 0.3,
    };
  });

  return {
    labels: orderedDatasets,
    datasets,
  };
}

const radarConnectPlugin = {
  id: 'radar-connect-plugin',
  afterDatasetsDraw(chart) {
    const { ctx } = chart;

    chart.data.datasets.forEach((dataset, datasetIndex) => {
      const meta = chart.getDatasetMeta(datasetIndex);
      const points = meta?.data || [];
      if (meta.hidden || points.length < 2) return;

      const visiblePoints = points
        .map((pt) => pt.getProps(['x', 'y', 'skip'], true))
        .filter((pt) => !pt.skip);

      if (visiblePoints.length < 2) return;

      ctx.save();
      ctx.strokeStyle = dataset.borderColor || 'rgba(37, 99, 235, 0.38)';
      ctx.lineWidth = Number(dataset.borderWidth) || 1.2;
      ctx.beginPath();

      ctx.moveTo(visiblePoints[0].x, visiblePoints[0].y);
      for (let i = 1; i < visiblePoints.length; i += 1) {
        ctx.lineTo(visiblePoints[i].x, visiblePoints[i].y);
      }
      ctx.closePath();
      ctx.stroke();
      ctx.restore();
    });
  },
};

function renderRadar() {
  const canvas = radarCanvasRef.value || document.getElementById('radarChart');
  if (!canvas) {
    console.warn('Radar canvas not found');
    return;
  }
  
  const ctx = canvas.getContext('2d');
  if (!ctx) {
    console.warn('Failed to get canvas context');
    return;
  }
  
  if (radarChart) radarChart.destroy();

  radarChart = new Chart(ctx, {
    type: 'radar',
    data: buildRadarData(),
    plugins: [radarConnectPlugin],
    options: {
      maintainAspectRatio: false,
      elements: {
        line: {
          borderWidth: 2,
          tension: 0,
          fill: false,
        },
      },
      scales: {
        r: {
          beginAtZero: true,
          suggestedMax: 1,
          pointLabels: { font: { size: 11 } },
          ticks: { backdropColor: 'transparent' },
        },
      },
      plugins: {
        legend: {
          position: 'right',
          labels: {
            boxWidth: 10,
            boxHeight: 10,
            font: { size: 10 },
          },
        },
        title: {
          display: true,
          text: '所有模型在所有数据集上的 avg 雷达图',
        },
      },
    },
  });
}

function renderAvgRankingBar() {
  const ctx = document.getElementById('avgRankingChart');
  if (!ctx) return;
  if (avgRankingChart) avgRankingChart.destroy();

  avgRankingChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: avgRanking.value.map((r) => r.model),
      datasets: [
        {
          label: `${datasetForAvg.value} · avg`,
          data: avgRanking.value.map((r) => r.value),
          backgroundColor: 'rgba(13, 148, 136, 0.66)',
          borderColor: 'rgba(15, 118, 110, 1)',
          borderWidth: 1,
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      plugins: {
        title: {
          display: true,
          text: `${datasetForAvg.value} 数据集下模型 avg 排序`,
        },
        legend: { display: false },
      },
      scales: {
        y: { beginAtZero: true },
      },
    },
  });
}

function onDatasetForAvgChange(event) {
  const selectedValue = event.target.value;
  if (selectedValue === '__CREATE_NEW_DATASET__') {
    showCreateNewDatasetInput.value = true;
    datasetForAvg.value = ''; // Clear selection
  } else {
    showCreateNewDatasetInput.value = false;
    renderAvgRankingBar();
  }
}

function renderMetricRankingBar() {
  const ctx = document.getElementById('metricRankingChart');
  if (!ctx) return;
  if (metricRankingChart) metricRankingChart.destroy();

  metricRankingChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: metricRanking.value.map((r) => r.model),
      datasets: [
        {
          label: `${datasetForMetric.value} · ${metricForRanking.value}`,
          data: metricRanking.value.map((r) => r.value),
          backgroundColor: 'rgba(59, 130, 246, 0.66)',
          borderColor: 'rgba(37, 99, 235, 1)',
          borderWidth: 1,
        },
      ],
    },
    options: {
      maintainAspectRatio: false,
      plugins: {
        title: {
          display: true,
          text: `${datasetForMetric.value} 数据集下模型 ${metricForRanking.value} 排序`,
        },
        legend: { display: false },
      },
      scales: {
        y: { beginAtZero: true },
      },
    },
  });
}

function onDatasetForMetricChange(event) {
  const selectedValue = event.target.value;
  if (selectedValue === '__CREATE_NEW_DATASET__') {
    showCreateNewDatasetInput.value = true;
    datasetForMetric.value = ''; // Clear selection to avoid showing old data
  } else {
    showCreateNewDatasetInput.value = false;
    const options = getMetricOptionsByDataset(selectedValue);
    if (!options.includes(metricForRanking.value)) {
      metricForRanking.value = options[0];
    }
    renderMetricRankingBar();
  }
}

async function createNewDataset() {
  const name = newDatasetName.value.trim();
  if (!name) {
    alert('数据集名称不能为空');
    return;
  }

  try {
    const res = await fetch('/api/datasets', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ dataset_name: name, language_name: selectedLanguage.value }), // New: include language_name
    });

    const payload = await res.json();

    if (!res.ok) {
      alert(`创建数据集失败: ${payload.message || '未知错误'}`);
      return;
    }

    alert('数据集创建成功！');
    newDatasetName.value = '';
    showCreateNewDatasetInput.value = false;
    await loadData(); // Reload all data to refresh dataset lists
    datasetForMetric.value = payload.dataset.dataset_name; // Select the newly created dataset
    // Trigger change handler for metric options based on the newly selected dataset
    const options = getMetricOptionsByDataset(payload.dataset.dataset_name);
    if (!options.includes(metricForRanking.value)) {
      metricForRanking.value = options[0];
    }
    renderMetricRankingBar();
  } catch (error) {
    alert(`创建数据集失败: ${error}`);
  }
}

async function loadPromptExamples() {
  if (!jsonDatasetKey.value) return;

  jsonError.value = '';

  try {
    const params = new URLSearchParams({
      field: 'prompt_0',
      limit: '20',
    });

    const res = await fetch(`/api/json-prompt-examples/${jsonResourceType.value}/${jsonDatasetKey.value}?${params}`);
    const payload = await res.json();

    if (!res.ok) {
      jsonPromptExamples.value = [];
      jsonError.value = payload.error || '加载样例 prompt 失败';
      return;
    }

    jsonPromptExamples.value = Array.isArray(payload.prompts) ? payload.prompts : [];
  } catch (error) {
    jsonPromptExamples.value = [];
    jsonError.value = `加载样例 prompt 失败: ${error}`;
  }
}

function syncJsonDatasetKey() {
  const options = jsonDatasetOptions.value;
  if (!options.length) {
    jsonDatasetKey.value = '';
    return;
  }

  if (!options.includes(jsonDatasetKey.value)) {
    if (jsonResourceType.value === 'Mainstream' && options.includes('ACL18')) {
      jsonDatasetKey.value = 'ACL18';
      return;
    }
    jsonDatasetKey.value = options[0];
  }
}

function onJsonResourceTypeChange() {
  syncJsonDatasetKey();
  selectedPromptExample.value = '';
  loadPromptExamples();
}

function onJsonDatasetKeyChange() {
  selectedPromptExample.value = '';
  loadPromptExamples();
}

function applyPromptExample(promptText) {
  if (!promptText) return;
  jsonQueryText.value = promptText;
}

function inferJsonFields(rows) {
  const keySet = new Set();
  rows.forEach((row) => {
    Object.keys(row || {}).forEach((key) => {
      if (key !== 'model_name') keySet.add(key);
    });
  });

  if (keySet.has('rouge1')) {
    return GENERATION_FIELDS.filter((key) => keySet.has(key));
  }

  if (keySet.has('acc')) {
    return CLASSIFICATION_FIELDS.filter((key) => keySet.has(key));
  }

  return [...keySet];
}

function flattenJsonQueryResult(payload) {
  const models = Array.isArray(payload?.models) ? payload.models : [];
  const rows = [];

  models.forEach((modelItem) => {
    const modelName = modelItem?.model_name || '-';
    const records = Array.isArray(modelItem?.records) ? modelItem.records : [];

    records.forEach((record) => {
      rows.push({
        model_name: modelName,
        ...record,
      });
    });
  });

  return rows;
}

async function runJsonQuery() {
  const prompt = jsonQueryText.value.trim();
  if (!prompt) {
    jsonError.value = '请输入 prompt 或从下拉样例中选择';
    return;
  }

  jsonLoading.value = true;
  jsonError.value = '';
  jsonQueryRows.value = [];
  jsonResultFields.value = [];

  try {
    const params = new URLSearchParams({
      field: 'prompt_0',
      q: prompt,
      limit: '0',
    });

    const res = await fetch(`/api/json-query-all/${jsonResourceType.value}/${jsonDatasetKey.value}?${params}`);
    const payload = await res.json();

    if (!res.ok) {
      jsonError.value = payload.error || '查询失败';
      return;
    }

    const rows = flattenJsonQueryResult(payload);
    jsonQueryRows.value = rows;
    jsonResultFields.value = inferJsonFields(rows);

    if (!rows.length) {
      jsonError.value = '未查询到匹配记录';
    }
  } catch (error) {
    jsonError.value = `查询失败: ${error}`;
  } finally {
    jsonLoading.value = false;
  }
}

async function loadData() {
  const [rowsRes, defsRes, allDatasetsRes, allLanguagesRes] = await Promise.all([
    fetch('/api/leaderboard'),
    fetch('/api/datasets'),
    fetch('/api/datasets'), // Fetch all datasets from the new endpoint
    fetch('/api/datasets/languages'), // New: Fetch all languages
  ]);

  const rows = await rowsRes.json();
  const defs = await defsRes.json();
  const allDatasets = await allDatasetsRes.json(); // New fetch result
  const allLanguages = await allLanguagesRes.json(); // New: language fetch result

  allRows.value = Array.isArray(rows) ? rows : [];
  datasetDefinitions.value = Array.isArray(defs) ? defs : [];
  availableDatasetNames.value = Array.isArray(allDatasets) ? allDatasets.map(d => d.dataset_name) : [];
  availableLanguages.value = Array.isArray(allLanguages) ? allLanguages.map(l => l.language_name) : []; // Populate availableLanguages
  if (availableLanguages.value.length > 0) {
    selectedLanguage.value = availableLanguages.value[0]; // Set default selected language
  }

  // Combine dataset keys from allRows and availableDatasetNames
  const combinedDatasetKeys = new Set();
  allRows.value.map((r) => r.dataset.replace(/\s*\(lang_id=\d+\)/, '')).forEach(key => combinedDatasetKeys.add(key));
  availableDatasetNames.value.forEach(key => combinedDatasetKeys.add(key));
  datasetKeys.value = [...combinedDatasetKeys].sort();

  modelNames.value = [...new Set(allRows.value.map((r) => r.model))].sort();

  datasetForAvg.value = datasetKeys.value[0] || '';
  datasetForMetric.value = datasetKeys.value[0] || '';
  jsonDatasetKey.value = datasetKeys.value.includes('ACL18') ? 'ACL18' : (datasetKeys.value[0] || '');
  syncJsonDatasetKey();

  const initialOptions = getMetricOptionsByDataset(datasetForMetric.value);
  metricForRanking.value = initialOptions[0] || 'avg';

  await loadPromptExamples();

  // Ensure DOM is ready before rendering charts
  await nextTick();
  
  renderRadar();
  renderAvgRankingBar();
  renderMetricRankingBar();
}

watch(avgRanking, () => {
  renderAvgRankingBar();
});

watch(metricRanking, () => {
  renderMetricRankingBar();
});

watch([radarTopN, radarShowAll], () => {
  renderRadar();
});

onMounted(loadData);

  async function importText() {
    textImportLoading.value = true;
    textImportError.value = '';
    textImportSuccess.value = '';
    metricConfigError.value = '';
    metricConfigSuccess.value = '';

    const payload = {
      results_text: textImportResultsText.value,
      file_name: textImportFileName.value,
      leaderboard_id: textImportLeaderboardId.value,
      task_id: textImportTaskId.value,
      dataset_id: textImportDatasetId.value,
      llm_model_id: textImportLlmModelId.value,
      dry_run: false, // Initial import is not dry run
    };

    try {
      const res = await fetch('/api/import/text', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(payload),
      });

      const result = await res.json();

      if (result.status === 'success') {
        if (result.need_config) {
          showMetricConfigModal.value = true;
          metricConfigTaskId.value = result.task_id;
          metricConfigDatasetId.value = result.dataset_id;
          metricConfigParsedMetrics.value = result.parsed_metrics || [];
          selectedAggregationMethod.value = result.current_method || 'average';
          customFormula.value = result.current_formula || '';
          metricWeights.value = result.current_weights || {};
          textImportSuccess.value = '请配置指标计算方法。';
        } else {
          textImportSuccess.value = result.message || '文本导入成功。';
          await loadData();
        }
      } else if (result.status === 'duplicate') {
        textImportError.value = result.message || '重复导入。';
      } else {
        textImportError.value = result.message || '文本导入失败。';
      }
    } catch (error) {
      textImportError.value = `导入请求失败: ${error}`;
    } finally {
      textImportLoading.value = false;
    }
  }

  async function submitMetricConfig() {
    metricConfigError.value = '';
    metricConfigSuccess.value = '';

    const configPayload = {
      task_id: metricConfigTaskId.value,
      dataset_id: metricConfigDatasetId.value,
      metric_names: metricConfigParsedMetrics.value,
      aggregation_method: selectedAggregationMethod.value,
      aggregation_formula: selectedAggregationMethod.value === 'custom_formula' ? customFormula.value : null,
      weights: selectedAggregationMethod.value === 'weighted' ? metricWeights.value : {},
    };

    // Basic validation
    if (selectedAggregationMethod.value === 'custom_formula' && !customFormula.value.trim()) {
      metricConfigError.value = '自定义公式不能为空。';
      return;
    }
    if (selectedAggregationMethod.value === 'weighted') {
      const totalWeight = Object.values(metricWeights.value).reduce((sum, w) => sum + (Number(w) || 0), 0);
      if (Math.abs(totalWeight - 1.0) > 1e-6) {
        metricConfigError.value = '加权平均的权重总和必须为 1.0。';
        return;
      }
    }

    try {
      const res = await fetch('/api/import/configure_metric_config', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(configPayload),
      });

      const result = await res.json();

      if (res.ok && result.status === 'success') {
        metricConfigSuccess.value = result.message || '指标配置保存成功！';
        showMetricConfigModal.value = false;
        // After successful configuration, re-attempt the text import
        await importText(); 
      } else {
        metricConfigError.value = result.message || '保存配置失败。';
      }
    } catch (error) {
      metricConfigError.value = `配置请求失败: ${error}`;
    }
  }

  function cancelMetricConfig() {
    showMetricConfigModal.value = false;
    metricConfigError.value = '';
    metricConfigSuccess.value = '';
    textImportError.value = '指标配置已取消，导入未完成。'; // Inform user that import is not complete
  }
</script>
