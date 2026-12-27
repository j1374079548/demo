<template>
  <div style="height:100vh; display:flex; flex-direction:column;">
    <div class="topbar">
      <span class="logo"><i></i>智报 · 智能报告编辑平台</span>
      <nav class="main-nav">
        <span v-if="pill.ready" class="nav-pill" :style="pillStyle"></span>
        <a v-for="m in menus" :key="m.path" :ref="(el: any) => setItem(m.path, el)"
           class="nav-item" :class="{ active: route.path === m.path }"
           @click="router.push(m.path)">{{ m.label }}</a>
      </nav>
      <span style="color:var(--fg-dim); font-size:12.5px">{{ me?.name || me?.username }}</span>
      <el-dropdown trigger="click" @command="setTheme">
        <span class="theme-btn" title="主题色">
          <i class="theme-dot" :style="{ background: THEMES.find(t => t.key === cur)?.c }"></i>主题
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item v-for="t in THEMES.filter(t => t.dark)" :key="t.key" :command="t.key"
                              :class="{ 'theme-on': t.key === cur }">
              <i class="theme-dot" :style="{ background: t.c }"></i>{{ t.name }}
            </el-dropdown-item>
            <el-dropdown-item v-for="t in THEMES.filter(t => !t.dark)" :key="t.key" :command="t.key" divided
                              :class="{ 'theme-on': t.key === cur }">
              <i class="theme-dot" :style="{ background: t.c }"></i>{{ t.name }}
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
      <el-button link @click="logout" style="color:var(--fg-dim)">退出</el-button>
    </div>
    <router-view />
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()
const me = JSON.parse(localStorage.getItem('me') || '{}')

const menus = [
  { path: '/datasource', label: '数据源' },
  { path: '/qa', label: '问答库' },
  { path: '/asset', label: '素材库' },
  { path: '/report', label: '报告' },
]

/* 主题切换：切 html[data-theme] + 深浅色类，localStorage 持久化 */
const THEMES = [
  { key: 'blue',     name: '科技蓝', c: '#4f7cff', dark: true },
  { key: 'daylight', name: '清爽白', c: '#eef1f6', dark: false },
  { key: 'dawn',     name: '暖米白', c: '#f7ecd9', dark: false },
]
const DARK_SET = ['blue']
const cur = ref(document.documentElement.dataset.theme || 'blue')
function setTheme(key: string) {
  cur.value = key
  document.documentElement.dataset.theme = key
  document.documentElement.classList.toggle('dark', DARK_SET.includes(key))
  localStorage.setItem('sr-theme', key)
}

/* 流体高亮：胶囊底色滑动切换，到位轻回弹（弹性缓动） */
const navItems = reactive<Record<string, HTMLElement | null>>({})
const pill = reactive({ x: 0, w: 0, ready: false })
const setItem = (path: string, el: any) => { if (el) navItems[path] = el as HTMLElement }
const pillStyle = computed(() => ({
  width: pill.w + 'px',
  transform: `translate(${pill.x}px, -50%)`,
}))
function placePill() {
  const el = navItems[route.path]
  if (el) { pill.x = el.offsetLeft; pill.w = el.offsetWidth; pill.ready = true }
}
watch(() => route.path, () => nextTick(placePill))
onMounted(() => { placePill(); window.addEventListener('resize', placePill) })

function logout() {
  localStorage.removeItem('token')
  localStorage.removeItem('me')
  router.push('/login')
}
</script>

<style>
.main-nav { position: relative; display: flex; align-items: center; gap: 6px; flex: 1; margin-left: 4px; }
.nav-pill {
  position: absolute; top: 50%; height: 38px; background: var(--accent); border-radius: 8px;
  transform: translateY(-50%);
  box-shadow: 0 2px 10px rgba(var(--accent-rgb), .35);
  transition: transform .45s cubic-bezier(.34, 1.56, .64, 1), width .45s cubic-bezier(.34, 1.56, .64, 1);
  will-change: transform, width;
}
.nav-item {
  position: relative; z-index: 1; display: flex; align-items: center; height: 38px;
  color: var(--fg-dim); font-size: 14px; line-height: 1;
  padding: 0 18px; border-radius: 8px; cursor: pointer; user-select: none;
  transition: color .25s;
}
.nav-item:hover:not(.active) { color: var(--fg-soft); }
.nav-item.active { color: #fff; }

/* 主题切换器 */
.theme-btn { display: inline-flex; align-items: center; gap: 6px; color: var(--fg-dim); font-size: 12.5px; cursor: pointer; outline: none; transition: color .2s; }
.theme-btn:hover { color: var(--fg); }
.theme-dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; box-shadow: 0 0 0 1px rgba(255,255,255,.25) inset; }
.theme-on { color: var(--accent); font-weight: 600; }
</style>
