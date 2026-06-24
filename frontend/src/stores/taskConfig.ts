import { defineStore } from 'pinia';
import { ref } from 'vue';
import axios from 'axios';

export const useTaskConfigStore = defineStore('taskConfig', () => {
    const taskConfigs = ref([]);
    const loading = ref(false);
    const error = ref(null);

    const fetchTaskConfigs = async () => {
        loading.value = true;
        error.value = null;
        try {
            const response = await axios.get('/api/tasks');
            taskConfigs.value = response.data;
        } catch (err) {
            error.value = 'Failed to fetch task configurations';
        } finally {
            loading.value = false;
        }
    };

    const addTaskConfig = async (taskConfig) => {
        loading.value = true;
        error.value = null;
        try {
            await axios.post('/api/tasks', taskConfig);
            await fetchTaskConfigs(); // Refresh the list after adding
        } catch (err) {
            error.value = 'Failed to add task configuration';
        } finally {
            loading.value = false;
        }
    };

    const updateTaskConfig = async (taskConfig) => {
        loading.value = true;
        error.value = null;
        try {
            await axios.put(`/api/tasks/${taskConfig.task_id}`, taskConfig);
            await fetchTaskConfigs(); // Refresh the list after updating
        } catch (err) {
            error.value = 'Failed to update task configuration';
        } finally {
            loading.value = false;
        }
    };

    return {
        taskConfigs,
        loading,
        error,
        fetchTaskConfigs,
        addTaskConfig,
        updateTaskConfig,
    };
});