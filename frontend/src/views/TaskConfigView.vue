<template>
  <div class="task-config-view">
    <h1>任务配置中心</h1>
    <form @submit.prevent="submitTaskConfig">
      <div>
        <label for="taskName">任务名称:</label>
        <input type="text" v-model="taskConfig.task_name" required />
      </div>
      <div>
        <label for="taskType">任务类型:</label>
        <select v-model="taskConfig.task_type_id" required>
          <option v-for="type in taskTypes" :key="type.id" :value="type.id">{{ type.name }}</option>
        </select>
      </div>
      <div>
        <label for="metrics">指标:</label>
        <textarea v-model="taskConfig.metric_list" required></textarea>
      </div>
      <div>
        <label for="aggregationFormula">聚合公式:</label>
        <input type="text" v-model="taskConfig.aggregation_formula" required />
      </div>
      <button type="submit">提交任务配置</button>
    </form>
    <div v-if="message">{{ message }}</div>
  </div>
</template>

<script lang="ts">
import { defineComponent, ref } from 'vue';
import { useStore } from 'vuex';

export default defineComponent({
  name: 'TaskConfigView',
  setup() {
    const store = useStore();
    const taskConfig = ref({
      task_name: '',
      task_type_id: '',
      metric_list: '',
      aggregation_formula: ''
    });
    const message = ref('');

    const submitTaskConfig = async () => {
      try {
        await store.dispatch('taskConfig/addTaskConfig', taskConfig.value);
        message.value = '任务配置已成功提交！';
      } catch (error) {
        message.value = '提交任务配置时出错。';
      }
    };

    return {
      taskConfig,
      submitTaskConfig,
      message
    };
  }
});
</script>

<style scoped>
.task-config-view {
  max-width: 600px;
  margin: auto;
}
.task-config-view form {
  display: flex;
  flex-direction: column;
}
.task-config-view div {
  margin-bottom: 1em;
}
</style>