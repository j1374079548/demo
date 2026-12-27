<template>
  <div class="player-wrap">
    <div class="player-bar">
      <b>{{ snap?.page?.name }}</b>
      <span style="color:var(--fg-dim); font-size:12px">v{{ snap?.page?.version }} · 自适应缩放预览</span>
      <el-button link style="margin-left:auto; color:var(--fg-dim)" @click="close">✕ 退出预览</el-button>
    </div>
    <div class="stage-outer">
      <div class="stage" ref="stageEl" :style="stageStyle">
        <div v-for="(item, i) in rendered" :key="i" class="comp-box"
             :style="{ left: item.x + 'px', top: item.y + 'px', width: item.w + 'px', height: item.h + 'px' }">
          <div class="comp-title">{{ item.title }}</div>
          <div class="comp-body" v-if="item.deco" style="height:100%" v-html="decoHtml(item.deco, item, item.style)" />
          <div class="comp-body" v-else-if="item.option?.type === 'table'" v-html="tableHtml(item.option)" />
          <div class="comp-body" v-else-if="item.option?.type === 'metric'" style="height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center">
            <b style="font-size:34px;color:var(--fg)">{{ (item.option.value ?? 0).toLocaleString() }}</b>
            <span style="color:var(--fg-dim);font-size:12px">{{ item.option.name || '' }}</span>
          </div>
          <div class="comp-body" v-else :id="'chart-' + i" />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { decoHtml, runFx } from '../deco'
import { api } from '../api'
import { withThemeOption } from '../themes'

const route = useRoute()
const router = useRouter()
const snap = ref<any>(null)
const rendered = ref<any[]>([])
const charts: echarts.ECharts[] = []
const stageEl = ref<HTMLElement>()

const stageStyle = computed(() => {
  const c = snap.value?.page?.canvas || { width: 1600, height: 900 }
  return { width: c.width + 'px', height: c.height + 'px', background: c.bg || '#0b1e3d' }
})

function fit() {
  const wrap = stageEl.value?.parentElement
  const c = snap.value?.page?.canvas || { width: 1600, height: 900 }
  if (!wrap) return
  const s = Math.min((wrap.clientWidth - 40) / c.width, (wrap.clientHeight - 40) / c.height, 1)
  if (stageEl.value) stageEl.value.style.transform = `scale(${s})`
}

function tableHtml(option: any) {
  const cols = option.columns || []
  return `<div style="height:100%;overflow:auto"><table style="width:100%;font-size:12px;color:var(--fg);border-collapse:collapse">
      <tr>${cols.map((c: string) => `<th style="border:1px solid var(--border);padding:4px">${c}</th>`).join('')}</tr>
      ${option.rows.map((r: any) => `<tr>${cols.map((c: string) => `<td style="border:1px solid var(--border);padding:4px">${r[c] ?? ''}</td>`).join('')}</tr>`).join('')}
    </table></div>`
}

onMounted(async () => {
  snap.value = await api.get(`/api/pages/${route.params.id}/snapshot`)
  for (const comp of snap.value.comps) {
    const cfg = comp.config || {}
    if (comp.instanceType === 'asset') {  // 装饰/动效素材：本地渲染
      rendered.value.push({ ...cfg, deco: cfg.deco, title: cfg.title || '', style: cfg.style || {}, option: null })
      continue
    }
    try {
      const r = await api.post(`/api/qa/components/${comp.refId}/render`, {})
      rendered.value.push({ ...(comp.config || {}), option: r.option })
    } catch (e) { /* 无权限组件按空渲染 */ }
  }
  await nextTick()
  runFx()
  setTimeout(() => {
    rendered.value.forEach((item, i) => {
      const el = document.getElementById('chart-' + i)
      if (el && item.option && !item.option.type?.match(/metric|table/)) {
        const ch = echarts.init(el)
        charts.push(ch)
        ch.setOption(withThemeOption(item.option))
      }
    })
    fit()
  }, 80)
  window.addEventListener('resize', fit)
})

onUnmounted(() => { charts.forEach(c => c.dispose()); window.removeEventListener('resize', fit) })

function close() { router.push('/report') }
</script>

<style scoped>
.player-wrap { height: calc(100vh - 52px); display: flex; flex-direction: column; }
.player-bar { height: 44px; display: flex; align-items: center; gap: 12px; padding: 0 16px; color: var(--fg); }
.stage-outer { flex: 1; display: flex; align-items: center; justify-content: center; overflow: hidden; }
.stage { position: relative; transform-origin: center center; }
.comp-box { position: absolute; background: rgba(26, 29, 38, .82); border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }
.comp-title { height: 26px; line-height: 26px; padding: 0 10px; color: var(--fg-dim); font-size: 12px; }
.comp-body { height: calc(100% - 26px); }
</style>
