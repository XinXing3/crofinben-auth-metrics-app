<template>
  <div class="workbench-page">
    <!-- Hero Section -->
    <div class="hero-section">
      <h1 class="hero-title">你要评估什么项目？</h1>
      <p class="hero-subtitle">创建、管理并比较你的所有大模型评测排行榜</p>
      
      <div class="create-box">
        <input class="create-input" v-model="newName" placeholder="排行榜名称 (如：Q4 LLM 评测)" />
        <input class="create-input" v-model="newDesc" placeholder="描述（可选）" @keyup.enter="createLeaderboard" />
        <button class="create-btn" :disabled="creating || !newName.trim()" @click="createLeaderboard">
          {{ creating ? '创建中...' : '新建排行榜' }}
        </button>
      </div>
      <div v-if="error" class="error-msg">{{ error }}</div>
    </div>

    <!-- Leaderboards Grid -->
    <div class="section">
      <div class="section-header">
        <h2 class="section-title">我的排行榜</h2>
        <button class="refresh-btn" :disabled="loading" @click="refresh">
          {{ loading ? '刷新中...' : '刷新' }}
        </button>
      </div>

      <div v-if="leaderboards.length === 0" class="empty-state">
        暂无排行榜，在上方创建一个吧！
      </div>

      <div class="grid">
        <div
          v-for="lb in leaderboards"
          :key="lb.id"
          class="grid-card"
          @click="openLeaderboard(lb)"
        >
          <div class="card-thumbnail">
            <!-- A placeholder gradient to look like a Canva design thumbnail -->
            <div class="gradient-bg" :style="{ background: getGradient(lb.id) }"></div>
          </div>
          <div class="card-content">
            <h3 class="card-title">{{ lb.name }}</h3>
            <p class="card-desc">{{ lb.description || '无描述' }}</p>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios';
import { defineComponent, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';

export default defineComponent({
  name: 'WorkbenchView',
  setup() {
    const router = useRouter();
    const error = ref('');
    const loading = ref(false);
    const creating = ref(false);
    const leaderboards = ref([]);
    const newName = ref('');
    const newDesc = ref('');

    const gradients = [
      'linear-gradient(135deg, #8b3dff 0%, #4a00e0 100%)',
      'linear-gradient(135deg, #00d2ff 0%, #3a7bd5 100%)',
      'linear-gradient(135deg, #ff416c 0%, #ff4b2b 100%)',
      'linear-gradient(135deg, #f7971e 0%, #ffd200 100%)',
      'linear-gradient(135deg, #11998e 0%, #38ef7d 100%)',
      'linear-gradient(135deg, #b24592 0%, #f15f79 100%)',
    ];

    const getGradient = (id) => {
      return gradients[id % gradients.length];
    };

    const refresh = async () => {
      loading.value = true;
      error.value = '';
      try {
        const resp = await axios.get('/leaderboards/');
        leaderboards.value = Array.isArray(resp.data) ? resp.data : [];
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '加载失败';
      } finally {
        loading.value = false;
      }
    };

    const createLeaderboard = async () => {
      creating.value = true;
      error.value = '';
      try {
        const resp = await axios.post('/leaderboards/', { name: newName.value.trim(), description: newDesc.value });
        const lb = resp && resp.data && resp.data.leaderboard;
        newName.value = '';
        newDesc.value = '';
        await refresh();
        if (lb && lb.id) router.push(`/leaderboards/${lb.id}`);
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '创建失败';
      } finally {
        creating.value = false;
      }
    };

    const openLeaderboard = (lb) => {
      router.push(`/leaderboards/${lb.id}`);
    };

    onMounted(async () => {
      try {
        await axios.get('/auth/me');
        await refresh();
      } catch (e) {
        router.replace('/login');
      }
    });

    return {
      error,
      loading,
      creating,
      leaderboards,
      newName,
      newDesc,
      refresh,
      createLeaderboard,
      openLeaderboard,
      getGradient
    };
  },
});
</script>

<style scoped>
.workbench-page {
  display: flex;
  flex-direction: column;
  gap: 48px;
}

.hero-section {
  text-align: center;
  padding: 60px 20px;
  background: linear-gradient(180deg, rgba(139, 61, 255, 0.22) 0%, var(--bg-color) 100%);
  border-radius: var(--radius-lg);
  margin-top: -16px;
}

.hero-title {
  font-size: 36px;
  font-weight: 800;
  margin: 0 0 12px;
  color: var(--text-main);
}

.hero-subtitle {
  font-size: 18px;
  color: var(--text-muted);
  margin: 0 0 32px;
}

.create-box {
  display: flex;
  justify-content: center;
  gap: 12px;
  max-width: 800px;
  margin: 0 auto;
}

.create-input {
  flex: 1;
  padding: 14px 20px;
  font-size: 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-sm);
  transition: border-color 0.2s;
  background: var(--surface);
  color: var(--text-main);
}

.create-input:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(139, 61, 255, 0.25);
}

.create-btn {
  padding: 14px 32px;
  font-size: 16px;
  font-weight: 600;
  background: var(--primary);
  color: white;
  border: none;
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-md);
  transition: all 0.2s;
  white-space: nowrap;
}

.create-btn:hover:not(:disabled) {
  background: var(--primary-hover);
  transform: translateY(-2px);
  box-shadow: var(--shadow-hover);
}

.create-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.error-msg {
  color: #ef4444;
  margin-top: 16px;
  font-weight: 500;
}

.section {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.section-title {
  font-size: 24px;
  font-weight: 700;
  margin: 0;
}

.refresh-btn {
  padding: 8px 16px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  border: 1px solid var(--border);
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
  transition: all 0.2s;
}

.refresh-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.06);
}

.empty-state {
  padding: 60px;
  text-align: center;
  color: var(--text-muted);
  background: var(--surface);
  border: 2px dashed var(--border);
  border-radius: var(--radius-lg);
}

.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 24px;
}

.grid-card {
  background: var(--surface);
  border-radius: var(--radius-md);
  overflow: hidden;
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--border);
  cursor: pointer;
  transition: all 0.2s ease;
  display: flex;
  flex-direction: column;
}

.grid-card:hover {
  transform: translateY(-4px);
  box-shadow: var(--shadow-hover);
  border-color: rgba(255, 255, 255, 0.22);
}

.card-thumbnail {
  height: 140px;
  width: 100%;
}

.gradient-bg {
  width: 100%;
  height: 100%;
}

.card-content {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.card-title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--text-main);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.card-desc {
  margin: 0;
  font-size: 13px;
  color: var(--text-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
</style>
