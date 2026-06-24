<template>
  <div class="register">
    <h1>注册</h1>
    <form @submit.prevent="registerUser">
      <div>
        <label for="username">用户名</label>
        <input type="text" v-model="username" required />
      </div>
      <div>
        <label for="email">邮箱</label>
        <input type="email" v-model="email" />
      </div>
      <div>
        <label for="phone">手机号</label>
        <input type="text" v-model="phone" required />
      </div>
      <div>
        <label for="password">密码</label>
        <input type="password" v-model="password" required />
      </div>
      <button type="submit">注册</button>
    </form>
    <div v-if="errorMessage" class="error">{{ errorMessage }}</div>
    <div v-if="successMessage" class="success">{{ successMessage }}</div>
  </div>
</template>

<script>
import axios from 'axios';
import { defineComponent, ref } from 'vue';

export default defineComponent({
  name: 'RegisterView',
  setup() {
    const username = ref('');
    const email = ref('');
    const phone = ref('');
    const password = ref('');
    const errorMessage = ref('');
    const successMessage = ref('');

    const registerUser = async () => {
      try {
        await axios.post('/auth/register', { username: username.value, email: email.value, phone: phone.value, password: password.value });
        successMessage.value = '注册成功！';
        errorMessage.value = '';
      } catch (error) {
        errorMessage.value = '注册失败，请重试。';
        successMessage.value = '';
      }
    };

    return {
      username,
      email,
      phone,
      password,
      errorMessage,
      successMessage,
      registerUser,
    };
  },
});
</script>

<style scoped>
.register {
  max-width: 400px;
  margin: auto;
}
.error {
  color: red;
}
.success {
  color: green;
}
</style>
