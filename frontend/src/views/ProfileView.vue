<template>
  <div class="profile-page">
    <div class="profile-header">
      <div class="avatar-placeholder">
        {{ user ? user.username.charAt(0).toUpperCase() : '?' }}
      </div>
      <div class="user-info" v-if="user">
        <h1 class="user-name">{{ user.username }}</h1>
        <p class="user-email">{{ user.email }} | {{ user.phone }}</p>
        <span class="user-role">{{ user.role === 'admin' ? '管理员' : '普通用户' }}</span>
      </div>
      <div class="user-info" v-else>
        <h1>请登录</h1>
        <p>你需要登录才能查看个人主页</p>
      </div>
      <button v-if="user" class="logout-btn" @click="logout">退出登录</button>
    </div>

    <div v-if="error" class="error-msg">{{ error }}</div>

    <div class="profile-content" v-if="user">
      <div class="section-card">
        <div class="section-header">
          <h2>管理我的排行榜</h2>
        </div>
        
        <div v-if="leaderboards.length === 0" class="empty-state">
          暂无排行榜
        </div>

        <div class="lb-grid">
          <div
            v-for="lb in leaderboards"
            :key="lb.id"
            class="lb-card"
            :class="{ active: editing && editing.id === lb.id }"
            @click="selectLeaderboard(lb)"
          >
            <h3 class="lb-title">{{ lb.name }}</h3>
            <p class="lb-desc">{{ lb.description || '无描述' }}</p>
            <div class="lb-action">编辑</div>
          </div>
        </div>
      </div>

      <div class="action-cards">
        <div class="section-card">
          <h3>新建排行榜</h3>
          <div class="form-group">
            <label>名称</label>
            <input class="input-field" v-model="createForm.name" placeholder="输入排行榜名称" />
            
            <label>描述</label>
            <input class="input-field" v-model="createForm.description" placeholder="输入描述（可选）" />
            
            <button class="primary-btn" @click="createLeaderboard">创建</button>
          </div>
        </div>

        <div class="section-card edit-card" v-if="editing">
          <h3>编辑: {{ editing.name }}</h3>
          <div class="form-group">
            <label>名称</label>
            <input class="input-field" v-model="editForm.name" />
            
            <label>描述</label>
            <input class="input-field" v-model="editForm.description" />
            
            <div class="btn-group">
              <button class="primary-btn" @click="saveLeaderboard">保存更改</button>
              <button class="danger-btn" @click="deleteLeaderboard">删除排行榜</button>
              <button class="secondary-btn" @click="cancelEdit">取消</button>
            </div>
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
  name: 'ProfileView',
  setup() {
    const router = useRouter();
    const user = ref(null);
    const error = ref('');
    const leaderboards = ref([]);
    const editing = ref(null);
    const createForm = ref({ name: '', description: '' });
    const editForm = ref({ name: '', description: '' });

    const logout = async () => {
      await axios.post('/auth/logout');
      router.push('/login');
    };

    const fetchLeaderboards = async () => {
      const resp = await axios.get('/leaderboards/');
      leaderboards.value = resp.data || [];
    };

    const selectLeaderboard = (lb) => {
      editing.value = lb;
      editForm.value = { name: lb.name || '', description: lb.description || '' };
    };

    const cancelEdit = () => {
      editing.value = null;
      editForm.value = { name: '', description: '' };
    };

    const createLeaderboard = async () => {
      error.value = '';
      const name = String(createForm.value.name || '').trim();
      if (!name) {
        error.value = '名称不能为空';
        return;
      }
      try {
        await axios.post('/leaderboards/', { name, description: createForm.value.description || '' });
        createForm.value = { name: '', description: '' };
        await fetchLeaderboards();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '创建失败';
      }
    };

    const saveLeaderboard = async () => {
      if (!editing.value) return;
      error.value = '';
      const name = String(editForm.value.name || '').trim();
      if (!name) {
        error.value = '名称不能为空';
        return;
      }
      try {
        await axios.put(`/leaderboards/${editing.value.id}`, { name, description: editForm.value.description || '' });
        await fetchLeaderboards();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '保存失败';
      }
    };

    const deleteLeaderboard = async () => {
      if (!editing.value) return;
      if (!window.confirm(`确定要删除排行榜 "${editing.value.name}" 吗？此操作将同步删除该排行榜下的所有评测数据。`)) {
        return;
      }
      error.value = '';
      try {
        await axios.delete(`/leaderboards/${editing.value.id}`);
        editing.value = null;
        editForm.value = { name: '', description: '' };
        await fetchLeaderboards();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '删除失败';
      }
    };

    onMounted(async () => {
      try {
        const resp = await axios.get('/auth/me');
        user.value = resp.data;
        await fetchLeaderboards();
      } catch (e) {
        error.value = '未登录';
      }
    });

    return {
      user,
      logout,
      error,
      leaderboards,
      editing,
      createForm,
      editForm,
      selectLeaderboard,
      cancelEdit,
      createLeaderboard,
      saveLeaderboard,
      deleteLeaderboard,
    };
  }
});
</script>

