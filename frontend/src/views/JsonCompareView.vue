<template>
  <div class="page">
    <div class="head">
      <div>
        <h1>JSON 结果对比</h1>
        <div class="small">基于 Results_json 导入的样本级 JSON，按 prompt 子串对比各模型输出</div>
      </div>
      <div class="head-actions">
        <button :disabled="importingAll" @click="importAllJson">{{ importingAll ? '导入中...' : '一键导入全部JSON' }}</button>
      </div>
    </div>

    <div v-if="message" class="small">{{ message }}</div>
    <div v-if="error" class="error">{{ error }}</div>

    <div class="card">
      <div class="form-grid">
        <label>
          资源类型
          <select v-model="resourceType">
            <option value="SEA">SEA</option>
            <option value="Mainstream">Mainstream</option>
          </select>
        </label>
        <label>
          数据集
          <select v-model="datasetKey">
            <option value="">请选择</option>
            <option v-for="d in datasets" :key="`ds-${d.dataset_key}`" :value="d.dataset_key">
              {{ d.dataset_key }} ({{ d.files_count }})
            </option>
          </select>
        </label>
        <label>
          查询字段
          <select v-model="queryField">
            <option value="prompt_0">prompt_0</option>
            <option value="truth">truth</option>
            <option value="doc_id">doc_id</option>
          </select>
        </label>
      </div>

      <div class="form-grid">
        <label class="full">
          prompt（子串匹配）
          <input v-model="queryText" placeholder="可输入或从示例选择" />
        </label>
      </div>

      <div class="form-grid">
        <label class="full">
          prompt 示例
          <select v-model="selectedExample" :disabled="!promptExamples.length">
            <option value="">请选择</option>
            <option v-for="p in promptExamples" :key="`p-${p}`" :value="p">{{ p }}</option>
          </select>
        </label>
        <button :disabled="querying || !datasetKey" @click="runCompare">{{ querying ? '查询中...' : '生成对比表格' }}</button>
      </div>
    </div>

    <div class="card" v-if="columns.length">
      <div class="small">返回 {{ rows.length }} 行（matched=false 表示该模型未找到匹配记录）</div>
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th v-for="c in columns" :key="`col-${c}`">{{ c }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, idx) in rows" :key="`row-${idx}`">
              <td v-for="c in columns" :key="`cell-${idx}-${c}`">{{ r[c] }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios';
import { defineComponent, onMounted, ref, watch } from 'vue';

export default defineComponent({
  name: 'JsonCompareView',
  setup() {
    const error = ref('');
    const message = ref('');

    const importingAll = ref(false);

    const resourceType = ref('SEA');
    const datasets = ref([]);
    const datasetKey = ref('');

    const promptExamples = ref([]);
    const selectedExample = ref('');

    const queryField = ref('prompt_0');
    const queryText = ref('');
    const querying = ref(false);

    const columns = ref([]);
    const rows = ref([]);

    const loadDatasets = async () => {
      const resp = await axios.get('/json_library/datasets', { params: { resource_type: resourceType.value } });
      datasets.value = Array.isArray(resp.data) ? resp.data : [];
    };

    const loadPromptExamples = async () => {
      if (!datasetKey.value) {
        promptExamples.value = [];
        return;
      }
      const resp = await axios.get('/json_library/prompt_examples', {
        params: { resource_type: resourceType.value, dataset_key: datasetKey.value, limit: 20, per_model_limit: 5 },
      });
      promptExamples.value = (resp.data && resp.data.prompts) || [];
    };

    const importAllJson = async () => {
      importingAll.value = true;
      error.value = '';
      message.value = '';
      try {
        const resp = await axios.post('/json_library/import_all', { dry_run: false });
        message.value = `导入完成：processed=${resp.data.processed_files} imported=${resp.data.imported_files} skipped=${resp.data.skipped_files} failed=${(resp.data.failed || []).length}`;
        await loadDatasets();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '导入失败';
      } finally {
        importingAll.value = false;
      }
    };

    const runCompare = async () => {
      querying.value = true;
      error.value = '';
      message.value = '';
      columns.value = [];
      rows.value = [];
      try {
        const resp = await axios.get('/json_library/compare', {
          params: {
            resource_type: resourceType.value,
            dataset_key: datasetKey.value,
            query_field: queryField.value,
            query_text: queryText.value,
          },
        });
        columns.value = (resp.data && resp.data.columns) || [];
        rows.value = (resp.data && resp.data.rows) || [];
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '查询失败';
      } finally {
        querying.value = false;
      }
    };

    watch(resourceType, async () => {
      datasetKey.value = '';
      promptExamples.value = [];
      selectedExample.value = '';
      columns.value = [];
      rows.value = [];
      await loadDatasets();
    });

    watch(datasetKey, async () => {
      selectedExample.value = '';
      columns.value = [];
      rows.value = [];
      await loadPromptExamples();
    });

    watch(selectedExample, async () => {
      if (selectedExample.value) queryText.value = selectedExample.value;
    });

    onMounted(async () => {
      try {
        await axios.get('/auth/me');
        await loadDatasets();
      } catch (e) {
        error.value = '请先登录';
      }
    });

    return {
      error,
      message,
      importingAll,
      resourceType,
      datasets,
      datasetKey,
      promptExamples,
      selectedExample,
      queryField,
      queryText,
      querying,
      columns,
      rows,
      importAllJson,
      runCompare,
    };
  },
});
</script>

<style scoped>
.page {
  padding: 16px;
}
.head {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
  margin-bottom: 12px;
}
.head-actions {
  display: flex;
  gap: 8px;
}
button {
  background: var(--primary);
  border: none;
  color: #ffffff;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  font-weight: 600;
}
button:not(:disabled):hover {
  background: var(--primary-hover);
}
button:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px;
  margin-bottom: 12px;
}
.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr auto;
  gap: 8px;
  align-items: end;
  margin-bottom: 8px;
}
.form-grid .full {
  grid-column: 1 / -1;
}
.small {
  font-size: 12px;
  color: var(--text-muted);
}
.error {
  color: #ef4444;
  margin-bottom: 10px;
}
.table-wrap {
  overflow: auto;
  max-height: 520px;
}
.table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}
.table th,
.table td {
  border: 1px solid var(--border);
  padding: 6px 8px;
  vertical-align: top;
  word-break: break-word;
}
.table th {
  background: rgba(255, 255, 255, 0.04);
  font-weight: 600;
}
</style>
