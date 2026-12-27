<template>
  <div class="login-wrap">
    <div class="login-box">
      <h3>智报 · 智能报告编辑平台</h3>
      <el-input v-model="username" placeholder="用户名" @keyup.enter="doLogin" />
      <el-input v-model="password" type="password" placeholder="密码" @keyup.enter="doLogin" />
      <el-button type="primary" style="width:100%" :loading="loading" @click="doLogin">登 录</el-button>
      <p class="hint">演示账号：admin/admin123 · wang/wang123(北区) · li/li123(北京)</p>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { api } from '../api'

const username = ref('admin')
const password = ref('')
const loading = ref(false)
const router = useRouter()

async function doLogin() {
  loading.value = true
  try {
    const data = await api.post('/api/system/auth/login', { username: username.value, password: password.value })
    localStorage.setItem('token', data.token)
    localStorage.setItem('me', JSON.stringify(data.user))
    router.push('/')
  } catch (e: any) {
    ElMessage.error(e.message)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-wrap { height: 100vh; display: flex; align-items: center; justify-content: center; background: var(--bg-page); }
.login-box { width: 340px; background: var(--bg-panel); border: 1px solid var(--border); border-radius: 12px; padding: 28px; display: flex; flex-direction: column; gap: 14px; }
.login-box h3 { color: var(--fg); text-align: center; margin-bottom: 6px; }
.hint { color: var(--fg-dim); font-size: 11px; text-align: center; }
</style>
