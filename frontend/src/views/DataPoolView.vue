<template>
  <div class="page">
    <h1>数据池</h1>
    <div v-if="error" class="error">{{ error }}</div>

    <div class="toolbar">
      <label>
        <input type="checkbox" v-model="onlyMine" />
        只看我创建的
      </label>
      <button :disabled="loading" @click="refresh">刷新</button>
    </div>

    <div class="grid">
      <div class="card">
        <h2>记录列表</h2>
        <div class="small">count: {{ entries.length }}</div>
        <div class="list">
          <button
            v-for="e in entries"
            :key="e.id"
            class="item"
            @click="selectEntry(e)"
          >
            #{{ e.id }} {{ e.llm_model_name }} / {{ e.task_name }} / {{ e.dataset_name }}
          </button>
        </div>
      </div>

      <div class="card" v-if="selected">
        <h2>指标详情</h2>
        <div class="small">
          entry_id: {{ selected.id }} | batch_id: {{ selected.batch_id }} | source: {{ selected.source_kind }}
        </div>
        <div class="toolbar">
          <button :disabled="loading" @click="deleteSelected">删除该记录</button>
        </div>
        <table class="table" v-if="metrics.length">
          <thead>
            <tr>
              <th>metric</th>
              <th>value</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="m in metrics" :key="m.metric_name">
              <td>{{ m.metric_name }}</td>
              <td>{{ m.metric_value }}</td>
            </tr>
          </tbody>
        </table>
        <div class="small" v-else>暂无指标</div>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios';
import { defineComponent, onMounted, ref, watch } from 'vue';

export default defineComponent({
  name: 'DataPoolView',
  setup() {
    const error = ref('');
    const loading = ref(false);
    const onlyMine = ref(false);
    const entries = ref([]);
    const selected = ref(null);
    const metrics = ref([]);

    const refresh = async () => {
      error.value = '';
      loading.value = true;
      try {
        const resp = await axios.get('/data_pool/', {
          params: { only_mine: onlyMine.value },
        });
        entries.value = (resp.data && resp.data.entries) || [];
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载失败';
      } finally {
        loading.value = false;
      }
    };

    const selectEntry = async (e) => {
      selected.value = e;
      metrics.value = [];
      error.value = '';
      try {
        const resp = await axios.get(`/data_pool/${e.id}/metrics`);
        metrics.value = (resp.data && resp.data.metrics) || [];
      } catch (err) {
        error.value = (err && err.response && err.response.data && err.response.data.message) || (err && err.message) || '加载失败';
      }
    };

    const deleteSelected = async () => {
      if (!selected.value) return;
      loading.value = true;
      error.value = '';
      try {
        await axios.delete(`/data_pool/${selected.value.id}`);
        selected.value = null;
        metrics.value = [];
        await refresh();
      } catch (err) {
        error.value = (err && err.response && err.response.data && err.response.data.message) || (err && err.message) || '删除失败';
      } finally {
        loading.value = false;
      }
    };

    onMounted(async () => {
      try {
        await axios.get('/auth/me');
        await refresh();
      } catch (e) {
        window.location.href = '/login';
      }
    });

    watch([onlyMine], async () => {
      await refresh();
    });

    return {
      error,
      loading,
      onlyMine,
      entries,
      selected,
      metrics,
      refresh,
      selectEntry,
      deleteSelected,
    };
  },
});
</script>

<style scoped>
.page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}
h1 {
  margin: 0;
  font-size: 28px;
  font-weight: 800;
  color: var(--text-main);
}
.toolbar {
  display: flex;
  align-items: center;
  gap: 16px;
  background: var(--surface);
  padding: 16px 24px;
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--border);
}
.toolbar label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
}
.toolbar button {
  padding: 8px 16px;
  background: var(--surface);
  color: var(--text-main);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font-weight: 600;
  transition: all 0.2s;
}
.toolbar button:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.06);
}
.grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
}
@media (max-width: 768px) {
  .grid {
    grid-template-columns: 1fr;
  }
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  padding: 24px;
  box-shadow: var(--shadow-sm);
}
.card h2 {
  margin: 0 0 8px;
  font-size: 18px;
  font-weight: 700;
}
.list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 16px;
  max-height: 400px;
  overflow: auto;
}
.item {
  text-align: left;
  padding: 12px 16px;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text-main);
  transition: all 0.2s;
  font-size: 14px;
  font-weight: 500;
}
.item:hover {
  border-color: var(--primary);
  background: rgba(139, 61, 255, 0.16);
}
.table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  margin-top: 16px;
}
.table th, .table td {
  border-bottom: 1px solid var(--border);
  padding: 12px 16px;
  text-align: left;
}
.table th {
  background: rgba(255, 255, 255, 0.06);
  font-weight: 600;
  color: var(--text-muted);
  text-transform: uppercase;
  font-size: 12px;
}
.table tbody tr:hover {
  background: rgba(255, 255, 255, 0.04);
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
  margin-bottom: 12px;
}
</style>
