<template>
  <div class="ed-page">
    <!-- 顶栏 -->
    <div class="ed-topbar">
      <span class="logo"><i></i>智报 · 智能报告编辑平台</span>
      <span class="ed-label">编辑报告</span>
      <input v-model="pageName" class="ed-name" placeholder="报告名称" />
      <span class="ed-label">画布 {{ canvas.w }} × {{ canvas.h }}</span>
      <span class="ed-spacer" />
      <template v-if="!previewMode">
        <el-button size="small" @click="back">← 返回列表</el-button>
        <el-button size="small" @click="exportHtml">⬇ 导出 HTML</el-button>
        <el-button size="small" @click="clearCanvas">清空</el-button>
        <el-button size="small" type="primary" @click="save">✓ 保存报告</el-button>
        <el-button size="small" type="primary" plain @click="togglePreview(true)">▶ 预览大屏</el-button>
      </template>
      <el-button v-else size="small" type="primary" @click="togglePreview(false)">✕ 退出预览</el-button>
    </div>

    <!-- 预览态：仅画布 -->
    <div v-if="previewMode" class="ed-stage-wrap">
      <div class="ed-canvas-outer" :style="outerStyle">
        <div class="ed-canvas" :style="canvasStyle">
          <div v-for="c in comps" :key="c.uid" class="comp-box"
               :style="{ left: c.x+'px', top: c.y+'px', width: c.w+'px', height: c.h+'px' }">
            <div class="comp-title" v-if="c.title && c.instanceType==='qa'">{{ c.title }}</div>
            <div class="comp-body" :class="{ 'has-title': c.title && c.instanceType==='qa' }" :style="bodyStyle(c)" v-html="compHtml(c)" v-if="isHtmlComp(c)" />
            <div v-else class="comp-body" :class="{ 'has-title': c.title && c.instanceType==='qa' }" :style="bodyStyle(c)">
              <div v-if="c.type==='metric'" style="height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center">
                <b style="font-size:32px;color:var(--fg)">{{ (c.option?.value ?? 0).toLocaleString() }}</b>
                <span style="color:var(--fg-dim);font-size:12px">{{ c.option?.name || '' }}</span>
              </div>
              <div v-else :id="'ed-chart-'+c.uid" style="width:100%;height:100%" />
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 编辑态：三栏 -->
    <div v-else class="ed-main">
      <!-- 左：组件库（支持拖拽到画布任意位置） -->
      <div class="lib-panel">
        <div class="lib-title">问答库 · 数据组件</div>
        <div class="lib-grid" @mousemove="dockWave" @mouseleave="dockReset">
          <div v-for="q in qaLib" :key="q.id" class="lib-item" :title="q.name" draggable="true"
               @dragstart="onDragStart($event, { kind: 'qa', id: q.id })" @click="addQa(q)">
            <div class="ic">{{ qaIcon(q.type) }}</div><div class="nm">{{ q.name }}</div>
          </div>
          <p v-if="!qaLib.length" class="lib-empty">问答库还没有组件，先去问答工作台新建。</p>
        </div>
        <div class="lib-title">素材库 · 装饰组件</div>
        <div class="lib-grid" @mousemove="dockWave" @mouseleave="dockReset">
          <div v-for="t in ASSET_TYPES" :key="t.type" class="lib-item" :title="t.name" draggable="true"
               @dragstart="onDragStart($event, { kind: 'asset', type: t.type, name: t.name, w: t.w, h: t.h })" @click="addAsset(t)">
            <div class="ic">{{ t.ic }}</div><div class="nm">{{ t.name }}</div>
          </div>
        </div>
        <div class="lib-title">素材库 · 动效素材</div>
        <div class="lib-grid" @mousemove="dockWave" @mouseleave="dockReset">
          <div v-for="a in fxAssets" :key="a.id" class="lib-item" :title="a.name" draggable="true"
               @dragstart="onDragStart($event, { kind: 'fx', asset: a })" @click="addFx(a)">
            <div class="ic">{{ FX_ICON[a.config?.deco] || '✨' }}</div><div class="nm">{{ a.name }}</div>
          </div>
          <p v-if="!fxAssets.length" class="lib-empty">素材库还没有动效素材。</p>
        </div>
        <div class="lib-title">操作提示</div>
        <p class="lib-tip">拖拽组件到画布任意位置<br>或点击添加到默认位置<br>点击画布组件选中，右侧改样式<br>选中后按 Delete 删除</p>
      </div>

      <!-- 中：画布 -->
      <div class="ed-stage-wrap" @mousedown.self="select(null)" @dragover.prevent @drop="onDrop">
        <div class="ed-canvas-outer" :style="outerStyle">
          <div class="ed-canvas" :style="canvasStyle" @mousedown.self="select(null)">
            <div v-for="c in comps" :key="c.uid" class="comp-box edit-comp"
                 :class="{ selected: selUid === c.uid }"
                 :style="{ left: c.x+'px', top: c.y+'px', width: c.w+'px', height: c.h+'px' }"
                 @mousedown.stop="startDrag($event, c)">
              <span class="comp-tag">{{ compLabel(c) }}</span>
              <div class="comp-title" v-if="c.title && c.instanceType==='qa'">{{ c.title }}</div>
              <div class="comp-body" :class="{ 'has-title': c.title && c.instanceType==='qa' }" :style="bodyStyle(c)" v-html="compHtml(c)" v-if="isHtmlComp(c)" />
              <div v-else class="comp-body" :class="{ 'has-title': c.title && c.instanceType==='qa' }" :style="bodyStyle(c)">
                <div v-if="c.type==='metric'" style="height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center">
                  <b style="font-size:32px;color:var(--fg)">{{ (c.option?.value ?? 0).toLocaleString() }}</b>
                  <span style="color:var(--fg-dim);font-size:12px">{{ c.option?.name || '' }}</span>
                </div>
                <div v-else :id="'ed-chart-'+c.uid" style="width:100%;height:100%" />
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 右：属性面板 -->
      <div class="prop-panel">
        <div class="prop-title">组件属性</div>
        <div v-if="!sel" class="prop-hint">未选中组件<br><br>先从左侧添加一个组件</div>
        <div v-else class="prop-form">
          <div class="prop-row"><label>组件</label><input :value="compLabel(sel)" disabled /></div>
          <div class="prop-row"><label>X</label><input type="number" v-model.number="sel.x" /></div>
          <div class="prop-row"><label>Y</label><input type="number" v-model.number="sel.y" /></div>
          <div class="prop-row"><label>宽</label><input type="number" v-model.number="sel.w" /></div>
          <div class="prop-row"><label>高</label><input type="number" v-model.number="sel.h" /></div>
          <div class="prop-row"><label>标题</label><input v-model="sel.title" placeholder="组件标题（选填）" /></div>
          <div class="prop-row"><label>背景色</label><input type="color" v-model="sel.style.bgHex" /></div>
          <div class="prop-row"><label>字体色</label><input type="color" v-model="sel.style.colorHex" /></div>
          <div class="prop-row"><label>字号</label><input type="number" v-model.number="sel.style.fontSize" /></div>
          <div class="prop-row"><label>圆角</label><input type="range" min="0" max="30" v-model.number="sel.style.radius" /></div>
          <div class="prop-row"><label>透明度</label><input type="range" min="0.2" max="1" step="0.05" v-model.number="sel.style.opacity" /></div>
          <div class="prop-row"><label>图层</label>
            <div class="layer-btns">
              <button type="button" @click="layerMove('top')" title="移到最上层">置顶</button>
              <button type="button" @click="layerMove('up')" title="上移一层">↑</button>
              <button type="button" @click="layerMove('down')" title="下移一层">↓</button>
              <button type="button" @click="layerMove('bottom')" title="移到最下层">置底</button>
            </div>
          </div>
          <el-button size="small" style="margin-top:12px; color:#ff5c5c; border-color:#ff5c5c" @click="delSel">删除组件</el-button>
        </div>
        <div class="prop-title" style="margin-top:22px">画布设置</div>
        <div class="prop-row"><label>背景色</label><input type="color" v-model="canvas.bg" /></div>
        <div class="prop-row"><label>宽</label><input type="number" v-model.number="canvas.width" @change="refreshScale" /></div>
        <div class="prop-row"><label>高</label><input type="number" v-model.number="canvas.height" @change="refreshScale" /></div>
        <p class="prop-note">发布后播放器按此尺寸等比缩放，绑定数据集的组件按用户组织权限过滤取数。</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { decoHtml, runFx } from '../deco'
