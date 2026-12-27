<template>
  <div class="wb-page">
    <!-- 顶栏 -->
    <div class="wb-top">
      <span class="wb-title">问答工作台</span>
      <el-input v-model="name" placeholder="组件名称（保存前填写）" style="width:220px" size="small" />
      <el-select v-model="chart" style="width:110px" size="small">
        <el-option label="柱状图" value="bar" /><el-option label="折线图" value="line" />
        <el-option label="饼图" value="pie" /><el-option label="指标卡" value="metric" />
      </el-select>
      <span style="flex:1" />
      <el-button size="small" @click="cancel">取消</el-button>
      <el-button size="small" type="primary" @click="save">保存到问答库</el-button>
    </div>

    <!-- NL 生成 -->
    <div class="wb-nl">
      <span>💬</span>
      <el-input v-model="nl" placeholder="用一句话描述你要的图，如：各门区客流量对比 / 各票种票收入占比 — 回车或点生成"
                size="small" @keyup.enter="nlGen" style="flex:1" />
      <el-button size="small" @click="nlGen">生成</el-button>
      <div v-if="logLines.length" class="wb-log" v-html="logHtml" />
    </div>

    <!-- 三栏主体 -->
    <div class="wb-main">
      <!-- 左栏 -->
      <div class="wb-left">
        <div class="wb-sec">① 选择数据源 <span class="tip">可多选</span></div>
        <div v-for="ds in dsList" :key="ds.id" class="wb-ds" :class="{ on: sel.includes(ds.id) }" @click="toggleDs(ds.id)">
          <span>🗄</span>{{ ds.name }}<span class="meta">{{ (dsRows[ds.id] || []).length }} 行</span>
        </div>

        <template v-if="sel.length">
          <div class="wb-sec">② 多表关联关系 <span class="tip">自动连线，点连线可改</span></div>
          <div ref="relCanvas" class="wb-rel-canvas">
            <div v-for="(i, k) in sel" :key="i" class="wb-rel-node" :style="nodeStyle(k)">
              <span>🗄</span><span class="nm" :title="dsName(i)">{{ dsName(i) }}</span>
            </div>
            <div v-if="sel.length === 1" class="wb-rel-hint">再勾选一个数据源，自动连线 ↗</div>
            <svg class="wb-rel-svg">
              <g v-for="(ln, k) in joinLines" :key="k" :class="{ lj: ln.type === '左连接' }" style="cursor:pointer" @click="relClick(k)">
                <path :d="`M ${ln.x1} 52 L ${ln.x2} 52`" />
                <circle class="dot" :cx="ln.x1" cy="52" r="2.5" />
                <circle class="dot" :cx="ln.x2" cy="52" r="2.5" />
                <path :d="`M ${ln.x1} 52 L ${ln.x2} 52`" stroke="transparent" stroke-width="14" fill="none" />
              </g>
            </svg>
            <div v-for="(j, k) in joins" :key="'t' + k" class="wb-rel-tag" :class="{ sel: relEdit === k }"
                 :style="tagStyle(k)" :title="relTitle(j)" @click="relClick(k)">
              {{ relTag(j) }}
            </div>
          </div>
          <div v-if="relEdit !== null && joins[relEdit]" class="wb-rel-edit">
            <div class="e-head"><b>编辑关联 {{ relEdit + 1 }}：{{ dsName(joins[relEdit].a) }} ↔ {{ dsName(joins[relEdit].b) }}</b>
              <span style="cursor:pointer" @click="relClick(relEdit)">✕</span></div>
            <div style="display:flex; align-items:center; gap:6px; margin-bottom:6px">
              <el-select v-model="joins[relEdit].type" size="small" style="width:96px" @change="onJoinChange">
                <el-option label="内连接" value="内连接" /><el-option label="左连接" value="左连接" /></el-select>
              <span class="tip" style="font-size:10.5px; color:var(--fg-faint)">多个条件按「且」组合匹配</span>
            </div>
            <div v-for="(cd, ci) in joins[relEdit].conds" :key="'c' + ci"
                 style="display:flex; align-items:center; gap:6px; margin-bottom:6px">
              <el-select v-model="cd.fa" size="small" style="width:104px" @change="onJoinChange">
                <el-option v-for="f in dsDims(joins[relEdit].a)" :key="f" :label="f" :value="f" /></el-select>
              <b style="color:var(--accent)"> = </b>
              <el-select v-model="cd.fb" size="small" style="width:104px" @change="onJoinChange">
                <el-option v-for="f in dsDims(joins[relEdit].b)" :key="f" :label="f" :value="f" /></el-select>
              <el-button size="small" text style="color:#ff5c5c; padding:0 4px"
                         :disabled="joins[relEdit].conds.length <= 1" @click="delCond(joins[relEdit], ci)">✕</el-button>
            </div>
            <el-button size="small" style="width:100%" @click="addCond(joins[relEdit])">＋ 添加关联条件</el-button>
          </div>

          <div class="wb-sec">③ 字段 <span class="tip">拖到中间的行 / 列 / 值 / 筛选区</span></div>
          <div class="wb-fields">
            <div v-for="i in sel" :key="'g' + i" class="wb-frow">
              <div class="wb-fleft" :style="{ color: wbColor(i), borderRightColor: wbColor(i) }">
                <span class="dot" :style="{ background: wbColor(i) }" />
                <span class="nm" :title="dsName(i)">🗄 {{ dsName(i) }}</span>
                <span class="cnt">{{ (dsRows[i] || []).length }} 行</span>
              </div>
              <div class="wb-fright">
                <div v-for="f in dsDims(i)" :key="'d' + f" class="wb-field" draggable="true"
                     :title="'拖到中间的行/列/值/筛选区使用'" @dragstart="dragStart($event, i, f, 'dim')">
                  <span>🔹</span>{{ f }}
                </div>
                <div v-for="f in dsMes(i)" :key="'m' + f" class="wb-field" draggable="true"
                     :title="'拖到中间的行/列/值/筛选区使用'" @dragstart="dragStart($event, i, f, 'mes')">
                  <span>🔺</span>{{ f }}
                </div>
              </div>
            </div>
          </div>
        </template>
        <button class="wb-flat-btn" @click="flatDlg = true">📋 查看关联数据（前 10 条）</button>
      </div>

      <!-- 中栏 -->
      <div class="wb-center">
        <div class="wb-sec">筛选条件 <span class="tip">不设则为全量数据</span></div>
        <div class="wb-zone" :class="{ 'wb-drop': overZone === 'filters' }"
             @dragover.prevent="overZone = 'filters'" @dragleave="overZone = ''" @drop="drop($event, 'filters')">
          <span v-if="!filters.length" class="wb-empty">拖入维度/度量字段进行筛选</span>
          <span v-for="(r, i) in filters" :key="'f' + i" class="chip">
            <span class="cd" :style="{ background: wbColor(r.d) }" :title="dsName(r.d)" />{{ r.f }}
            <select v-model="r.op" @change="touch"><option v-for="o in OPS" :key="o">{{ o }}</option></select>
            <input v-model="r.val" placeholder="值" @change="touch">
            <span class="x" @click="delF('filters', i)">×</span></span>
        </div>
        <div class="wb-sec">行（维度分组）</div>
        <div class="wb-zone" :class="{ 'wb-drop': overZone === 'rows' }"
             @dragover.prevent="overZone = 'rows'" @dragleave="overZone = ''" @drop="drop($event, 'rows')">
          <span v-if="!rowsF.length" class="wb-empty">拖入维度字段</span>
          <span v-for="(r, i) in rowsF" :key="'r' + i" class="chip">
            <span class="cd" :style="{ background: wbColor(r.d) }" :title="dsName(r.d)" />{{ r.f }}
            <span class="x" @click="delF('rows', i)">×</span></span>
        </div>
        <div class="wb-sec">列（可选，二级维度）</div>
        <div class="wb-zone" :class="{ 'wb-drop': overZone === 'cols' }"
             @dragover.prevent="overZone = 'cols'" @dragleave="overZone = ''" @drop="drop($event, 'cols')">
          <span v-if="!colsF.length" class="wb-empty">拖入第二个维度（可选）</span>
          <span v-for="(r, i) in colsF" :key="'c' + i" class="chip">
            <span class="cd" :style="{ background: wbColor(r.d) }" :title="dsName(r.d)" />{{ r.f }}
            <span class="x" @click="delF('cols', i)">×</span></span>
        </div>
        <div class="wb-sec">值（度量 + 聚合方式，点下拉可切换）</div>
        <div class="wb-zone" :class="{ 'wb-drop': overZone === 'vals' }"
             @dragover.prevent="overZone = 'vals'" @dragleave="overZone = ''" @drop="drop($event, 'vals')">
          <span v-if="!vals.length" class="wb-empty">拖入度量字段</span>
          <span v-for="(r, i) in vals" :key="'v' + i" class="chip">
            <span class="cd" :style="{ background: wbColor(r.d) }" :title="dsName(r.d)" />{{ r.f }}
            <select v-model="r.agg" @change="touch"><option v-for="a in AGGS" :key="a">{{ a }}</option></select>
            <span class="x" @click="delF('vals', i)">×</span></span>
        </div>
        <div class="wb-sec">等价 SQL <span class="tip">只读，随编排实时生成 — 你在配置透视，系统在写 SQL</span></div>
        <div class="wb-sql">{{ sqlText }}</div>
      </div>

      <!-- 右栏 -->
      <div class="wb-right">
        <div class="wb-sec">实时预览 <span class="tip">随编排即时更新</span></div>
        <div class="wb-chart-box">
          <div v-show="chartType === 'metric' && metricValue !== null" class="wb-big">
            <b>{{ metricValue }}</b><span>{{ metricSub }}</span>
          </div>
          <div v-show="!(chartType === 'metric' && metricValue !== null)" ref="chartEl" style="width:100%; height:100%" />
          <div v-if="!vals.length && chartType !== 'metric'" class="wb-big" style="position:absolute; inset:0; background:var(--bg-inset)">
            <span>先在「值」区添加度量字段，预览将在此实时出现</span>
          </div>
        </div>
        <div class="wb-sec">数据预览（明细前 8 行）</div>
        <div class="wb-data">
          <table v-if="flatPreview.length" class="wb-table">
            <tr><th v-for="c in previewCols" :key="c">{{ c }}</th></tr>
            <tr v-for="(r, i) in flatPreview" :key="i"><td v-for="c in previewCols" :key="c">{{ r[c] }}</td></tr>
          </table>
          <span v-else class="wb-empty">当前筛选条件下无数据</span>
        </div>
      </div>
    </div>

    <!-- 关联数据弹层 -->
    <el-dialog v-model="flatDlg" title="关联数据预览" width="860px">
      <p class="desc" style="margin-top:0">{{ flatSub }}</p>
      <div style="overflow:auto; max-height:420px">
        <table v-if="flatRows.length" class="wb-table">
          <tr><th v-for="c in flatCols" :key="c.key">
            <span class="cd" :style="{ background: wbColor(c.d), display: 'inline-block', width: '7px', height: '7px', borderRadius: '50%', marginRight: '4px' }" />{{ c.f }}</th></tr>
          <tr v-for="(r, i) in flatRows.slice(0, 10)" :key="i"><td v-for="c in flatCols" :key="c.key">{{ r[c.key] }}</td></tr>
        </table>
        <span v-else class="wb-empty">当前关联条件下无匹配数据 — 可在②区把内连接改为左连接试试</span>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { api } from '../api'
