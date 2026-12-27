<template>
  <div class="page">
    <h2>素材库</h2>

    <!-- 工具栏：分类筛选 + 搜索 + 上传/新建 -->
    <div class="as-toolbar">
      <el-radio-group v-model="cat" size="small">
        <el-radio-button v-for="t in CATS" :key="t.key" :value="t.key">{{ t.label }}</el-radio-button>
      </el-radio-group>
      <el-input v-model="kw" size="small" placeholder="搜索素材名称" style="width:180px" clearable />
      <span class="as-spacer" />
      <el-button size="small" @click="pickImage">⬆ 上传图片</el-button>
      <input ref="fileInput" type="file" accept=".png,.jpg,.jpeg,.gif,.webp,.svg" style="display:none" @change="onFileChosen" />
      <el-button size="small" @click="textDlg = true">📝 新建文本素材</el-button>
    </div>

    <div class="card-grid">
      <div class="card stagger" v-glow v-for="(a, i) in filtered" :key="a.id" :style="{ animationDelay: i * 0.08 + 's' }">
        <h4 :title="a.name">{{ ICON[a.type] || '🎨' }} {{ a.name }}</h4>
        <div v-if="a.type === 'effect'" class="fx-preview" v-html="decoHtml(a.config?.deco || '', a.config || {})"></div>
        <div v-else-if="a.type === 'image'" class="img-preview"><img :src="a.config?.url" :alt="a.name" loading="lazy" /></div>
        <div v-else-if="a.type === 'text'" class="text-preview">{{ plainText(a.config?.html) }}</div>
        <div v-else class="fx-preview fx-static" v-html="decoHtml(decoOfType(a.type), { title: a.name }, {})"></div>
        <p>类型：{{ TYPE_CN[a.type] || a.type }}<span v-if="a.config?.size"> · {{ Math.round(a.config.size / 1024) }}KB</span></p>
        <div class="ops">
          <button class="op-btn" @click="rename(a)">重命名</button>
          <button class="op-btn" @click="previewAsset(a)">预览</button>
          <button class="op-btn warn" @click="del(a)">删除</button>
        </div>
      </div>
      <p v-if="!filtered.length" style="color:var(--fg-dim)">没有匹配的素材。</p>
    </div>

    <!-- 图片大图预览 -->
    <el-dialog v-model="viewDlg" :title="viewRow?.name || '预览'" width="720px">
      <img v-if="viewRow?.type === 'image'" :src="viewRow.config?.url" style="width:100%; border-radius:8px" />
      <div v-else-if="viewRow?.type === 'text'" class="text-preview" style="max-height:400px" v-html="viewRow.config?.html"></div>
      <div v-else class="fx-preview" style="height:160px" v-html="decoHtml(viewRow?.config?.deco || decoOfType(viewRow?.type || 'deco'), viewRow?.config || {}, {})"></div>
      <template #footer><el-button @click="viewDlg = false">关闭</el-button></template>
    </el-dialog>

    <!-- 新建文本素材 -->
    <el-dialog v-model="textDlg" title="新建文本素材" width="560px" :close-on-click-modal="false">
      <div class="tx-row"><label>名称</label><el-input v-model="textForm.name" placeholder="如：数据说明文字" /></div>
      <div class="tx-row"><label>内容</label>
        <el-input v-model="textForm.html" type="textarea" :rows="5" placeholder="支持 HTML 片段；纯文本也可以直接粘贴" /></div>
      <template #footer>
        <el-button @click="textDlg = false">取消</el-button>
        <el-button type="primary" @click="saveText">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { decoHtml, runFx } from '../deco'
import { api } from '../api'

const ICON: Record<string, string> = { background: '🖼', border: '🔲', deco: '✨', clock: '🕒', effect: '🎬', image: '🖼', text: '📝', title: '🏷' }
const TYPE_CN: Record<string, string> = { background: '背景', border: '边框', deco: '装饰', clock: '时钟', effect: '动效', image: '图片', text: '文本', title: '标题' }
const CATS = [
  { key: 'all', label: '全部' },
  { key: 'effect', label: '动效' },
  { key: 'image', label: '图片' },
  { key: 'text', label: '文本' },
  { key: 'deco', label: '装饰/边框' },
  { key: 'other', label: '其他' },
]