import { ElMessage } from 'element-plus'
import { api } from '../api'
import { withThemeOption } from '../themes'

const route = useRoute()
const router = useRouter()

const ASSET_TYPES = [
  { type: 'title', name: '标题栏', ic: '🏷', w: 600, h: 64 },
  { type: 'border', name: '科技边框', ic: '🔲', w: 400, h: 300 },
  { type: 'clock', name: '实时时钟', ic: '🕒', w: 280, h: 70 },
  { type: 'deco', name: '流光装饰', ic: '✨', w: 300, h: 40 }
]
const FX_ICON: Record<string, string> = { glowborder: '🌈', flipnum: '🎰', countup: '🔢' }
const QA_ICON: Record<string, string> = { metric: '📊', line: '📈', bar: '📶', pie: '🥧', table: '📋', gauge: '⏱', rank: '🔥', aitext: '🤖' }

let uidSeq = 0
const pageId = ref<number>(0)
const pageName = ref('')
const canvas = ref<any>({ width: 1600, height: 900, bg: '#0b1e3d' })
const comps = ref<any[]>([])
const selUid = ref<number | null>(null)
const qaLib = ref<any[]>([])
const fxAssets = ref<any[]>([])
const previewMode = ref(false)
const scale = ref(1)
const charts: Record<number, echarts.ECharts> = {}