import { withThemeOption } from '../themes'

const AGGS = ['求和', '平均', '计数', '最大', '最小', '去重计数']
const OPS = ['=', '≠', '>', '<', '包含']
const AGG_EN: Record<string, string> = { 求和: 'sum', 平均: 'avg', 计数: 'count', 最大: 'max', 最小: 'min', 去重计数: 'count_distinct' }
const WB_PC = ['#4f7cff', '#22c7a9', '#f59e0b', '#e06bd8', '#8b5cf6', '#ff8a5c']
const KW = [['门区', '门区'], ['客流', '客流量'], ['入园', '客流量'], ['人数', '人数'], ['客群', '客群类型'], ['画像', '客群类型'], ['天气', '天气'], ['票种', '票种'], ['票价', '售价'], ['售价', '售价'], ['渠道', '渠道'], ['收入', '票收入'], ['承载', '承载率'], ['出园', '出园数'], ['日期', '日期'], ['时间', '日期'], ['天', '日期']]

const router = useRouter()
const dsList = ref<any[]>([])
const dsRows = reactive<Record<number, any[]>>({})
const sel = ref<number[]>([])
const joins = ref<any[]>([])
const relEdit = ref<number | null>(null)
const rowsF = ref<any[]>([])
const colsF = ref<any[]>([])
const vals = ref<any[]>([])
const filters = ref<any[]>([])
const chart = ref('bar')
const name = ref('')
const nl = ref('')
const logLines = ref<string[]>([])
const overZone = ref('')
const flatDlg = ref(false)
const chartEl = ref<HTMLElement>()
const relCanvas = ref<HTMLElement>()
const joinLines = ref<{ x1: number; x2: number; type: string; k: number }[]>([])
const tagPos = ref<{ x: number }[]>([])
const chartVer = ref(0)
const editId = ref<number | null>(null)
let chartInst: echarts.ECharts | null = null

