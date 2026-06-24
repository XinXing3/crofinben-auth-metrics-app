<template>
  <div class="app-layout">
    <header class="top-nav">
      <div class="nav-left">
        <div class="logo">✨ EvalStudio</div>
        <nav class="nav-links">
          <router-link to="/leaderboards" class="nav-item">工作台</router-link>
          <router-link to="/data-pool" class="nav-item">数据池</router-link>
          <router-link v-if="isAdmin" to="/admin/users" class="nav-item">管理员控制台</router-link>
        </nav>
      </div>
      <div class="nav-right">
        <router-link to="/profile" class="nav-btn secondary">个人主页</router-link>
        <router-link v-if="!isAuthenticated" to="/login" class="nav-btn primary">登录</router-link>
        <button v-else class="nav-btn primary" type="button" @click="logout">退出</button>
      </div>
    </header>
    <main class="main-content">
      <router-view />
    </main>
  </div>
</template>

<script>
import axios from 'axios';
import { defineComponent, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';

export default defineComponent({
  name: 'App',
  setup() {
    const router = useRouter();
    const route = useRoute();
    const isAuthenticated = ref(false);
    const isAdmin = ref(false);

    const refreshAuth = async () => {
      try {
        const resp = await axios.get('/auth/me');
        isAuthenticated.value = true;
        isAdmin.value = resp.data && resp.data.role === 'admin';
      } catch (e) {
        isAuthenticated.value = false;
        isAdmin.value = false;
      }
    };

    const logout = async () => {
      try {
        await axios.post('/auth/logout');
      } finally {
        isAuthenticated.value = false;
        if (route.path !== '/login') {
          router.push('/login');
        }
      }
    };

    onMounted(async () => {
      await refreshAuth();
    });

    watch(
      () => route.fullPath,
      async () => {
        await refreshAuth();
      }
    );

    return {
      isAuthenticated,
      isAdmin,
      logout,
    };
  },
});
</script>

<style>
/* Global Resets & Typography */
:root {
  --bg-color: #000000;
  --surface: #0a0a0a;
  --surface-2: #000000;
  --text-main: #ffffff;
  --text-muted: #e0e0e0;
  --border: rgba(255, 255, 255, 0.12);
  --primary: #8b3dff;
  --primary-hover: #9a55ff;
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 16px;
  --shadow-sm: 0 8px 24px rgba(0, 0, 0, 0.7);
  --shadow-md: 0 10px 30px rgba(0, 0, 0, 0.75);
  --shadow-hover: 0 14px 40px rgba(0, 0, 0, 0.8);
  --font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}

body {
  margin: 0;
  background-color: var(--bg-color);
  color: var(--text-main);
  font-family: var(--font-family);
  -webkit-font-smoothing: antialiased;
}

* {
  box-sizing: border-box;
}

button {
  cursor: pointer;
  font-family: inherit;
}

a {
  text-decoration: none;
  color: inherit;
}

/* Common form styles */
input, textarea, select {
  font-family: inherit;
  font-size: 14px;
  color: var(--text-main);
  background: var(--surface);
  border: 1px solid var(--border);
}

select {
  background: rgba(10, 10, 10, 0.85) !important;
  color: var(--text-main) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius-sm) !important;
  padding: 8px 12px !important;
  outline: none !important;
  transition: all 0.2s ease !important;
}

select:hover {
  border-color: var(--primary) !important;
  background: rgba(20, 20, 20, 0.85) !important;
}

select:focus {
  border-color: var(--primary) !important;
  box-shadow: 0 0 0 2px rgba(139, 61, 255, 0.25) !important;
}

/* 下拉框选项弹出层样式 */
select option {
  background: #121212 !important;
  color: #ffffff !important;
  padding: 8px !important;
}

select option:hover,
select option:focus,
select option:checked {
  background: var(--primary) !important;
  color: #fff !important;
}

input::placeholder,
textarea::placeholder {
  color: rgba(224, 224, 224, 0.6);
}
</style>

<style scoped>
.app-layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.top-nav {
  height: 64px;
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 32px;
  position: sticky;
  top: 0;
  z-index: 100;
  box-shadow: 0 1px 0 rgba(255, 255, 255, 0.06);
}

.nav-left {
  display: flex;
  align-items: center;
  gap: 40px;
}

.logo {
  font-size: 22px;
  font-weight: 800;
  color: var(--primary);
  letter-spacing: -0.5px;
  cursor: pointer;
}

.nav-links {
  display: flex;
  gap: 12px;
}

.nav-item {
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  font-size: 14px;
  font-weight: 600;
  color: var(--text-muted);
  transition: all 0.2s ease;
}

.nav-item:hover {
  background: rgba(255, 255, 255, 0.06);
  color: var(--text-main);
}

.nav-item.router-link-active {
  color: var(--text-main);
  background: rgba(139, 61, 255, 0.25);
}

.nav-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.nav-btn {
  padding: 8px 16px;
  border-radius: var(--radius-sm);
  font-size: 14px;
  font-weight: 600;
  transition: all 0.2s ease;
}

.nav-btn.secondary {
  background: transparent;
  color: var(--text-main);
  border: 1px solid var(--border);
}

.nav-btn.secondary:hover {
  background: rgba(255, 255, 255, 0.06);
}

.nav-btn.primary {
  background: var(--primary);
  color: white;
  border: none;
}

.nav-btn.primary:hover {
  background: var(--primary-hover);
  transform: translateY(-1px);
  box-shadow: var(--shadow-sm);
}

.main-content {
  flex: 1;
  padding: 40px 32px;
  max-width: 1280px;
  margin: 0 auto;
  width: 100%;
}
</style>