const sel = computed(() => comps.value.find(c => c.uid === selUid.value) || null)

const canvasStyle = computed(() => ({
  width: canvas.value.width + 'px', height: canvas.value.height + 'px',
  background: canvas.value.bg,
  transform: `scale(${scale.value})`
}))
const outerStyle = computed(() => ({
  width: canvas.value.width * scale.value + 'px',
  height: canvas.value.height * scale.value + 'px'
}))

function computeScale(): number {
  const wrap = document.querySelector('.ed-stage-wrap') as HTMLElement | null
  if (!wrap) return scale.value
  return Math.min((wrap.clientWidth - 48) / canvas.value.width, (wrap.clientHeight - 48) / canvas.value.height, 1)
}

function refreshScale() {
  scale.value = computeScale()
  for (const ch of Object.values(charts)) ch.resize()
}

function defaultStyle() {
  return { bgHex: '#14203c', colorHex: 'var(--fg)', fontSize: 14, opacity: 1, radius: 10 }
}

function qaIcon(t: string) { return QA_ICON[t] || '🧩' }
function compLabel(c: any) {
  if (c.instanceType === 'qa') return c.name || '问答组件'
  return c.name || (ASSET_TYPES.find(t => t.type === c.type) || {}).name || c.type
}
function isHtmlComp(c: any) { return c.instanceType === 'asset' || c.option?.type === 'table' }

/* ---- 装饰/动效组件与表格：本地 HTML 渲染（与播放器/素材库共用 deco.ts）---- */
function compHtml(c: any): string {
  if (c.instanceType === 'asset')
    return decoHtml(c.type, { title: c.title, value: c.fxValue }, c.style)
  if (c.option?.type === 'table') {
    const s = c.style
    const cols: string[] = c.option.columns || []
    const rows: any[] = c.option.rows || []
    return `<div style="height:100%;overflow:auto"><table style="width:100%;font-size:12px;color:${s.colorHex};border-collapse:collapse">
      <tr>${cols.map((x: string) => `<th style="border:1px solid var(--border);padding:4px">${x}</th>`).join('')}</tr>
      ${rows.slice(0, 20).map((r: any) => `<tr>${cols.map((x: string) => `<td style="border:1px solid var(--border);padding:4px">${r[x] ?? ''}</td>`).join('')}</tr>`).join('')}
    </table></div>`
  }
  return ''
}