/* ---- 基础工具 ---- */
function dsName(id: number) { return dsList.value.find(d => d.id === id)?.name || '?' }
function dsDims(id: number) { return (dsList.value.find(d => d.id === id)?.fields || []).filter((f: any) => f.kind === 'dim').map((f: any) => f.name) }
function dsMes(id: number) { return (dsList.value.find(d => d.id === id)?.fields || []).filter((f: any) => f.kind === 'mes').map((f: any) => f.name) }
function wbColor(id: number) { return WB_PC[sel.value.indexOf(id) % WB_PC.length] }
function wbF(r: { d: number; f: string }) { return `d${r.d}_${r.f}` }
function allFields(id: number) { return dsDims(id).map(f => ({ d: id, f, k: 'dim' })).concat(dsMes(id).map(f => ({ d: id, f, k: 'mes' }))) }
function touch() { chartVer.value++ }

/* ---- 数据加载 ---- */
onMounted(async () => {
  const dss = await api.get('/api/datasource/datasets')
  for (const d of dss) {
    if (!d.fields?.length) continue
    try {
      const r = await api.post('/api/datasource/data/fetch', { datasetId: d.id })
      if (r.rows?.length) { dsRows[d.id] = r.rows; dsList.value.push(d) }
    } catch (e: any) { console.warn('[workbench] dataset skip:', d.id, d.name, e?.message || e) }
  }
  if (dsList.value.length) sel.value = [dsList.value[0].id]
  measureJoin()
  // 测试/演示钩子：?demo=join 双表关联编排；?nl=一句话 NL 生成；?dlg=flat 打开关联数据弹层
  const q = new URLSearchParams(location.search)
  if (q.get('demo') === 'join' && dsList.value.length >= 2) {
    const a = dsList.value[0].id, b = dsList.value[1].id
    sel.value = [a, b]
    inferJoins()
    const da = dsDims(a).find(f => dsDims(b).includes(f))
    if (da) { addF('rows', a, da); }
    for (const m of dsMes(a).slice(0, 1)) addF('vals', a, m)
    for (const m of dsMes(b).slice(0, 1)) addF('vals', b, m)
    name.value = '各门区客流与票收入'
  }
  if (q.get('nl')) { nl.value = q.get('nl'); nlGen() }
  if (q.get('dlg') === 'flat') flatDlg.value = true
  // 编辑模式：?id=组件id，回填编排状态
  if (q.get('id')) {
    const all = await api.get('/api/qa/components')
    const c = all.find((x: any) => x.id === Number(q.get('id')))
    if (c) restoreComp(c)
  }
  // 测试钩子：?rel=0 打开第 1 个关联的编辑面板；&conds=2 预置两个关联条件
  if (q.get('rel') !== null && joins.value.length) {
    const j = joins.value[Math.min(Number(q.get('rel')) || 0, joins.value.length - 1)]
    for (let i = (j.conds?.length || 1); i < (Number(q.get('conds')) || 1); i++) addCond(j)
    relEdit.value = joins.value.indexOf(j)
  }
})

/* ---- 数据源选择 ---- */
function toggleDs(id: number) {
  const p = sel.value.indexOf(id)
  if (p >= 0) { if (sel.value.length > 1) sel.value.splice(p, 1) } else sel.value.push(id)
  const keep = (r: any) => sel.value.includes(r.d)
  rowsF.value = rowsF.value.filter(keep); colsF.value = colsF.value.filter(keep)
  vals.value = vals.value.filter(keep); filters.value = filters.value.filter(keep)
  joins.value = joins.value.filter(j => sel.value.includes(j.a) && sel.value.includes(j.b))
  inferJoins()
  touch()
}

