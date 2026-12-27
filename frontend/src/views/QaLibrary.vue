<template>
  <div class="page">
    <h2>问答库 <el-button size="small" type="primary" style="float:right" @click="$router.push('/workbench')">＋ 新建组件（进入问答工作台）</el-button></h2>
    <div class="card-grid">
      <div class="card qa-card stagger" v-glow v-for="(c, i) in comps" :key="c.id" :style="{ animationDelay: i * 0.08 + 's' }">
        <h4 :title="c.name">{{ ICON[c.type] || '🧩' }} {{ c.name }}</h4>
        <div class="qa-prev" v-if="c._opt?.type === 'metric'">
          <b class="qa-big">{{ (c._opt.value ?? 0).toLocaleString() }}</b>
          <span class="qa-sub">{{ c._opt.name || '' }}</span>
        </div>
        <div class="qa-prev" v-else-if="c._opt?.type === 'table'" v-html="tableHtml(c._opt)"></div>
        <div class="qa-prev" v-else-if="c._opt" :id="'qa-prev-' + c.id"></div>
        <div class="qa-prev qa-loading" v-else-if="c._opt === null"><span>预览暂不可用（数据源无响应）</span></div>
        <div class="qa-prev qa-loading" v-else><span>预览加载中…</span></div>
        <p :title="`${TYPE_CN[c.type] || c.type} · ${dsName(c.datasetId)} · v${c.version}`">{{ TYPE_CN[c.type] || c.type }} · {{ dsName(c.datasetId) }} · v{{ c.version }}</p>
        <p class="qa-time" v-if="c.lastRendered">最近刷新 {{ c.lastRendered }}</p>
        <div class="ops">
          <button class="op-btn main" @click="refreshOne(c)">刷新</button>
          <button class="op-btn" @click="$router.push(`/workbench?id=${c.id}`)">编辑</button>
          <button class="op-btn" @click="openDetail(c)">明细</button>
          <button class="op-btn" @click="copyOne(c)">复制</button>
          <button class="op-btn warn" @click="del(c.id)">删除</button>
        </div>
      </div>
      <p v-if="!comps.length" style="color:var(--fg-dim)">还没有组件，点右上角新建。</p>
    </div>

    <!-- 取数明细：步骤链路 + 数据样例 -->
    <el-dialog v-model="detailDlg" :title="`取数明细 · ${detailData?.component?.name || ''}`" width="720px">
      <template v-if="detailData">
        <div class="dt-sec">取数链路</div>
        <div class="dt-steps">
          <div v-for="(s, i) in detailData.steps" :key="i" class="dt-step">
            <span class="dt-idx">{{ i + 1 }}</span>
            <b>{{ s.step }}</b>
            <span class="dt-val">{{ s.value }}</span>
          </div>
        </div>
        <div class="dt-sec">数据样例（前 {{ (detailData.rows || []).length }} 行）</div>
        <el-table :data="detailData.rows" size="small" max-height="260">
          <el-table-column v-for="f in (detailData.dataset?.fields || [])" :key="f.name"
                           :prop="f.name" :label="f.name" min-width="100" show-overflow-tooltip />
        </el-table>
        <div class="dt-sec">所在数据集</div>
        <p class="dt-ds">🗂 {{ detailData.dataset?.name }} · 字段 {{ (detailData.dataset?.fields || []).length }} 个</p>
      </template>
      <template #footer>
        <el-button @click="detailDlg = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import * as echarts from 'echarts'
import { api } from '../api'
import { withThemeOption } from '../themes'

const ICON: Record<string, string> = { bar: '📊', line: '📈', pie: '🥧', metric: '🎯', table: '📋', gauge: '⏱', rank: '🔥', aitext: '🤖' }
const TYPE_CN: Record<string, string> = { bar: '柱状图', line: '折线图', pie: '饼图', metric: '指标卡', table: '表格', gauge: '仪表盘', rank: '排行', aitext: 'AI 文本' }
const comps = ref<any[]>([])
const datasets = ref<any[]>([])
const charts: echarts.ECharts[] = []
const detailDlg = ref(false)
const detailData = ref<any>(null)

function dsName(id: number) { return datasets.value.find(d => d.id === id)?.name || `#${id}` }