function bodyStyle(c: any) {
  const s = c.style
  return {
    background: s.bgHex + 'cc', color: s.colorHex, borderRadius: s.radius + 'px',
    fontSize: s.fontSize + 'px', opacity: s.opacity
  }
}

/* ---- 添加组件（点击 = 默认位置；拖拽 = 落点位置）---- */
let dragItem: any = null
function onDragStart(e: DragEvent, item: any) {
  dragItem = item
  e.dataTransfer?.setData('text/plain', 'fx')
}

function onDrop(e: DragEvent) {
  e.preventDefault()
  const item = dragItem
  dragItem = null
  if (!item || previewMode.value) return
  const cv = document.querySelector('.ed-canvas') as HTMLElement | null
  if (!cv) return
  const r = cv.getBoundingClientRect()
  const x = (e.clientX - r.left) / scale.value
  const y = (e.clientY - r.top) / scale.value
  if (item.kind === 'qa') { const q = qaLib.value.find((q: any) => q.id === item.id); if (q) addQa(q, x, y) }
  else if (item.kind === 'asset') addAsset({ type: item.type, name: item.name, w: item.w, h: item.h }, x, y)
  else if (item.kind === 'fx') addFx(item.asset, x, y)
}
/* 玻璃停靠栏：指针扫过时图标按距离依次抬升（近处高、远处低），移开回弹 */
function dockWave(e: MouseEvent) {
  const grid = e.currentTarget as HTMLElement
  for (const it of Array.from(grid.querySelectorAll<HTMLElement>('.lib-item'))) {
    const r = it.getBoundingClientRect()
    const d = Math.hypot(e.clientX - (r.left + r.width / 2), e.clientY - (r.top + r.height / 2))
    const t = Math.max(0, 1 - d / 170)
    it.style.transform = `translateY(${-7 * t}px) scale(${1 + 0.09 * t})`
  }
}
function dockReset(e: Event) {
  (e.currentTarget as HTMLElement).querySelectorAll<HTMLElement>('.lib-item').forEach(it => { it.style.transform = '' })
}

async function addQa(q: any, x?: number, y?: number) {
  const inst = { uid: ++uidSeq, instanceType: 'qa', refId: q.id, type: q.type, name: q.name,
                 title: '', x: x != null ? Math.max(0, Math.round(x - 240)) : 80 + (uidSeq % 6) * 60,
                 y: y != null ? Math.max(0, Math.round(y - 150)) : 60 + (uidSeq % 6) * 50, w: 480, h: 300,
                 style: defaultStyle(), option: null as any }
  comps.value.push(inst)
  select(inst.uid)
  await renderQa(inst)
}

async function renderQa(inst: any) {
  try {
    const r = await api.post(`/api/qa/components/${inst.refId}/render`, {})
    inst.option = r.option
    await nextTick()
    mountChart(inst)
  } catch { inst.option = null }
}

function mountChart(inst: any) {
  if (inst.instanceType !== 'qa' || !inst.option) return
  const t = inst.option.type
  if (t === 'metric' || t === 'table') return
  const el = document.getElementById('ed-chart-' + inst.uid)
  if (!el) return
  charts[inst.uid]?.dispose()
  const ch = echarts.init(el)
  charts[inst.uid] = ch
  ch.setOption(withThemeOption(inst.option))
}

function addAsset(t: any, x?: number, y?: number) {
  const inst = { uid: ++uidSeq, instanceType: 'asset', refId: 0, type: t.type, name: t.name,
                 title: t.type === 'title' ? '香山公园客流大数据监测' : '',
                 x: x != null ? Math.max(0, Math.round(x - t.w / 2)) : 80 + (uidSeq % 6) * 60,
                 y: y != null ? Math.max(0, Math.round(y - t.h / 2)) : 60 + (uidSeq % 6) * 50, w: t.w, h: t.h,
                 style: defaultStyle(), option: null as any, fxValue: '' }
  comps.value.push(inst)
  select(inst.uid)
  nextTick(() => runFx())
}