/* ---- 关联推断与画布（显式触发，避免 watch 回写 joins 造成循环） ---- */
function normConds(old: any, da: string[], dbb: string[]): { fa: string, fb: string }[] {
  // 兼容旧结构 {fa,fb} → conds[0]；推断：全部同名字段作为条件（至少 1 条）
  if (old?.conds?.length) return old.conds.map((c: any) => ({ fa: c.fa, fb: c.fb }))
  if (old?.fa && old?.fb) return [{ fa: old.fa, fb: old.fb }]
  const shared = da.filter(f => dbb.includes(f))
  if (shared.length) return shared.map(f => ({ fa: f, fb: f }))
  return [{ fa: da[0], fb: dbb[0] }]
}
function inferJoins() {
  // 关联推断：相邻已选数据集两两配对，同名字段自动推断（可多条件），保留用户已改配置
  joins.value = sel.value.length >= 2 ? sel.value.slice(0, -1).map((a, k) => {
    const b = sel.value[k + 1]
    const old = joins.value.find(j => j.a === a && j.b === b)
    return { a, b, type: old ? old.type : '内连接', conds: normConds(old, dsDims(a), dsDims(b)) }
  }) : []
  if (relEdit.value !== null && relEdit.value >= joins.value.length) relEdit.value = null
  measureJoin()
}
function relTag(j: any) {
  const pre = j.type === '左连接' ? '左·' : ''
  const c0 = j.conds?.[0] || { fa: '?', fb: '?' }
  const more = j.conds?.length > 1 ? ` +${j.conds.length - 1}` : ''
  return `${pre}${c0.fa} = ${c0.fb}${more}`
}
function relTitle(j: any) {
  const txt = (j.conds || []).map((c: any) => `${c.fa} = ${c.fb}`).join(' 且 ')
  return `点击编辑关联（${txt}）：${dsName(j.a)} ↔ ${dsName(j.b)}`
}
function addCond(j: any) {
  j.conds.push({ fa: dsDims(j.a)[0], fb: dsDims(j.b)[0] })
  touch()
}
function delCond(j: any, i: number) {
  if (j.conds.length <= 1) return
  j.conds.splice(i, 1)
  touch()
}
function relClick(k: number) { relEdit.value = relEdit.value === k ? null : k }
function onJoinChange() { touch() }
function nodeStyle(k: number) {
  const n = sel.value.length, W = relCanvas.value?.clientWidth || 226
  const nodeW = n <= 2 ? 92 : (n === 3 ? 62 : 46)
  const gap = n > 1 ? (W - n * nodeW) / (n - 1) : 0
  return { left: (k * (nodeW + gap)).toFixed(1) + 'px', width: nodeW + 'px' }
}
function tagStyle(k: number) {
  return { left: (tagPos.value[k]?.x ?? 0).toFixed(1) + 'px' }
}
function measureJoin() {
  nextTick(() => {
    const el = relCanvas.value
    if (!el || sel.value.length < 2) { joinLines.value = []; tagPos.value = []; return }
    const nodes = Array.from(el.querySelectorAll('.wb-rel-node')) as HTMLElement[]
    const base = el.getBoundingClientRect()
    const xs = nodes.map(nd => { const r = nd.getBoundingClientRect(); return { l: r.left - base.left, r: r.right - base.left } })
    joinLines.value = []
    tagPos.value = []
    for (let k = 0; k < xs.length - 1; k++) {
      joinLines.value.push({ x1: xs[k].r, x2: xs[k + 1].l, type: joins.value[k]?.type || '内连接', k })
      tagPos.value.push({ x: (xs[k].r + xs[k + 1].l) / 2 })
    }
  })
}
window.addEventListener('resize', measureJoin)

/* ---- 拖拽 ---- */
function dragStart(ev: DragEvent, d: number, f: string, k: string) {
  ev.dataTransfer?.setData('text/plain', JSON.stringify({ d, f, k }))
}
function drop(ev: DragEvent, zone: string) {
  overZone.value = ''
  try { const r = JSON.parse(ev.dataTransfer?.getData('text/plain') || ''); addF(zone, r.d, r.f) } catch { /* ignore */ }
}
function addF(zone: string, d: number, f: string) {
  if (zone === 'vals') { if (dsMes(d).includes(f)) vals.value.push({ d, f, agg: '求和' }) }
  else if (zone === 'filters') filters.value.push({ d, f, op: dsMes(d).includes(f) ? '>' : '=', val: '' })
  else {
    const arr: any[] = zone === 'rows' ? rowsF.value : colsF.value
    if (dsDims(d).includes(f) && !arr.some(x => x.d === d && x.f === f)) arr.push({ d, f })
  }
  touch()
}
function delF(zone: string, i: number) {
  ({ rows: rowsF, cols: colsF, vals, filters } as any)[zone].value.splice(i, 1)
  touch()
}

