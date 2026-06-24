<template>
  <div class="admin-page">
    <div class="header-card">
      <div>
        <p class="eyebrow">Admin Console</p>
        <h1>用户与权限管理</h1>
        <p class="subtitle">查看系统用户并执行删除操作。仅管理员可访问。</p>
      </div>
      <div class="actions">
        <button class="secondary-btn" @click="refresh" :disabled="loading">{{ loading ? '刷新中...' : '刷新' }}</button>
        <router-link class="primary-btn" to="/profile">返回个人主页</router-link>
      </div>
    </div>

    <div v-if="error" class="error-msg">{{ error }}</div>

    <div class="summary-grid" v-if="me">
      <div class="summary-card">
        <span class="label">当前账号</span>
        <strong>{{ me.username }}</strong>
      </div>
      <div class="summary-card">
        <span class="label">角色</span>
        <strong>{{ me.role === 'admin' ? '管理员' : '普通用户' }}</strong>
      </div>
      <div class="summary-card">
        <span class="label">用户总数</span>
        <strong>{{ users.length }}</strong>
      </div>
    </div>

    <div class="table-card">
      <table class="user-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>用户名</th>
            <th>邮箱</th>
            <th>手机号</th>
            <th>角色</th>
            <th>创建时间</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="user in users" :key="user.id">
            <td>{{ user.id }}</td>
            <td>{{ user.username }}</td>
            <td>{{ user.email }}</td>
            <td>{{ user.phone || '-' }}</td>
            <td>
              <span class="role-pill" :class="user.role === 'admin' ? 'is-admin' : 'is-user'">
                {{ user.role === 'admin' ? '管理员' : '普通用户' }}
              </span>
            </td>
            <td>{{ formatDate(user.created_at) }}</td>
            <td>
              <button
                class="danger-btn"
                :disabled="user.role === 'admin' || deletingId === user.id"
                @click="removeUser(user)"
              >
                {{ user.role === 'admin' ? '受保护' : deletingId === user.id ? '删除中...' : '删除' }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script>
import axios from 'axios';
import { defineComponent, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { deleteAdminUser, getAdminUsers } from '../api/admin';

export default defineComponent({
  name: 'AdminUsersView',
  setup() {
    const router = useRouter();
    const users = ref([]);
    const me = ref(null);
    const loading = ref(false);
    const deletingId = ref(null);
    const error = ref('');

    const formatDate = (value) => {
      if (!value) return '-';
      const date = new Date(value);
      return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
    };

    const loadCurrentUser = async () => {
      const resp = await axios.get('/auth/me');
      me.value = resp.data;
      if (!me.value || me.value.role !== 'admin') {
        throw new Error('Admin privilege required.');
      }
    };

    const refresh = async () => {
      loading.value = true;
      error.value = '';
      try {
        await loadCurrentUser();
        users.value = await getAdminUsers();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || e.message || '加载失败';
        users.value = [];
        if (String(error.value).includes('Admin privilege required')) {
          router.replace('/profile');
        }
      } finally {
        loading.value = false;
      }
    };

    const removeUser = async (user) => {
      if (!window.confirm(`确定删除用户 ${user.username} 吗？`)) return;
      deletingId.value = user.id;
      error.value = '';
      try {
        await deleteAdminUser(user.id);
        await refresh();
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || e.message || '删除失败';
      } finally {
        deletingId.value = null;
      }
    };

    onMounted(refresh);

    return {
      users,
      me,
      loading,
      deletingId,
      error,
      refresh,
      removeUser,
      formatDate,
    };
  },
});
</script>

<style scoped>
.admin-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.header-card, .table-card, .summary-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
}

.header-card {
  display: flex;
  justify-content: space-between;
  gap: 20px;
  padding: 28px;
  align-items: center;
}

.eyebrow {
  margin: 0 0 8px;
  color: #8fd3ff;
  font-size: 12px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

h1 {
  margin: 0;
  font-size: 28px;
}

.subtitle {
  margin: 8px 0 0;
  color: var(--text-muted);
}

.actions {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.primary-btn, .secondary-btn, .danger-btn {
  border: none;
  border-radius: var(--radius-sm);
  padding: 10px 16px;
  font-weight: 600;
  text-align: center;
}

.primary-btn {
  background: var(--primary);
  color: white;
}

.secondary-btn {
  background: rgba(255, 255, 255, 0.06);
  color: var(--text-main);
}

.danger-btn {
  background: rgba(239, 68, 68, 0.18);
  color: #ffb4b4;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 14px;
}

.summary-card {
  padding: 16px 18px;
}

.label {
  display: block;
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 6px;
}

.table-card {
  overflow: auto;
}

.user-table {
  width: 100%;
  border-collapse: collapse;
  min-width: 900px;
}

.user-table th,
.user-table td {
  padding: 14px 16px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  text-align: left;
}

.user-table th {
  color: var(--text-muted);
  font-weight: 600;
}

.role-pill {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
}

.role-pill.is-admin {
  background: rgba(139, 61, 255, 0.2);
  color: #e7d7ff;
}

.role-pill.is-user {
  background: rgba(0, 210, 255, 0.15);
  color: #bcefff;
}

.error-msg {
  color: #ff8c8c;
  background: rgba(239, 68, 68, 0.12);
  border: 1px solid rgba(239, 68, 68, 0.2);
  border-radius: var(--radius-md);
  padding: 12px 16px;
}
</style>