const assets = ref<any[]>([])
const cat = ref('all')
const kw = ref('')
const fileInput = ref<HTMLInputElement | null>(null)
const viewDlg = ref(false)
const viewRow = ref<any>(null)
const textDlg = ref(false)
const textForm = ref({ name: '', html: '' })

const filtered = computed(() => {
  let list = assets.value
  if (cat.value === 'deco') list = list.filter(a => ['deco', 'border', 'background'].includes(a.type))
  else if (cat.value === 'other') list = list.filter(a => !['effect', 'image', 'text', 'deco', 'border', 'background'].includes(a.type))
  else if (cat.value !== 'all') list = list.filter(a => a.type === cat.value)
  if (kw.value.trim()) list = list.filter(a => (a.name || '').toLowerCase().includes(kw.value.trim().toLowerCase()))
  return list
})

/* 装饰类素材（border/title/clock）没有 effect.deco，用类型名渲染静态预览 */
function decoOfType(t: string) {
  return ['border', 'title', 'clock', 'deco'].includes(t) ? t : 'deco'
}

function plainText(html?: string) {
  const d = document.createElement('div')
  d.innerHTML = html || ''
  return (d.textContent || '').slice(0, 80)
}

async function load() {
  assets.value = await api.get('/api/assets')
  await nextTick()
  runFx()
}

/* ---- 上传图片 ---- */
function pickImage() { fileInput.value?.click() }

async function onFileChosen(e: Event) {
  const inp = e.target as HTMLInputElement
  const f = inp.files?.[0]
  if (!f) return
  const fd = new FormData()
  fd.append('file', f)
  try {
    const r = await api.upload('/api/assets/upload', fd)
    if (r?.detail) throw new Error(r.detail?.message || '上传失败')
    ElMessage.success('图片素材已上传')
    await load()
  } catch (err: any) {
    ElMessage.error(err?.message || '上传失败')
  }
  inp.value = ''
}

/* ---- 文本素材 ---- */
async function saveText() {
  if (!textForm.value.name.trim() || !textForm.value.html.trim()) return ElMessage.warning('名称与内容为必填')
  await api.post('/api/assets', { name: textForm.value.name.trim(), type: 'text', config: { html: textForm.value.html } })
  textDlg.value = false
  textForm.value = { name: '', html: '' }
  ElMessage.success('文本素材已创建')
  await load()
}

/* ---- 重命名 / 预览 / 删除 ---- */
async function rename(a: any) {
  const { value } = await ElMessageBox.prompt('素材名称', '重命名', { inputValue: a.name })
  if (!value?.trim()) return
  await api.put(`/api/assets/${a.id}`, { name: value.trim() })
  ElMessage.success('已重命名')
  await load()
}

function previewAsset(a: any) {
  viewRow.value = a
  viewDlg.value = true
  nextTick(() => runFx())
}

async function del(a: any) {
  await ElMessageBox.confirm(`确定删除素材「${a.name}」吗？`, '删除', { type: 'warning' })
  await api.del(`/api/assets/${a.id}`)
  ElMessage.success('已删除')
  await load()
}

onMounted(load)
</script>

<style scoped>
.as-toolbar { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }
.as-spacer { flex: 1; }
.fx-preview { height: 72px; margin: 8px 0; border-radius: 8px; overflow: hidden; }
.fx-static { display: flex; align-items: center; }
.img-preview { height: 110px; margin: 8px 0; border-radius: 8px; overflow: hidden; background: var(--bg-inset); display: flex; align-items: center; justify-content: center; }
.img-preview img { max-width: 100%; max-height: 100%; object-fit: contain; }
.text-preview { height: 110px; margin: 8px 0; border-radius: 8px; overflow: hidden; background: var(--bg-inset); padding: 10px 12px; color: var(--fg-soft); font-size: 12px; line-height: 1.7; word-break: break-all; }
.card .ops { margin-top: 8px; gap: 8px; }
.tx-row { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 10px; }
.tx-row > label { width: 46px; text-align: right; color: var(--fg-dim); font-size: 12.5px; line-height: 30px; flex-shrink: 0; }
</style>