/* ---- 明细合并（关联）与过滤 ---- */
function wbFlat(): Record<string, any>[] {
  if (!sel.value.length) return []
  const first = sel.value[0]
  let flat = (dsRows[first] || []).map(r => { const o: any = {}; allFields(first).forEach(s => { o[wbF(s)] = r[s.f] }); return o })
  for (let k = 1; k < sel.value.length; k++) {
    const bi = sel.value[k]
    const right = (dsRows[bi] || []).map(r => { const o: any = {}; allFields(bi).forEach(s => { o[wbF(s)] = r[s.f] }); return o })
    const j = joins.value.find(x => x.b === bi)
      || { conds: [{ fa: dsDims(first)[0], fb: dsDims(bi)[0] }], type: '内连接' }
    const conds = j.conds?.length ? j.conds : [{ fa: dsDims(first)[0], fb: dsDims(bi)[0] }]
    const combo = (r: any, d: number, side: 'fa' | 'fb') =>
      conds.map(c => String(r[wbF({ d, f: c[side] })])).join('‡')
    const idx: Record<string, any[]> = {}
    right.forEach(r => { const key = combo(r, bi, 'fb'); (idx[key] = idx[key] || []).push(r) })
    const merged: any[] = []
    flat.forEach(l => {
      const hits = idx[combo(l, first, 'fa')] || []
      if (hits.length) hits.forEach(h => merged.push(Object.assign({}, l, h)))
      else if (j.type === '左连接') merged.push(Object.assign({}, l))
    })
    flat = merged
  }
  filters.value.forEach(f => {
    const key = wbF(f), raw = String(f.val ?? '').trim(), num = parseFloat(raw)
    flat = flat.filter(v => {
      const x = v[key]
      if (f.op === '=') return raw !== '' && String(x) === raw
      if (f.op === '≠') return raw !== '' && String(x) !== raw
      if (f.op === '>') return !isNaN(num) && parseFloat(x) > num
      if (f.op === '<') return !isNaN(num) && parseFloat(x) < num
      if (f.op === '包含') return raw !== '' && String(x).includes(raw)
      return true
    })
  })
  return flat
}
function wbAgg(list: any[], agg: string): number {
  if (agg === '计数') return list.length
  const nums = list.map(Number).filter(v => !isNaN(v))
  if (!nums.length) return 0
  if (agg === '求和') return nums.reduce((a, b) => a + b, 0)
  if (agg === '平均') return nums.reduce((a, b) => a + b, 0) / nums.length
  if (agg === '最大') return Math.max(...nums)
  if (agg === '最小') return Math.min(...nums)
  if (agg === '去重计数') return new Set(list).size
  return nums.length
}
function findDs(fname: string) { return sel.value.find(i => dsDims(i).includes(fname) || dsMes(i).includes(fname)) ?? sel.value[0] }

/* ---- 预览 ---- */
const flatRows = computed(() => wbFlat())
const flatCols = computed(() => sel.value.flatMap(i => allFields(i)).map(r => ({ key: wbF(r), f: r.f, d: r.d })))
const flatSub = computed(() => {
  const rel = joins.value.length ? joins.value.map(j => `${dsName(j.a)}.${j.conds.map(c => c.fa).join('+')} = ${dsName(j.b)}.${j.conds.map(c => c.fb).join('+')}`).join('；') : '—'
  return `共 ${flatRows.value.length} 行 · 关联：${rel}（默认展示前 ${Math.min(10, flatRows.value.length)} 条）`
})
const previewCols = computed(() => flatCols.value.slice(0, 7).map(c => c.key))
const flatPreview = computed(() => flatRows.value.slice(0, 8))
const metricValue = computed(() => {
  if (chart.value !== 'metric' || !vals.value.length) return null
  const v0 = vals.value[0]
  const total = wbAgg(flatRows.value.map(r => r[wbF({ d: v0.d, f: v0.f })]), v0.agg)
  return total.toLocaleString(undefined, { maximumFractionDigits: 2 })
})
const metricSub = computed(() => {
  const v0 = vals.value[0]
  if (!v0) return ''
  return `${v0.agg} · ${v0.f}${rowsF.value.length ? '（按 ' + rowsF.value.map(r => r.f).join('、') + ' 已在下方明细中体现）' : ''}`
})
const sqlText = computed(() => {
  if (!vals.value.length && !rowsF.value.length) return '-- 在上方选择字段后自动生成'
  const AGGN: Record<string, string> = { 求和: 'SUM', 平均: 'AVG', 计数: 'COUNT', 最大: 'MAX', 最小: 'MIN' }
  const lines: string[] = []
  const selParts = rowsF.value.map(r => r.f).concat(colsF.value.map(r => r.f))
    .concat(vals.value.map(v => `${v.agg === '去重计数' ? 'COUNT(DISTINCT)' : (AGGN[v.agg] || 'SUM')}(${v.f}) AS ${v.f}${v.agg}`))
  lines.push('SELECT ' + (selParts.length ? selParts.join(', ') : '*'))
  lines.push(`FROM ${dsName(sel.value[0])} AS t0`)
  joins.value.forEach(j => {
    const ti = sel.value.indexOf(j.b)
    const on = j.conds.map(c => `t0.${c.fa} = t${ti}.${c.fb}`).join(' AND ')
    lines.push(`${j.type === '左连接' ? 'LEFT JOIN' : 'INNER JOIN'} ${dsName(j.b)} AS t${ti} ON ${on}`)
  })
  if (filters.value.length) lines.push('WHERE ' + filters.value.map(f =>
    `${f.f} ${String(f.op).replace('包含', 'LIKE')} ${String(f.op) === '包含' ? `'%${f.val}%'` : (/\d/.test(f.val) && !/-/.test(f.val) ? f.val : `'${f.val}'`)}`).join(' AND '))
  if (rowsF.value.length || colsF.value.length) lines.push('GROUP BY ' + rowsF.value.concat(colsF.value).map(r => r.f).join(', '))
  lines.push('ORDER BY 1 LIMIT 1000')
  return lines.join('\n')
})

watch([chartVer, chart], () => nextTick(renderChart))

