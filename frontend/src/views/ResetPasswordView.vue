<template>
  <div class="page">
    <h1>重置密码</h1>

    <div class="card">
      <div class="row">
        <label>手机号</label>
        <input v-model="phone" placeholder="请输入手机号" />
      </div>

      <div class="row actions">
        <button :disabled="sending || !phone.trim()" @click="requestCode">
          {{ sending ? '发送中...' : '获取验证码' }}
        </button>
        <div class="hint" v-if="devCode">测试验证码：{{ devCode }}</div>
      </div>

      <div class="row">
        <label>验证码</label>
        <input v-model="code" placeholder="请输入验证码" />
      </div>

      <div class="row">
        <label>新密码</label>
        <input v-model="newPassword" type="password" placeholder="请输入新密码" />
      </div>

      <div class="row">
        <label>确认新密码</label>
        <input v-model="confirmPassword" type="password" placeholder="请再次输入新密码" />
      </div>

      <div class="row actions">
        <button :disabled="submitting || !canSubmit" @click="submitReset">
          {{ submitting ? '提交中...' : '重置密码' }}
        </button>
        <router-link to="/login">返回登录</router-link>
      </div>

      <div v-if="message" class="msg">{{ message }}</div>
      <div v-if="error" class="error">{{ error }}</div>
    </div>
  </div>
</template>

<script>
import axios from 'axios';
import { computed, defineComponent, ref } from 'vue';
import { useRouter } from 'vue-router';

export default defineComponent({
  name: 'ResetPasswordView',
  setup() {
    const router = useRouter();
    const phone = ref('');
    const code = ref('');
    const newPassword = ref('');
    const confirmPassword = ref('');
    const sending = ref(false);
    const submitting = ref(false);
    const devCode = ref('');
    const message = ref('');
    const error = ref('');

    const canSubmit = computed(() => {
      return (
        phone.value.trim() &&
        code.value.trim() &&
        newPassword.value &&
        confirmPassword.value &&
        newPassword.value === confirmPassword.value
      );
    });

    const requestCode = async () => {
      sending.value = true;
      message.value = '';
      error.value = '';
      devCode.value = '';
      try {
        const resp = await axios.post('/auth/password_reset/request', { phone: phone.value.trim() });
        devCode.value = (resp && resp.data && resp.data.code) || '';
        message.value = '验证码已发送（测试环境会直接显示验证码）';
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '获取验证码失败';
      } finally {
        sending.value = false;
      }
    };

    const submitReset = async () => {
      submitting.value = true;
      message.value = '';
      error.value = '';
      try {
        await axios.post('/auth/password_reset/confirm', {
          phone: phone.value.trim(),
          code: code.value.trim(),
          new_password: newPassword.value,
        });
        message.value = '密码重置成功，请使用新密码登录';
        setTimeout(() => router.push('/login'), 500);
      } catch (e) {
        error.value = (e && e.response && e.response.data && e.response.data.message) || (e && e.message) || '重置失败';
      } finally {
        submitting.value = false;
      }
    };

    return {
      phone,
      code,
      newPassword,
      confirmPassword,
      sending,
      submitting,
      devCode,
      message,
      error,
      canSubmit,
      requestCode,
      submitReset,
    };
  },
});
</script>

<style scoped>
.page {
  padding: 16px;
}
.card {
  max-width: 460px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px;
}
.row {
  display: grid;
  gap: 6px;
  margin-bottom: 10px;
}
.actions {
  display: flex;
  align-items: center;
  gap: 10px;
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
.actions a {
  color: var(--text-muted);
  font-weight: 600;
}
.actions a:hover {
  color: var(--text-main);
}
.hint {
  font-size: 12px;
  color: var(--text-muted);
}
.msg {
  margin-top: 8px;
  color: #34d399;
}
.error {
  margin-top: 8px;
  color: #ef4444;
}
</style>