/* 动效素材：从素材库 API 读取，拖到画布生成对应动效组件 */
function addFx(a: any, x?: number, y?: number) {
  const deco = a.config?.deco || 'glowborder'
  const t = { type: deco, name: a.name, w: a.config?.w || 420, h: a.config?.h || 140 }
  const inst = { uid: ++uidSeq, instanceType: 'asset', refId: 0, type: deco, name: a.name,
                 title: deco === 'countup' ? (a.config?.title || '实时数据') : '',
                 x: x != null ? Math.max(0, Math.round(x - t.w / 2)) : 80 + (uidSeq % 6) * 60,
                 y: y != null ? Math.max(0, Math.round(y - t.h / 2)) : 60 + (uidSeq % 6) * 50, w: t.w, h: t.h,
                 style: defaultStyle(), option: null as any, fxValue: a.config?.value ?? '' }
  comps.value.push(inst)
  select(inst.uid)
  nextTick(() => runFx())
}

/* ---- 选中 / 拖拽 / 删除 ---- */
function select(uid: number | null) { selUid.value = uid }

function startDrag(e: MouseEvent, c: any) {
  select(c.uid)
  const cv = document.querySelector('.ed-canvas') as HTMLElement
  const dragScale = scale.value
  const sx = e.clientX, sy = e.clientY, ox = c.x, oy = c.y
  const mv = (ev: MouseEvent) => {
    c.x = Math.max(0, ox + (ev.clientX - sx) / dragScale)
    c.y = Math.max(0, oy + (ev.clientY - sy) / dragScale)
  }
  const up = () => {
    window.removeEventListener('mousemove', mv)
    window.removeEventListener('mouseup', up)
  }
  window.addEventListener('mousemove', mv)
  window.addEventListener('mouseup', up)
  e.preventDefault()
}

function delSel() {
  if (!sel.value) return
  charts[sel.value.uid]?.dispose()
  delete charts[sel.value.uid]
  comps.value = comps.value.filter(c => c.uid !== selUid.value)
  select(null)
}

/* ---- 图层顺序：数组顺序即 DOM 叠放次序（后渲染在上）---- */
function layerMove(dir: 'top' | 'up' | 'down' | 'bottom') {
  if (!sel.value) return
  const arr = comps.value
  const i = arr.findIndex(c => c.uid === selUid.value)
  if (i < 0) return
  const [it] = arr.splice(i, 1)
  if (dir === 'top') arr.push(it)
  else if (dir === 'bottom') arr.unshift(it)
  else if (dir === 'up') arr.splice(Math.min(arr.length, i + 1), 0, it)
  else arr.splice(Math.max(0, i - 1), 0, it)
  comps.value = [...arr]
}