function tableHtml(option: any) {
  const cols = option.columns || []
  return `<div style="height:100%;overflow:auto"><table style="width:100%;font-size:11px;color:var(--fg-soft);border-collapse:collapse">
      <tr>${cols.map((c: string) => `<th style="border:1px solid var(--border);padding:3px">${c}</th>`).join('')}</tr>
      ${option.rows.slice(0, 6).map((r: any) => `<tr>${cols.map((c: string) => `<td style="border:1px solid var(--border);padding:3px">${r[c] ?? ''}</td>`).join('')}</tr>`).join('')}
    </table></div>`
}

async function load() {
  comps.value = await api.get('/api/qa/components')
  datasets.value = await api.get('/api/datasource/datasets')
  // 卡片内直接渲染组件效果（与播放器同一 render 链路）
  for (const c of comps.value) c._opt = undefined
  for (const c of comps.value) {
    try { c._opt = (await api.post(`/api/qa/components/${c.id}/render`, {})).option }
    catch { c._opt = null }
  }
  await nextTick()
  for (const c of comps.value) {
    if (!c._opt || ['metric', 'table'].includes(c._opt.type)) continue
    const el = document.getElementById('qa-prev-' + c.id)
    if (!el) continue
    const ch = echarts.init(el)
    charts.push(ch)
    ch.setOption(withThemeOption(c._opt))
  }
}

async function del(id: number) {
  await ElMessageBox.confirm('确定删除该组件吗？引用它的报告组件会一并移除。', '删除', { type: 'warning' })
  await api.del(`/api/qa/components/${id}`)
  ElMessage.success('已删除')
  await load()
}

/* 刷新：重新执行该组件的取数与聚合 */
async function refreshOne(c: any) {
  c._opt = undefined
  try {
    c._opt = (await api.post(`/api/qa/components/${c.id}/render`, {})).option
    const others = await api.get('/api/qa/components')
    const hit = others.find((x: any) => x.id === c.id)
    if (hit) c.lastRendered = hit.lastRendered
    ElMessage.success('已刷新')
  } catch { c._opt = null }
  await nextTick()
  if (c._opt && !['metric', 'table'].includes(c._opt.type)) {
    const el = document.getElementById('qa-prev-' + c.id)
    if (el) {
      const ch = echarts.init(el)
      charts.push(ch)
      ch.setOption(withThemeOption(c._opt))
    }
  }
}

/* 复制：同配置生成副本组件 */
async function copyOne(c: any) {
  await api.post(`/api/qa/components/${c.id}/copy`)
  ElMessage.success('已复制组件')
  await load()
}

/* 明细：取数链路 + 数据样例 */
async function openDetail(c: any) {
  detailData.value = null
  detailDlg.value = true
  detailData.value = await api.get(`/api/qa/components/${c.id}/detail`)
}

onMounted(load)
onUnmounted(() => charts.forEach(c => c.dispose()))
</script>

<style scoped>
/* 卡片统一高度：flex 纵向布局，标题/数据行单行省略，预览区弹性占满 */
.qa-card { height: 320px; display: flex; flex-direction: column; }
.qa-card h4 {
  flex-shrink: 0; margin: 0 0 8px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.qa-card p {
  flex-shrink: 0; margin: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.qa-prev { flex: 1; min-height: 0; height: auto; margin: 6px 0 8px; position: relative; }
.qa-prev :deep(.qa-big) { display: block; text-align: center; margin-top: 42px; font-size: 32px; color: var(--fg); }
.qa-prev :deep(.qa-sub) { display: block; text-align: center; color: var(--fg-dim); font-size: 12px; }
.qa-loading { display: flex; align-items: center; justify-content: center; color: var(--fg-faint); font-size: 12px; }
.qa-card .ops { flex-shrink: 0; margin-top: auto; gap: 8px; }
.qa-time { flex-shrink: 0; color: var(--fg-faint); font-size: 11px; margin: -2px 0 0; }
/* 取数明细弹框 */
.dt-sec { color: var(--fg); font-size: 12.5px; font-weight: 600; margin: 14px 0 8px; }
.dt-sec:first-child { margin-top: 0; }
.dt-steps { display: flex; flex-direction: column; gap: 6px; }
.dt-step { display: flex; align-items: center; gap: 10px; background: var(--bg-inset); border: 1px solid var(--border); border-radius: 6px; padding: 6px 12px; font-size: 12px; color: var(--fg-soft); }
.dt-idx { width: 18px; height: 18px; border-radius: 50%; background: var(--accent); color: #fff; font-size: 11px; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }
.dt-val { color: var(--fg-dim); }
.dt-ds { color: var(--fg-dim); font-size: 12px; margin: 0; }
</style>
