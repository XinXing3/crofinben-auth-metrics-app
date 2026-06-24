<template>
  <div class="login-page">
    <!-- 左侧品牌区 -->
    <div class="login-left">
      <div class="logo">
        <span class="logo-text">✨ EvalStudio</span>
      </div>
      <div class="bg-illustration">
        <!-- ✅ 正确导入你 figures 里的图片 -->
        <img :src="loginImage" alt="AI Background" />
      </div>
    </div>

    <!-- 右侧登录表单区 -->
    <div class="login-right">
      <div class="login-card">
        <div class="tab-header">
          <span class="tab-item active">密码登录</span>
          <span class="tab-item">短信登录</span>
        </div>

        <form @submit.prevent="handleLogin">
          <div class="form-group">
            <input
              type="text"
              v-model="identifier"
              placeholder="请输入用户名 / 手机号"
              required
            />
          </div>

          <div class="form-group">
            <input
              :type="passwordVisible ? 'text' : 'password'"
              v-model="password"
              placeholder="请输入密码"
              required
            />
            <button type="button" class="eye-btn" @click="passwordVisible = !passwordVisible">
              {{ passwordVisible ? '🙈' : '👁️' }}
            </button>
          </div>

          <div class="form-group checkbox-group">
            <input type="checkbox" id="agree" v-model="agreeChecked" required />
            <label for="agree">
              我已阅读并同意遵守
              <a class="link">平台服务协议</a>、
              <a class="link">社区用户协议</a>及
              <a class="link">隐私政策</a>
            </label>
          </div>

          <p v-if="errorMessage" class="error">{{ errorMessage }}</p>
          <button type="submit" class="login-btn" :disabled="!agreeChecked">登录</button>
        </form>

        <div class="form-footer">
          <router-link to="/register" class="link">立即注册</router-link>
          <router-link to="/reset-password" class="link right">忘记密码？</router-link>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import axios from 'axios';
import { defineComponent, ref } from 'vue';
import { useRouter } from 'vue-router';

// ✅ 正确导入 figures 里的图片
import loginImage from '../../figures/login_1.png';

export default defineComponent({
  setup() {
    const identifier = ref('');
    const password = ref('');
    const errorMessage = ref('');
    const agreeChecked = ref(false);
    const passwordVisible = ref(false);
    const router = useRouter();

    const handleLogin = async () => {
      try {
        await axios.post('/auth/login', { identifier: identifier.value, password: password.value });
        router.push('/leaderboards');
      } catch (error) {
        errorMessage.value = '登录失败，请检查用户名和密码';
      }
    };

    return {
      loginImage,
      identifier,
      password,
      errorMessage,
      agreeChecked,
      passwordVisible,
      handleLogin,
    };
  },
});
</script>

<style scoped>
/* 整体：黑色 + 深紫 深色主题 */
.login-page {
  display: flex;
  min-height: 100vh;
  background: #0F0A1F;
}

/* 左侧：黑色底 + 紫色渐变 */
.login-left {
  width: 45%;
  background: linear-gradient(135deg, #120B2F 0%, #241552 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
}

.logo {
  position: absolute;
  top: 32px;
  left: 32px;
  z-index: 10;
}

.logo-text {
  font-size: 24px;
  font-weight: 800;
  color: #F9D342; /* 黄色Logo */
}

.bg-illustration {
  width: 100%;
  height: 100%;
  position: absolute;
}

.bg-illustration img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  opacity: 0.9;
}

/* 右侧表单：深色毛玻璃卡片 */
.login-right {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}

.login-card {
  width: 100%;
  max-width: 420px;
  background: rgba(20, 15, 40, 0.92);
  backdrop-filter: blur(10px);
  border-radius: 16px;
  padding: 40px 32px;
  border: 1px solid rgba(139, 61, 255, 0.2);
  box-shadow: 0 8px 32px rgba(0,0,0,0.4);
}

/* 标签 */
.tab-header {
  display: flex;
  margin-bottom: 32px;
}
.tab-item {
  font-size: 22px;
  font-weight: 600;
  color: #A0A0B0;
  margin-right: 24px;
  cursor: pointer;
}
.tab-item.active {
  color: #ffffff;
}

/* 输入框 */
.form-group {
  margin-bottom: 22px;
  position: relative;
}
.form-group input {
  width: 100%;
  padding: 14px 18px;
  background: #1A1434;
  border: 1px solid #3D3463;
  border-radius: 10px;
  font-size: 15px;
  color: #fff;
  box-sizing: border-box;
}
.form-group input::placeholder {
  color: #777;
}
.form-group input:focus {
  outline: none;
  border-color: #8B3DFF;
  box-shadow: 0 0 0 3px rgba(139,61,255,0.2);
}

/* 眼睛按钮 */
.eye-btn {
  position: absolute;
  right: 14px;
  top: 50%;
  transform: translateY(-50%);
  background: none;
  border: none;
  color: #ccc;
  font-size: 18px;
}

/* 协议 */
.checkbox-group {
  display: flex;
  align-items: center;
  font-size: 13px;
  color: #ccc;
}
.checkbox-group input {
  width: auto;
  margin-right: 8px;
}

/* 链接颜色：黄色高亮 */
.link {
  color: #F9D342;
  text-decoration: none;
}
.link:hover {
  text-decoration: underline;
}

/* 错误提示 */
.error {
  color: #FF4D6D;
  font-size: 13px;
  margin: -10px 0 16px 0;
}

/* 登录按钮：紫色主色 + 绿色点缀 */
.login-btn {
  width: 100%;
  padding: 14px;
  background: linear-gradient(90deg, #8B3DFF, #A855F7);
  color: white;
  border: none;
  border-radius: 10px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}
.login-btn:disabled {
  background: #5A3099;
}
.login-btn:hover:not(:disabled) {
  background: linear-gradient(90deg, #9D5CFF, #B78EFF);
}

/* 底部 */
.form-footer {
  display: flex;
  justify-content: space-between;
  margin-top: 28px;
  font-size: 14px;
  color: #ccc;
}
</style>