/* ---- 导出自包含 HTML 快照：图表转图片内嵌 + 主题变量随行 ---- */
function exportHtml() {
  const cs = getComputedStyle(document.documentElement)
  const VAR_NAMES = ['--bg-page', '--bg-panel', '--bg-inset', '--bg-hover', '--border', '--fg', '--fg-soft', '--fg-dim', '--fg-faint', '--accent']
  const vars = VAR_NAMES.map(v => `${v}:${cs.getPropertyValue(v).trim()}`).join(';')
  const parts = comps.value.map(c => {
    let inner = ''
    if (c.instanceType === 'qa') {
      if (c.option?.type === 'metric') {
        inner = `<div style="height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center"><b style="font-size:32px;color:var(--fg)">${(c.option.value ?? 0).toLocaleString()}</b><span style="color:var(--fg-dim);font-size:12px">${c.option.name || ''}</span></div>`
      } else if (c.option?.type === 'table') {
        inner = compHtml(c)
      } else if (c.option) {
        const ch = charts[c.uid]
        const img = ch ? ch.getDataURL({ pixelRatio: 2, backgroundColor: 'transparent' }) : ''
        inner = `<img src="${img}" style="width:100%;height:100%;object-fit:contain" />`
      }
      const bs = bodyStyle(c)
      const title = c.title ? `<div class="comp-title">${c.title}</div>` : ''
      inner = `${title}<div class="comp-body${c.title ? ' has-title' : ''}" style="background:${bs.background};color:${bs.color};border-radius:${bs.borderRadius};font-size:${bs.fontSize};opacity:${bs.opacity}">${inner}</div>`
    } else {
      inner = decoHtml(c.type, { title: c.title, value: c.fxValue }, c.style)
    }
    return `  <div class="comp-box" style="left:${Math.round(c.x)}px;top:${Math.round(c.y)}px;width:${Math.round(c.w)}px;height:${Math.round(c.h)}px">${inner}</div>`
  }).join('\n')
  const html = `<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>${pageName.value || '报告'}</title><style>
:root{${vars}}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--bg-page);display:flex;align-items:center;justify-content:center;min-height:100vh;font-family:'Helvetica Neue',Arial,'Microsoft YaHei',sans-serif}
#canvas{position:relative;width:${canvas.value.width}px;height:${canvas.value.height}px;background:${canvas.value.bg};overflow:hidden;transform-origin:center center}
.comp-box{position:absolute;overflow:hidden}
.comp-title{height:26px;line-height:26px;padding:0 10px;color:var(--fg-dim);font-size:12px}
.comp-body{height:100%;position:relative}
.comp-body.has-title{height:calc(100% - 26px)}
.fx-gb{background:conic-gradient(from var(--fx-angle), #22c7a9, #4f7cff, #9b6bff, #22c7a9);animation:fx-spin 4s linear infinite}
@keyframes fx-spin{to{--fx-angle:360deg}}
@property --fx-angle{syntax:'<angle>';initial-value:0deg;inherits:false}
.fx-flip{display:flex;align-items:center;justify-content:center;height:100%;font-weight:700;letter-spacing:2px}
.fx-digit{display:inline-block;height:1em;line-height:1em;overflow:hidden}
.fx-digit i{display:block;height:1em;font-style:normal;transition:transform 1.1s cubic-bezier(.22,.61,.36,1)}
.fx-sep{display:inline-block}
.fx-clock{display:flex;align-items:center;justify-content:center;gap:14px;height:100%}
.fx-clock-time{color:#4fd1ff}
</style></head><body>
<div id="canvas">
${parts}
</div>
<script>
document.querySelectorAll('.fx-digit').forEach(function(w){var d=Number(w.dataset.d||0);requestAnimationFrame(function(){w.querySelectorAll('i').forEach(function(s){s.style.transform='translateY(-'+d+'em)'})})});
function tickClock(){var t=new Date();var a=document.querySelectorAll('.fx-clock-date');var b=document.querySelectorAll('.fx-clock-time');if(!a.length&&!b.length)return;var ds=t.toLocaleDateString('zh-CN',{month:'long',day:'numeric',weekday:'long'});var ts=t.toLocaleTimeString('zh-CN',{hour12:false});a.forEach(function(e){e.textContent=ds});b.forEach(function(e){e.textContent=ts})}
tickClock();setInterval(tickClock,1000);
function fit(){var w=Math.min(window.innerWidth-32,${canvas.value.width});document.getElementById('canvas').style.transform='scale('+(w/${canvas.value.width})+')'}
window.addEventListener('resize',fit);fit();
<\/script></body></html>`
  const blob = new Blob([html], { type: 'text/html;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = `${(pageName.value || '报告').replace(/[\\/:*?"<>|]/g, '_')}.html`
  a.click()
  URL.revokeObjectURL(a.href)
  ElMessage.success(`已导出 HTML 快照（${comps.value.length} 个组件）`)
}

function onKeydown(e: KeyboardEvent) {
  const tag = (e.target as HTMLElement)?.tagName
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return
  if (e.key === 'Delete' && sel.value && !previewMode.value) delSel()
}

function clearCanvas() {
  for (const ch of Object.values(charts)) ch.dispose()
  for (const k of Object.keys(charts)) delete charts[Number(k)]
  comps.value = []
  select(null)
}

/* ---- 预览 ---- */
function togglePreview(on: boolean) {
  previewMode.value = on
  select(null)
  if (on) {
    nextTick(() => {
      refreshScale()
      for (const c of comps.value) if (c.option && !['metric', 'table'].includes(c.option.type)) mountChart(c)
      runFx()
    })
  } else {
    for (const ch of Object.values(charts)) ch.dispose()
    for (const k of Object.keys(charts)) delete charts[Number(k)]
    nextTick(() => { refreshScale(); for (const c of comps.value) if (c.option) mountChart(c); runFx() })
  }
}

/* ---- 加载 / 保存 ---- */
async function loadPage() {
  qaLib.value = await api.get('/api/qa/components')
  fxAssets.value = (await api.get('/api/assets')).filter((a: any) => a.type === 'effect')
  if (route.params.id === 'new') {
    const r = await api.post('/api/pages', { name: '未命名报告' })
    pageId.value = r.id
    pageName.value = '未命名报告'
    router.replace(`/editor/${r.id}`)
    return
  }
  const p = await api.get(`/api/pages/${route.params.id}`)
  pageId.value = p.id
  pageName.value = p.name
  canvas.value = { width: p.canvas?.width || 1600, height: p.canvas?.height || 900, bg: p.canvas?.bg || '#0b1e3d' }
  for (const it of p.comps || []) {
    const cfg = it.config || {}
    const qa = qaLib.value.find(q => q.id === it.refId)
    const inst = { uid: ++uidSeq, instanceType: it.instanceType, refId: it.refId,
                   type: it.instanceType === 'qa' ? (qa?.type || 'bar') : (cfg.deco || 'title'),
                   name: qa?.name || cfg.decoName || '问答组件', title: cfg.title || '',
                   x: cfg.x ?? 80, y: cfg.y ?? 60, w: cfg.w ?? 480, h: cfg.h ?? 300,
                   style: { ...defaultStyle(), ...(cfg.style || {}) }, option: null as any,
                   fxValue: cfg.value ?? '' }
    comps.value.push(inst)
    if (it.instanceType === 'qa') await renderQa(inst)
  }
  await nextTick()
  refreshScale()
}

async function save() {
  if (!pageName.value.trim()) return ElMessage.warning('请填写报告名称')
  const payload = {
    name: pageName.value.trim(),
    canvas: { ...canvas.value },
    comps: comps.value.map(c => ({
      instanceType: c.instanceType, refId: c.refId,
      config: { x: Math.round(c.x), y: Math.round(c.y), w: Math.round(c.w), h: Math.round(c.h),
                title: c.title, style: c.style, deco: c.instanceType === 'asset' ? c.type : undefined,
                decoName: c.instanceType === 'asset' ? compLabel(c) : undefined,
                value: c.instanceType === 'asset' && c.fxValue !== '' ? c.fxValue : undefined }
    }))
  }
  await api.put(`/api/pages/${pageId.value}`, payload)
  ElMessage.success(`已保存（${comps.value.length} 个组件）`)
}

function back() { router.push('/report') }

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('resize', refreshScale)
  await loadPage()
  refreshScale()
  runFx()
  const q = new URLSearchParams(location.search)
  if (q.get('sel') === '1' && comps.value.length) select(comps.value[0].uid)
  if (q.get('fx') === '1') fxAssets.value.forEach((a: any, i: number) => addFx(a, 340 + i * 470, 700))
  if (q.get('preview') === '1') togglePreview(true)
})

onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('resize', refreshScale)
  for (const ch of Object.values(charts)) ch.dispose()
})
</script>

<style scoped>
.ed-page { position: fixed; inset: 0; background: var(--bg-inset); z-index: 50; display: flex; flex-direction: column; }
.ed-topbar { height: 52px; display: flex; align-items: center; gap: 12px; padding: 0 16px; background: var(--bg-panel); border-bottom: 1px solid var(--border); flex-shrink: 0; }
.ed-label { color: var(--fg-dim); font-size: 12px; }
.ed-name { width: 180px; background: var(--bg-inset); border: 1px solid var(--border); color: var(--fg); border-radius: 6px; padding: 5px 8px; font-size: 12.5px; }
.ed-name:focus { outline: none; border-color: var(--accent); }
.ed-spacer { flex: 1; }

.ed-main { flex: 1; display: flex; min-height: 0; }
.ed-stage-wrap { flex: 1; display: flex; align-items: center; justify-content: center; overflow: hidden; min-width: 0; }
.ed-canvas-outer { position: relative; }
.ed-canvas { position: absolute; top: 0; left: 0; transform-origin: 0 0;
  background-image: linear-gradient(rgba(79,124,255,.06) 1px, transparent 1px), linear-gradient(90deg, rgba(79,124,255,.06) 1px, transparent 1px);
  background-size: 40px 40px; }