<style scoped>
.profile-page {
  display: flex;
  flex-direction: column;
  gap: 32px;
  max-width: 1000px;
  margin: 0 auto;
}

.profile-header {
  display: flex;
  align-items: center;
  gap: 24px;
  background: var(--surface);
  padding: 32px;
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--border);
}

.avatar-placeholder {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--primary) 0%, #00d2ff 100%);
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 36px;
  font-weight: bold;
}

.user-info {
  flex: 1;
}

.user-name {
  margin: 0 0 4px;
  font-size: 24px;
  font-weight: 700;
}

.user-email {
  margin: 0 0 8px;
  color: var(--text-muted);
  font-size: 15px;
}

.user-role {
  display: inline-block;
  padding: 4px 10px;
  background: rgba(139, 61, 255, 0.22);
  color: var(--text-main);
  font-size: 12px;
  font-weight: 600;
  border-radius: 999px;
}

.logout-btn {
  padding: 10px 20px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text-main);
  border-radius: var(--radius-sm);
  font-weight: 600;
  transition: all 0.2s;
}

.logout-btn:hover {
  background: rgba(239, 68, 68, 0.12);
  color: #ffb4b4;
  border-color: rgba(239, 68, 68, 0.35);
}

.error-msg {
  color: #ffb4b4;
  background: rgba(239, 68, 68, 0.12);
  padding: 12px;
  border-radius: var(--radius-sm);
  text-align: center;
  font-weight: 500;
}

.profile-content {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.section-card {
  background: var(--surface);
  padding: 24px;
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--border);
}

.section-header h2 {
  margin: 0 0 20px;
  font-size: 20px;
  font-weight: 700;
}

.section-card h3 {
  margin: 0 0 16px;
  font-size: 18px;
  font-weight: 600;
}

.lb-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 16px;
}

.lb-card {
  padding: 16px;
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  cursor: pointer;
  transition: all 0.2s;
  display: flex;
  flex-direction: column;
}

.lb-card:hover {
  border-color: var(--primary);
  box-shadow: var(--shadow-md);
  transform: translateY(-2px);
}

.lb-card.active {
  border-color: var(--primary);
  background: rgba(139, 61, 255, 0.16);
}

.lb-title {
  margin: 0 0 4px;
  font-size: 16px;
  font-weight: 600;
}

.lb-desc {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--text-muted);
  flex: 1;
}

.lb-action {
  font-size: 13px;
  color: var(--primary);
  font-weight: 600;
  align-self: flex-start;
}

.action-cards {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
}

@media (max-width: 768px) {
  .action-cards {
    grid-template-columns: 1fr;
  }
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-group label {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-main);
  margin-bottom: -8px;
}

.input-field {
  padding: 10px 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  transition: all 0.2s;
}

.input-field:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(139, 61, 255, 0.25);
}

.primary-btn {
  padding: 10px 16px;
  background: var(--primary);
  color: white;
  border: none;
  border-radius: var(--radius-sm);
  font-weight: 600;
  transition: all 0.2s;
  margin-top: 8px;
}

.primary-btn:hover {
  background: var(--primary-hover);
  box-shadow: var(--shadow-sm);
}

.secondary-btn {
  padding: 10px 16px;
  background: var(--surface);
  color: var(--text-main);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font-weight: 600;
  transition: all 0.2s;
  margin-top: 8px;
}

.danger-btn {
  padding: 10px 16px;
  background: #ff4d4f;
  color: white;
  border: none;
  border-radius: var(--radius-sm);
  font-weight: 600;
  transition: all 0.2s;
  margin-top: 8px;
}

.danger-btn:hover {
  background: #ff7875;
  box-shadow: var(--shadow-sm);
}

.secondary-btn:hover {
  background: rgba(255, 255, 255, 0.06);
}

.btn-group {
  display: flex;
  gap: 12px;
}
</style>
