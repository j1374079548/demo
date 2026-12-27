<template>
  <div class="page">
    <h2>报告 <el-button size="small" type="primary" style="float:right" @click="router.push('/editor/new')">＋ 新建报告</el-button></h2>
    <div class="card-grid">
      <div class="card stagger" v-glow v-for="(p, i) in pages" :key="p.id" :style="{ animationDelay: i * 0.08 + 's' }">
        <h4>🖥 {{ p.name }}</h4>
        <p>状态：{{ p.status === 'published' ? `已发布 v${p.version}` : '草稿' }}</p>
        <div class="ops">
          <button class="op-btn" @click="router.push(`/editor/${p.id}`)">编辑</button>
          <button class="op-btn" @click="rename(p)">重命名</button>
          <button class="op-btn main" v-if="p.status === 'published'" @click="share(p)">复制公开链接</button>
          <button class="op-btn main" v-else @click="publish(p)">发布</button>
          <button v-if="p.status === 'published'" class="op-btn" @click="view(p.id)">预览大屏 →</button>
          <button class="op-btn warn" @click="del(p.id)">删除</button>
        </div>
      </div>
      <p v-if="!pages.length" style="color:var(--fg-dim)">还没有报告，点右上角创建。</p>
    </div>

  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'

const router = useRouter()
const pages = ref<any[]>([])

async function load() { pages.value = await api.get('/api/pages') }

async function publish(id: number) {
  const r = await api.post(`/api/pages/${id}/publish`)
  ElMessage.success(`已发布 v${r.version}`)
  await load()
}

async function rename(p: any) {
  const { value } = await ElMessageBox.prompt('报告名称', '重命名', { inputValue: p.name })
  await api.put(`/api/pages/${p.id}`, { name: value })
  await load()
}

async function del(id: number) {
  await ElMessageBox.confirm('确定删除该报告吗？', '删除', { type: 'warning' })
  await api.del(`/api/pages/${id}`)
  await load()
}

async function view(id: number) { router.push(`/player/${id}`) }

/* 公开分享：生成带 token 的免登录链接（30 天有效），复制到剪贴板 */
async function share(p: any) {
  try {
    const r = await api.post(`/api/pages/${p.id}/share`)
    const url = location.origin + r.url
    await navigator.clipboard.writeText(url)
    ElMessage.success(`公开链接已复制（${r.expireDays} 天有效）`)
  } catch (e: any) {
    ElMessage.error(e?.message || '分享失败')
  }
}

onMounted(load)
</script>