.lib-panel { width: 230px; background: var(--bg-panel); border-right: 1px solid var(--border); padding: 14px; overflow-y: auto; flex-shrink: 0; }
.lib-title { color: var(--fg); font-size: 12.5px; font-weight: 600; margin: 12px 0 8px; }
.lib-title:first-child { margin-top: 0; }
.lib-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.lib-item { background: var(--bg-inset); border: 1px solid var(--border); border-radius: 8px; padding: 10px 6px; text-align: center; cursor: pointer; transition: transform .3s cubic-bezier(.34, 1.56, .64, 1), border-color .15s; will-change: transform; }
.lib-item:hover { border-color: var(--accent); }
.lib-item .ic { font-size: 18px; }
.lib-item .nm { color: #b9bfd0; font-size: 11px; margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.lib-empty { color: var(--fg-dim); font-size: 11.5px; grid-column: 1 / -1; line-height: 1.7; }
.lib-tip { color: var(--fg-dim); font-size: 12px; line-height: 1.9; padding: 0 4px; }

.prop-panel { width: 250px; background: var(--bg-panel); border-left: 1px solid var(--border); padding: 14px; overflow-y: auto; flex-shrink: 0; }
.prop-title { color: var(--fg); font-size: 12.5px; font-weight: 600; margin-bottom: 10px; }
.prop-hint { color: var(--fg-dim); font-size: 12px; text-align: center; margin-top: 30px; line-height: 1.8; }
.prop-row { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.prop-row label { width: 50px; color: var(--fg-dim); font-size: 12px; flex-shrink: 0; }
.prop-row input { flex: 1; min-width: 0; background: var(--bg-inset); border: 1px solid var(--border); color: var(--fg); border-radius: 6px; padding: 5px 8px; font-size: 12px; }
.prop-row input[type=color] { width: 36px; height: 26px; cursor: pointer; padding: 1px; }
.prop-row input:disabled { opacity: .6; }
.prop-row input[type=range] { padding: 0; }
.prop-note { color: var(--fg-dim); font-size: 11px; line-height: 1.7; margin-top: 8px; }

.comp-box { position: absolute; overflow: hidden; }
.comp-box.edit-comp { cursor: move; user-select: none; }
.comp-box.edit-comp.selected { outline: 2px solid var(--accent); outline-offset: 2px; }
.layer-btns { display: flex; gap: 4px; flex: 1; }
.layer-btns button { flex: 1; background: var(--bg-inset); border: 1px solid var(--border); color: var(--fg-soft); border-radius: 5px; padding: 4px 0; font-size: 11px; cursor: pointer; transition: all .15s; }
.layer-btns button:hover { border-color: var(--accent); color: var(--accent); }
.comp-tag { position: absolute; top: -20px; left: 0; font-size: 10px; background: var(--accent); color: #fff; padding: 1px 6px; border-radius: 4px; white-space: nowrap; display: none; z-index: 5; }
.comp-box.edit-comp.selected .comp-tag { display: block; }
.comp-title { height: 26px; line-height: 26px; padding: 0 10px; color: var(--fg-dim); font-size: 12px; }
.comp-body { height: 100%; position: relative; }
.comp-body.has-title { height: calc(100% - 26px); }
</style>