function renderChart() {
  const box = chartEl.value
  if (!box) return
  if (!chartInst) chartInst = echarts.init(box)
  if (chart.value === 'metric' || !vals.value) { chartInst.clear(); return }
  const flat = flatRows.value
  const rd = rowsF.value.map(r => r.f), cd = colsF.value.length ? colsF.value[0].f : null
  const v0 = vals.value[0]
  const groups: Record<string, Record<string, any[]>> = {}
  flat.forEach(r => {
    const gk = rd.map(f => r[wbF({ d: findDs(f), f })]).join(' / ') || '全部'
    const ck = cd ? String(r[wbF({ d: findDs(cd), f: cd })]) : '—'
    ;((groups[gk] = groups[gk] || {}) as any)[ck] = (groups[gk][ck] || []).concat([r])
  })
  let cats = Object.keys(groups)
  const timeDim = rd.find(f => /日期|时间/.test(f))
  if (timeDim) cats.sort()
  const ckeys = cd ? [...new Set(flat.map(r => String(r[wbF({ d: findDs(cd), f: cd })])))].slice(0, 6) : null
  let option: any
  if (chart.value === 'pie') {
    option = { tooltip: {}, legend: { bottom: 0, textStyle: { color: 'var(--fg-dim)', fontSize: 10 } },
      series: [{ type: 'pie', radius: ['38%', '68%'], data: cats.map(g => ({ name: g, value: wbAgg((groups[g]['—'] || []).map(r => r[wbF({ d: v0.d, f: v0.f })]), v0.agg) })).sort((a, b) => b.value - a.value) }] }
  } else {
    option = { tooltip: {}, legend: { show: (ckeys && ckeys.length > 1) || vals.value.length > 1, bottom: 0, textStyle: { color: 'var(--fg-dim)', fontSize: 10 } },
      grid: { left: 44, right: 16, top: 18, bottom: 34 },
      xAxis: { type: 'category', data: cats, axisLabel: { color: 'var(--fg-dim)', fontSize: 10, interval: 0, rotate: cats.length > 6 ? 30 : 0 } },
      yAxis: { type: 'value', axisLabel: { color: 'var(--fg-dim)', fontSize: 10 }, splitLine: { lineStyle: { color: 'rgba(120,140,180,.15)' } } },
      series: (ckeys && ckeys.length > 1)
        ? ckeys.map(c => ({ name: c, type: chart.value, stack: chart.value === 'bar' ? 'total' : undefined,
            data: cats.map(g => wbAgg((groups[g][c] || []).map(r => r[wbF({ d: v0.d, f: v0.f })]), v0.agg)) }))
        : vals.value.map(v => ({ name: v.f + '(' + v.agg + ')', type: chart.value, smooth: true,
            data: cats.map(g => wbAgg((groups[g]['—'] || []).map(r => r[wbF({ d: v.d, f: v.f })]), v.agg)) })) }
  }
  chartInst.setOption(withThemeOption(option), true)
}

/* ---- NL 生成 ---- */
function nlGen() {
  const q = nl.value.trim()
  if (!q) return
  const hitDim: any[] = [], hitMes: any[] = []
  // 原型关键词映射 + 动态字段名匹配（命中字段所在数据集自动勾选）
  for (const [kw, f] of KW) {
    if (!q.includes(kw)) continue
    dsList.value.forEach(d => {
      if (dsDims(d.id).includes(f) && !hitDim.some(r => r.d === d.id && r.f === f)) hitDim.push({ d: d.id, f })
      if (dsMes(d.id).includes(f) && !hitMes.some(r => r.d === d.id && r.f === f)) hitMes.push({ d: d.id, f })
    })
  }
  dsList.value.forEach(d => {
    d.fields.forEach((fd: any) => {
      if (q.includes(fd.name) && fd.kind === 'dim' && !hitDim.some(r => r.d === d.id && r.f === fd.name)) hitDim.push({ d: d.id, f: fd.name })
      if (q.includes(fd.name) && fd.kind === 'mes' && !hitMes.some(r => r.d === d.id && r.f === fd.name)) hitMes.push({ d: d.id, f: fd.name })
    })
  })
  const wantAvg = /平均/.test(q)
  const isTrend = /趋势|走势|近30天|按天|逐日/.test(q)
  const isPie = /占比|构成|分布/.test(q) && !isTrend
  const isMetric = /多少|总计|一共/.test(q) && !isTrend && hitDim.length === 0
  filters.value = []
  if (isTrend) {
    const t = dsList.value.map(d => ({ id: d.id, n: (dsRows[d.id] || []).length, m: hitMes.some(r => r.d === d.id) }))
      .filter(x => dsDims(x.id).includes('日期')).sort((a, b) => ((b.m ? 1 : 0) - (a.m ? 1 : 0)) || b.n - a.n)[0]
    sel.value = t ? [t.id] : [dsList.value[0].id]
    inferJoins()
    const d0 = sel.value[0]
    rowsF.value = dsDims(d0).includes('日期') ? [{ d: d0, f: '日期' }] : dsDims(d0).slice(0, 1).map(f => ({ d: d0, f }))
    colsF.value = []
    vals.value = hitMes.filter(r => r.d === d0).slice(0, 2).map(r => ({ d: r.d, f: r.f, agg: wantAvg ? '平均' : '求和' }))
    if (!vals.value.length && dsMes(d0).length) vals.value = [{ d: d0, f: dsMes(d0)[0], agg: '求和' }]
  } else {
    const need = [...new Set(hitDim.concat(hitMes).map(r => r.d))].slice(0, 2)
    sel.value = need.length ? need : [dsList.value[0].id]
    inferJoins()
    rowsF.value = hitDim.filter(r => sel.value.includes(r.d)).slice(0, 1)
    colsF.value = isPie ? [] : hitDim.filter(r => sel.value.includes(r.d)).slice(1, 2)
    vals.value = hitMes.filter(r => sel.value.includes(r.d)).slice(0, 2).map(r => ({ ...r, agg: wantAvg ? '平均' : '求和' }))
    if (!vals.value.length) {
      const d0 = sel.value[0]
      if (dsMes(d0).length) vals.value = [{ d: d0, f: dsMes(d0)[0], agg: '计数' }]
    }
  }
  chart.value = isMetric ? 'metric' : isTrend ? 'line' : isPie ? 'pie' : 'bar'
  name.value = q.slice(0, 18)
  touch()
  const dimsTxt = rowsF.value.map(r => r.f).join('、') || '（无）'
  const mesTxt = vals.value.map(r => r.f + '·' + r.agg).join('、') || '（未识别到度量）'
  logLines.value = [
    `▸ 语义解析：维度 = <b>${dimsTxt}</b>，度量 = <b>${mesTxt}</b>${wantAvg ? '，聚合方式 = 平均' : ''}`,
    `▸ 自动勾选数据集：<b>${sel.value.map(dsName).join('、')}</b>${joins.value.length ? '，关联字段 = ' + joins.value.map(j => j.conds.map(c => c.fa + ' = ' + c.fb).join('、')).join('；') : ''}`,
    `▸ 透视编排：行区已放入维度，值区已配置聚合 <b>（可在中间区域手动微调）</b>`,
    `▸ 自动选型：<b>${({ bar: '柱状图', line: '折线图', pie: '饼图', metric: '指标卡' } as any)[chart.value]}</b> — 右侧预览与 SQL 已实时更新`,
    `✔ 完成：满意则填写名称点「保存到问答库」`
  ]
}

