<template>
  <div class="page">
    <h1>Leaderboard Dashboard</h1>

    <div v-if="error" class="error">{{ error }}</div>

    <div class="row">
      <div class="card">
        <h2>筛选</h2>
        <div class="form">
          <label>
            Leaderboard
            <select v-model.number="leaderboardId">
              <option v-for="lb in leaderboards" :key="lb.id" :value="lb.id">
                {{ lb.name }}
              </option>
            </select>
          </label>

          <label>
            Task
            <select v-model.number="taskId">
              <option v-for="t in meta.tasks" :key="t.id" :value="t.id">
                {{ t.task_name }}
              </option>
            </select>
          </label>

          <label>
            Dataset
            <select v-model.number="datasetId">
              <option v-for="d in meta.datasets" :key="d.id" :value="d.id">
                {{ d.dataset_name }}
              </option>
            </select>
          </label>

          <label>
            Metric
            <select v-model="metricName">
              <option v-for="m in availableMetrics" :key="m" :value="m">
                {{ m }}
              </option>
            </select>
          </label>

          <label>
            Model（用于对比图）
            <select v-model="selectedModel">
              <option value="">(未选择)</option>
              <option v-for="m in modelOptions" :key="m" :value="m">{{ m }}</option>
            </select>
          </label>

          <button :disabled="loading" @click="refreshAll">刷新</button>
        </div>
      </div>

      <div class="card">
        <h2>导入（本地扫描）</h2>
        <div class="form">
          <label>
            root_dir
            <input v-model="importForm.root_dir" />
          </label>
          <label>
            dataset_json_name
            <input v-model="importForm.dataset_json_name" />
          </label>
          <label>
            results_task_key
            <input v-model="importForm.results_task_key" />
          </label>
          <label>
            dry_run
            <select v-model="importForm.dry_run">
              <option :value="true">true</option>
              <option :value="false">false</option>
            </select>
          </label>
          <button :disabled="loading" @click="runLocalScan">执行导入</button>
        </div>
        <div v-if="importResult" class="small">
          <div>count: {{ importResult.count }}</div>
          <div v-if="importResult.results && importResult.results.length">
            <div v-for="r in importResult.results.slice(0, 5)" :key="r.model_name">
              {{ r.model_name }} - {{ r.status }} - {{ r.import_mode || '' }}
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <h2>导入（CSV 本地路径）</h2>
        <div class="form">
          <label>
            csv_path
            <input v-model="csvImport.csv_path" />
          </label>
          <label>
            task_name（可选）
            <input v-model="csvImport.task_name" />
          </label>
          <label>
            dataset_name（可选）
            <input v-model="csvImport.dataset_name" />
          </label>
          <label>
            dry_run
            <select v-model="csvImport.dry_run">
              <option :value="true">true</option>
              <option :value="false">false</option>
            </select>
          </label>
          <button :disabled="loading" @click="runCsvImport">执行导入</button>
        </div>
        <div v-if="csvImportResult" class="small">
          <div>count: {{ csvImportResult.count }}</div>
          <div v-if="csvImportResult.metrics_count !== undefined">metrics_count: {{ csvImportResult.metrics_count }}</div>
        </div>
      </div>
    </div>

    <div class="row">
      <div class="card">
        <h2>排行榜柱状图（按 {{ metricName }} 排序）</h2>
        <canvas ref="rankingCanvas"></canvas>
      </div>
    </div>

    <div class="row">
      <div class="card">
        <h2>任务维度对比图（同一模型不同任务）</h2>
        <canvas ref="taskCompareCanvas"></canvas>
      </div>
      <div class="card">
        <h2>模型多数据集对比图（同一模型不同数据集）</h2>
        <canvas ref="datasetCompareCanvas"></canvas>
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
import { computed, defineComponent, onBeforeUnmount, onMounted, ref, watch } from 'vue';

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