/* ---- 保存 / 取消 ---- */
const AGG_CN: Record<string, string> = { sum: '求和', avg: '平均', count: '计数', max: '最大', min: '最小', count_distinct: '去重计数' }

function restoreComp(c: any) {
  editId.value = c.id
  const cfg = c.config || {}
  name.value = c.name
  chart.value = c.type || cfg.chart || 'bar'
  nl.value = cfg.nl || ''
  sel.value = [...new Set([c.datasetId, ...(cfg.dims || []).map((x: any) => x.d), ...(cfg.vals || []).map((x: any) => x.d),
    ...(cfg.joins || []).flatMap((j: any) => [j.a, j.b])])].filter(id => dsList.value.some(d => d.id === id))
  rowsF.value = (cfg.dims?.length ? cfg.dims : (cfg.dim ? [{ d: c.datasetId, f: cfg.dim }] : []))
    .filter((x: any) => dsDims(x.d)?.includes(x.f))
  colsF.value = (cfg.cols || []).filter((x: any) => dsDims(x.d)?.includes(x.f))
  vals.value = (cfg.vals?.length ? cfg.vals : (cfg.mes ? [{ d: c.datasetId, f: cfg.mes }] : []))
    .filter((v: any) => dsMes(v.d)?.includes(v.f))
    .map((v: any) => ({ d: v.d, f: v.f, agg: AGG_CN[v.agg] || '求和' }))
  filters.value = (cfg.filters || []).map((f: any) => ({ d: f.d, f: f.f, op: OPS.includes(f.op) ? f.op : '=', val: f.val ?? '' }))
  joins.value = (cfg.joins || []).map((j: any) => ({ a: j.a, b: j.b, type: j.type || '内连接',
    conds: (j.conds?.length ? j.conds : (j.fa ? [{ fa: j.fa, fb: j.fb }] : [{ fa: dsDims(j.a)[0], fb: dsDims(j.b)[0] }]))
      .map((cd: any) => ({ fa: cd.fa, fb: cd.fb })) }))
  relEdit.value = null
  measureJoin()
  touch()
}

async function save() {
  if (!name.value.trim()) return ElMessage.warning('请先填写组件名称')
  if (!vals.value.length) return ElMessage.warning('请先在「值」区至少添加一个度量字段')
  const v0 = vals.value[0]
  const payload = {
    name: name.value.trim(), type: chart.value, datasetId: sel.value[0],
    config: {
      dim: rowsF.value[0]?.f || null, mes: v0.f, agg: AGG_EN[v0.agg] || 'sum',
      dims: rowsF.value.map(r => ({ d: r.d, f: r.f })), cols: colsF.value.map(r => ({ d: r.d, f: r.f })),
      vals: vals.value.map(v => ({ d: v.d, f: v.f, agg: AGG_EN[v.agg] || 'sum' })),
      filters: filters.value.map(f => ({ d: f.d, f: f.f, op: f.op, val: f.val })),
      joins: joins.value.map(j => ({ a: j.a, b: j.b, type: j.type, conds: j.conds.map(c => ({ fa: c.fa, fb: c.fb })) })),
      chart: chart.value, nl: nl.value.trim()
    },
    option: {}, style: {}
  }
  if (editId.value) {
    await api.put(`/api/qa/components/${editId.value}`, payload)
    ElMessage.success('已更新问答组件')
  } else {
    await api.post('/api/qa/components', payload)
    ElMessage.success('已保存到问答库')
  }
  router.push('/qa')
}
function cancel() { router.push('/qa') }
</script>