export default defineComponent({
  name: 'DashboardView',
  setup() {
    const error = ref('');
    const loading = ref(false);

    const leaderboards = ref([]);
    const meta = ref({ tasks: [], datasets: [], metrics: [] });

    const leaderboardId = ref(null);
    const taskId = ref(null);
    const datasetId = ref(null);
    const metricName = ref('avg');
    const selectedModel = ref('');

    const importForm = ref({
      root_dir: String.raw`d:\ProgramData\crofinben-auth-metrics-app\Results_json\SEA`,
      dataset_json_name: 'FilACL18.json',
      results_task_key: 'flare_fbp',
      dry_run: true,
    });
    const importResult = ref(null);
    const csvImport = ref({
      csv_path: String.raw`d:\ProgramData\crofinben-auth-metrics-app\Results_json\results.csv`,
      task_name: '',
      dataset_name: '',
      dry_run: true,
    });
    const csvImportResult = ref(null);

    const rankingCanvas = ref(null);
    const taskCompareCanvas = ref(null);
    const datasetCompareCanvas = ref(null);

    let rankingChart = null;
    let taskCompareChart = null;
    let datasetCompareChart = null;

    const scoresCache = ref([]);
    const rankingsCache = ref([]);
    const availableMetrics = ref(['avg']);

    const modelOptions = computed(() => {
      const set = new Set();
      for (const r of rankingsCache.value) set.add(r.model_name);
      for (const s of scoresCache.value) set.add(s.model_name);
      return Array.from(set).sort((a, b) => a.localeCompare(b));
    });

    const getCssVar = (name, fallback) => {
      if (typeof window === 'undefined') return fallback;
      const v = getComputedStyle(document.documentElement).getPropertyValue(name);
      return (v || '').trim() || fallback;
    };

    const applyChartDefaults = () => {
      const textMain = getCssVar('--text-main', '#ffffff');
      const textMuted = getCssVar('--text-muted', '#e0e0e0');
      const grid = getCssVar('--border', 'rgba(255,255,255,0.12)');

      Chart.defaults.color = textMuted;
      Chart.defaults.borderColor = grid;
      Chart.defaults.plugins.legend.labels.color = textMuted;
      Chart.defaults.plugins.tooltip.backgroundColor = 'rgba(0,0,0,0.92)';
      Chart.defaults.plugins.tooltip.titleColor = textMain;
      Chart.defaults.plugins.tooltip.bodyColor = textMuted;
    };

    const fetchMe = async () => {
      await axios.get('/auth/me');
    };

    const fetchLeaderboards = async () => {
      const resp = await axios.get('/leaderboards/');
      leaderboards.value = resp.data || [];
      if (!leaderboardId.value && leaderboards.value.length) {
        leaderboardId.value = leaderboards.value[0].id;
      }
    };

    const fetchMeta = async () => {
      const resp = await axios.get('/tasks/meta');
      meta.value = resp.data;
      if (!taskId.value && meta.value.tasks.length) taskId.value = meta.value.tasks[0].id;
      if (!datasetId.value && meta.value.datasets.length) datasetId.value = meta.value.datasets[0].id;
    };

    const fetchAvailableMetrics = async () => {
      if (!taskId.value || !datasetId.value) return;
      const resp = await axios.get(`/tasks/${taskId.value}/datasets/${datasetId.value}/metrics`);
      availableMetrics.value = (resp.data && resp.data.metrics) ? resp.data.metrics : ['avg'];
      if (!availableMetrics.value.includes(metricName.value)) {
        metricName.value = 'avg';
      }
    };

    const fetchRankings = async () => {
      if (!leaderboardId.value || !taskId.value || !datasetId.value) return;
      const resp = await axios.get(`/leaderboards/${leaderboardId.value}/rankings`, {
        params: {
          task_id: taskId.value,
          dataset_id: datasetId.value,
          metric_name: metricName.value,
        },
      });
      rankingsCache.value = resp.data.rankings || [];
    };

    const fetchScores = async () => {
      if (!leaderboardId.value) return;
      const resp = await axios.get(`/leaderboards/${leaderboardId.value}/scores`, {
        params: { metric_name: metricName.value },
      });
      scoresCache.value = resp.data.scores || [];
    };

    const renderRankingChart = () => {
      if (!rankingCanvas.value) return;
      applyChartDefaults();
      const textMuted = getCssVar('--text-muted', '#e0e0e0');
      const grid = getCssVar('--border', 'rgba(255,255,255,0.12)');
      const primary = getCssVar('--primary', '#8b3dff');
      const labels = rankingsCache.value.map((r) => r.model_name);
      const values = rankingsCache.value.map((r) => r.value);

      if (rankingChart) rankingChart.destroy();
      rankingChart = new Chart(rankingCanvas.value, {
        type: 'bar',
        data: {
          labels,
          datasets: [
            {
              label: metricName.value,
              data: values,
              backgroundColor: primary,
            },
          ],
        },
        options: {
          responsive: true,
          scales: {
            y: {
              beginAtZero: true,
              ticks: { color: textMuted },
              grid: { color: grid },
            },
            x: {
              ticks: { color: textMuted },
              grid: { color: 'rgba(255,255,255,0.06)' },
            },
          },
        },
      });
    };

    const renderTaskCompareChart = () => {
      if (!taskCompareCanvas.value) return;
      if (!selectedModel.value || !datasetId.value) {
        if (taskCompareChart) taskCompareChart.destroy();
        taskCompareChart = null;
        return;
      }
      applyChartDefaults();
      const textMuted = getCssVar('--text-muted', '#e0e0e0');
      const grid = getCssVar('--border', 'rgba(255,255,255,0.12)');
      const primary = getCssVar('--primary', '#8b3dff');

      const rows = scoresCache.value.filter(
        (s) => s.model_name === selectedModel.value && s.dataset_id === datasetId.value
      );
      const labels = rows.map((r) => r.task_name);
      const values = rows.map((r) => r.value);

      if (taskCompareChart) taskCompareChart.destroy();
      taskCompareChart = new Chart(taskCompareCanvas.value, {
        type: 'radar',
        data: {
          labels,
          datasets: [
            {
              label: selectedModel.value,
              data: values,
              borderColor: primary,
              backgroundColor: 'rgba(139,61,255,0.20)',
              pointBackgroundColor: primary,
            },
          ],
        },
        options: {
          responsive: true,
          scales: {
            r: {
              ticks: { color: textMuted, backdropColor: 'transparent' },
              pointLabels: { color: textMuted },
              grid: { color: grid },
              angleLines: { color: grid },
            },
          },
        },
      });
    };

    const renderDatasetCompareChart = () => {
      if (!datasetCompareCanvas.value) return;
      if (!selectedModel.value || !taskId.value) {
        if (datasetCompareChart) datasetCompareChart.destroy();
        datasetCompareChart = null;
        return;
      }
      applyChartDefaults();
      const textMuted = getCssVar('--text-muted', '#e0e0e0');
      const grid = getCssVar('--border', 'rgba(255,255,255,0.12)');
      const primary = getCssVar('--primary', '#8b3dff');

      const rows = scoresCache.value.filter(
        (s) => s.model_name === selectedModel.value && s.task_id === taskId.value
      );
      const labels = rows.map((r) => r.dataset_name);
      const values = rows.map((r) => r.value);

      if (datasetCompareChart) datasetCompareChart.destroy();
      datasetCompareChart = new Chart(datasetCompareCanvas.value, {
        type: 'radar',
        data: {
          labels,
          datasets: [
            {
              label: selectedModel.value,
              data: values,
              borderColor: primary,
              backgroundColor: 'rgba(139,61,255,0.20)',
              pointBackgroundColor: primary,
            },
          ],
        },
        options: {
          responsive: true,
          scales: {
            r: {
              ticks: { color: textMuted, backdropColor: 'transparent' },
              pointLabels: { color: textMuted },
              grid: { color: grid },
              angleLines: { color: grid },
            },
          },
        },
      });
    };

    const refreshAll = async () => {
      error.value = '';
      loading.value = true;
      try {
        await fetchRankings();
        await fetchScores();
        renderRankingChart();
        renderTaskCompareChart();
        renderDatasetCompareChart();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '刷新失败';
      } finally {
        loading.value = false;
      }
    };

    const runLocalScan = async () => {
      if (!leaderboardId.value || !taskId.value || !datasetId.value) return;
      error.value = '';
      loading.value = true;
      try {
        const payload = {
          leaderboard_id: leaderboardId.value,
          task_id: taskId.value,
          dataset_id: datasetId.value,
          root_dir: importForm.value.root_dir,
          dataset_json_name: importForm.value.dataset_json_name,
          results_task_key: importForm.value.results_task_key,
          dry_run: importForm.value.dry_run,
        };
        const resp = await axios.post('/import/local_scan', payload);
        importResult.value = resp.data;
        if (!importForm.value.dry_run) {
          await refreshAll();
        }
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '导入失败';
      } finally {
        loading.value = false;
      }
    };

    const runCsvImport = async () => {
      if (!leaderboardId.value) return;
      error.value = '';
      loading.value = true;
      try {
        const payload = {
          leaderboard_id: leaderboardId.value,
          csv_path: csvImport.value.csv_path,
          task_name: csvImport.value.task_name || undefined,
          dataset_name: csvImport.value.dataset_name || undefined,
          dry_run: csvImport.value.dry_run,
        };
        const resp = await axios.post('/import/csv_local', payload);
        csvImportResult.value = resp.data;
        if (!csvImport.value.dry_run) {
          await fetchMeta();
          await fetchAvailableMetrics();
          await refreshAll();
        }
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || 'CSV 导入失败';
      } finally {
        loading.value = false;
      }
    };

    onMounted(async () => {
      try {
        applyChartDefaults();
        await fetchMe();
        await fetchLeaderboards();
        await fetchMeta();
        await fetchAvailableMetrics();
        await refreshAll();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '未登录';
        window.location.href = '/login';
      }
    });

    watch([leaderboardId, taskId, datasetId, metricName], async () => {
      if (!leaderboardId.value || !taskId.value || !datasetId.value) return;
      await fetchAvailableMetrics();
      await refreshAll();
    });

    watch([selectedModel], () => {
      renderTaskCompareChart();
      renderDatasetCompareChart();
    });

    onBeforeUnmount(() => {
      if (rankingChart) rankingChart.destroy();
      if (taskCompareChart) taskCompareChart.destroy();
      if (datasetCompareChart) datasetCompareChart.destroy();
    });

    return {
      error,
      loading,
      leaderboards,
      meta,
      leaderboardId,
      taskId,
      datasetId,
      metricName,
      availableMetrics,
      selectedModel,
      modelOptions,
      importForm,
      importResult,
      rankingCanvas,
      taskCompareCanvas,
      datasetCompareCanvas,
      refreshAll,
      runLocalScan,
      csvImport,
      csvImportResult,
      runCsvImport,
    };
  },
});
</script>

<style scoped>
.page {
  padding: 16px;
}
.row {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
  align-items: stretch;
}
.card {
  flex: 1;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px;
}
.form {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px 12px;
}
label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 14px;
}
input,
select {
  padding: 6px 8px;
  border-radius: 6px;
}
button {
  padding: 8px 10px;
  border-radius: 6px;
  border: none;
  background: var(--primary);
  color: white;
  cursor: pointer;
}
button:not(:disabled):hover {
  background: var(--primary-hover);
}
button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.error {
  color: #ef4444;
  margin-bottom: 12px;
}
.small {
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-muted);
}
</style>