<style scoped>
.wb-page { position: fixed; inset: 0; background: var(--bg-inset); z-index: 50; display: flex; flex-direction: column; }
.wb-top { display: flex; align-items: center; gap: 10px; padding: 10px 16px; border-bottom: 1px solid var(--bg-hover); }
.wb-title { font-weight: 600; font-size: 14px; color: var(--fg); }
.wb-nl { display: flex; align-items: center; gap: 10px; padding: 8px 16px; border-bottom: 1px solid var(--bg-hover); position: relative; }
.wb-log { position: absolute; top: 44px; left: 16px; right: 16px; background: var(--bg-panel); border: 1px solid var(--bg-hover); border-radius: 8px; padding: 8px 12px; font-size: 11.5px; color: var(--fg-dim); line-height: 1.8; z-index: 20; }
.wb-log b { color: #6fd88f; }
.wb-main { flex: 1; display: grid; grid-template-columns: 260px 1fr 380px; gap: 0; min-height: 0; }
.wb-left { border-right: 1px solid var(--bg-hover); padding: 10px 12px; overflow: auto; display: flex; flex-direction: column; }
.wb-center { border-right: 1px solid var(--bg-hover); padding: 10px 14px; overflow: auto; }
.wb-right { padding: 10px 14px; overflow: auto; position: relative; }
.wb-sec { font-size: 12px; font-weight: 600; color: var(--fg-soft); margin: 10px 0 6px; }
.wb-sec .tip { color: var(--fg-faint); font-weight: 400; font-size: 10.5px; margin-left: 6px; }
.wb-ds { display: flex; align-items: center; gap: 6px; padding: 7px 10px; border: 1px solid var(--bg-hover); border-radius: 8px; margin-bottom: 6px; font-size: 12.5px; color: var(--fg-soft); cursor: pointer; }
.wb-ds.on { border-color: var(--accent); background: rgba(var(--accent-rgb), .08); color: var(--fg); }
.wb-ds .meta { margin-left: auto; color: var(--fg-faint); font-size: 10.5px; }
/* 关系画布 */
.wb-rel-canvas { position: relative; height: 72px; margin-bottom: 4px; }
.wb-rel-node { position: absolute; top: 32px; height: 40px; background: var(--bg-panel); border: 1px solid var(--bg-hover); border-radius: 8px; display: flex; align-items: center; justify-content: center; gap: 4px; font-size: 11px; color: var(--fg-soft); overflow: hidden; padding: 0 4px; }
.wb-rel-node .nm { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.wb-rel-svg { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
.wb-rel-svg path { stroke: var(--accent); stroke-width: 1.6; fill: none; }
.wb-rel-svg g.lj path { stroke-dasharray: 5 4; }
.wb-rel-svg .dot { fill: var(--accent); }
.wb-rel-tag { position: absolute; top: 44px; transform: translateX(-50%); background: var(--bg-panel); border: 1px solid var(--bg-hover); color: var(--fg-soft); font-size: 10.5px; border-radius: 10px; padding: 2px 8px; cursor: pointer; white-space: nowrap; z-index: 2; }
.wb-rel-tag.sel { border-color: var(--accent); color: var(--fg); }
.wb-rel-hint { position: absolute; top: 42px; left: 50%; transform: translateX(-50%); color: var(--fg-faint); font-size: 11px; }
.wb-rel-edit { border: 1px solid var(--bg-hover); border-radius: 8px; padding: 8px; margin-bottom: 6px; }
.wb-rel-edit .e-head { display: flex; justify-content: space-between; font-size: 11.5px; color: var(--fg-soft); margin-bottom: 6px; }
/* 字段分组 */
.wb-fields { flex: 1; min-height: 0; overflow: auto; }
.wb-frow { display: flex; margin-bottom: 10px; }
.wb-fleft { width: 84px; flex-shrink: 0; border-right: 2px solid var(--bg-hover); padding-right: 6px; font-size: 10.5px; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; gap: 3px; }
.wb-fleft .nm { word-break: break-all; }
.wb-fleft .cnt { color: var(--fg-faint); font-size: 10px; }
.wb-fleft .dot { width: 7px; height: 7px; border-radius: 50%; }
.wb-fright { flex: 1; min-width: 0; padding-left: 6px; }
.wb-field { display: flex; align-items: center; gap: 6px; padding: 4px 8px; border-radius: 7px; margin-bottom: 3px; font-size: 12px; color: var(--fg-soft); cursor: grab; user-select: none; }
.wb-field:hover { background: var(--bg-panel); }
/* 编排区 */
.wb-zone { min-height: 40px; border: 1px dashed var(--bg-hover); border-radius: 8px; padding: 5px; margin-bottom: 4px; display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }
.wb-zone.wb-drop { border-color: var(--accent); background: rgba(var(--accent-rgb), .06); }
.chip { display: inline-flex; align-items: center; gap: 5px; background: var(--bg-panel); border: 1px solid var(--bg-hover); border-radius: 7px; padding: 2px 8px; font-size: 11.5px; color: var(--fg-soft); }
.chip select, .chip input { background: var(--bg-inset); border: 1px solid var(--bg-hover); color: var(--fg-soft); border-radius: 5px; font-size: 11px; padding: 1px 3px; font-family: inherit; }
.chip input { width: 64px; }
.chip .x { cursor: pointer; color: var(--fg-faint); } .chip .x:hover { color: #e06c75; }
.cd { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
.wb-empty { color: var(--fg-faint); font-size: 11px; }
.wb-sql { background: var(--bg-page); border: 1px solid var(--bg-hover); border-radius: 8px; padding: 8px 10px; font-family: Consolas, monospace; font-size: 11px; color: var(--fg-soft); white-space: pre-wrap; min-height: 60px; }
/* 右栏 */
.wb-chart-box { position: relative; height: 320px; background: var(--bg-page); border: 1px solid var(--bg-hover); border-radius: 8px; }
.wb-big { height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; color: var(--fg-faint); font-size: 12px; gap: 4px; }
.wb-big b { font-size: 36px; color: var(--fg); }
.wb-data { overflow: auto; max-height: 240px; }
.wb-table { width: 100%; border-collapse: collapse; font-size: 11.5px; color: var(--fg-soft); }
.wb-table th, .wb-table td { border: 1px solid var(--bg-hover); padding: 4px 7px; text-align: left; white-space: nowrap; }
.wb-table th { color: var(--fg-dim); font-weight: 500; background: var(--bg-panel); }
.wb-flat-btn { position: sticky; bottom: 0; margin-top: auto; background: var(--bg-panel); color: #9ac0ff; border: 1px solid var(--bg-hover); border-radius: 8px; padding: 8px; font-size: 12px; cursor: pointer; }
.wb-flat-btn:hover { border-color: var(--accent); }
</style>
