<template>
  <div class="page">
    <h2>数据源</h2>

    <!-- 三张类型卡片：只保留类型名与真实统计，细节说明收进 ？ 悬浮提示 -->
    <div class="ds-cards">
      <div class="ds-card stagger" v-glow style="animation-delay:0s">
        <span class="ds-badge api">API 接口</span>
        <h4>HTTP 接口接入
          <el-tooltip content="GET / POST 拉取 JSON · XML · CSV，支持 Token / OAuth 鉴权、自定义请求头与数据路径解析" placement="top">
            <i class="q-mark">？</i>
          </el-tooltip>
        </h4>
        <div class="ds-meta"><span>已接入 {{ countByType('api') }} 个数据集</span>
          <el-button link type="primary" @click="apiDlg = true">＋ 新增</el-button></div>
      </div>
      <div class="ds-card stagger" v-glow style="animation-delay:.08s">
        <span class="ds-badge db">直连数据库</span>
        <h4>数据库实时查询
          <el-tooltip content="支持 MySQL · PostgreSQL · Oracle · 达梦 等 6 类数据库，只读账号 + 连接池隔离" placement="top">
            <i class="q-mark">？</i>
          </el-tooltip>
        </h4>
        <div class="ds-meta"><span>已接入 {{ countByType('db') }} 个数据集</span>
          <el-button link type="primary" @click="dbDlg = true">＋ 新增</el-button></div>
      </div>
      <div class="ds-card stagger" v-glow style="animation-delay:.16s">
        <span class="ds-badge file">离线导入</span>
        <h4>文件批量导入
          <el-tooltip content="支持 xlsx · csv · json（单文件 ≤ 200MB），字段类型自动推断，可追加或覆盖" placement="top">
            <i class="q-mark">？</i>
          </el-tooltip>
        </h4>
        <div class="ds-meta"><span>已接入 {{ countByType('file') }} 个数据集</span>
          <el-button link type="primary" @click="fileDlg = true">＋ 新增</el-button></div>
      </div>
    </div>

    <!-- 左：分组文件夹（支持增删改 + 拖拽落点） | 右：搜索 + 数据集列表 -->
    <div class="ds-layout">
      <aside class="ds-side">
        <div class="side-hd">分组
          <el-button link size="small" type="primary" @click="createGroup">＋ 新建</el-button>
        </div>
        <div class="grp-scroll">
          <div class="grp-item" :class="{ on: groupSel === 'all' }" @click="groupSel = 'all'">
            <span class="grp-ic">🗂</span><span class="grp-name">全部数据集</span><i class="cnt">{{ datasets.length }}</i>
          </div>
          <div class="grp-item" :class="{ on: groupSel === null, drop: dropTarget === 'null' }" @click="groupSel = null"
               @dragover.prevent="dropTarget = 'null'" @dragleave="dropTarget = null" @drop.prevent="dropToGroup(null)">
            <span class="grp-ic">📭</span><span class="grp-name">未分组</span><i class="cnt">{{ datasets.filter(d => !d.groupId).length }}</i>
          </div>
          <div v-for="g in groups" :key="g.id" class="grp-item"
               :class="{ on: groupSel === g.id, drop: dropTarget === g.id }" @click="groupSel = g.id"
               @dragover.prevent="dropTarget = g.id" @dragleave="dropTarget = null" @drop.prevent="dropToGroup(g.id)">
            <span class="grp-ic">📁</span>
            <span class="grp-name" :title="g.name">{{ g.name }}</span>
            <span class="grp-acts" @click.stop>
              <i class="ga" title="重命名" @click="renameGroup(g)">✎</i>
              <i class="ga warn" title="删除分组" @click="delGroup(g)">✕</i>
            </span>
            <i class="cnt">{{ cntOf(g.id) }}</i>
          </div>
        </div>
        <p class="side-tip">提示：拖拽数据集到分组即可移动</p>
      </aside>

      <div class="ds-main">
        <div class="ds-searchbar">
          <input v-model="kw" class="ds-search" placeholder="🔍 模糊搜索：名称 / 来源 / 字段…" />
          <span class="ds-count">{{ filteredDatasets.length }} 个数据集</span>
        </div>
        <div class="ds-listpanel">
          <div class="ds-thead">
            <span style="min-width:180px">数据集名称</span><span style="width:90px">类型</span>
            <span style="flex:1">来源</span><span style="width:64px">字段数</span>
            <span style="width:90px">状态</span><span style="width:200px">操作</span>
          </div>
          <div v-for="row in filteredDatasets" :key="row.id" class="ds-tr" draggable="true"
               @dragstart="onRowDrag(row)" @dragend="onRowDragEnd">
            <span class="td-name" :title="row.name"><i class="drag-dots">⋮⋮</i>{{ row.name }}</span>
            <span style="width:90px"><span class="ds-badge" :class="row.sourceType || 'file'">{{ typeLabel(row.sourceType) }}</span></span>
            <span class="td-src" style="flex:1" :title="row.sourceDesc || row.sourceName || ''">{{ row.sourceDesc || row.sourceName || '—' }}</span>
            <span style="width:64px">{{ (row.fields || []).length }}</span>
            <span style="width:90px" :style="{ color: statusColor(row) }" :title="statusTip(row)">● {{ statusOf(row) }}</span>
            <span style="width:200px" class="td-ops">
              <el-button link type="primary" size="small" @click="openEdit(row)">编辑</el-button>
              <el-button link type="primary" size="small" @click="openPreview(row)">预览</el-button>
              <el-button link type="primary" size="small" @click="openLineage(row)">血缘</el-button>
              <el-button link type="danger" size="small" @click="delDs(row)">删除</el-button>
            </span>
          </div>
          <div v-if="!filteredDatasets.length" class="ds-empty">没有匹配的数据集</div>
        </div>
      </div>
    </div>

    <!-- 数据集血缘 -->
    <el-dialog v-model="lineDlg" title="数据集血缘" width="680px">
      <template v-if="lineData">
        <div class="lin-sec">上游 · 数据来源</div>
        <div class="lin-up" v-if="lineData.upstream">
          <span class="ds-badge" :class="lineData.upstream.type">{{ typeLabel(lineData.upstream.type) }}</span>
          <b>{{ lineData.upstream.name }}</b>
          <span class="lin-desc">{{ lineData.upstream.desc }}</span>
          <div class="lin-query" v-if="lineData.upstream.query && Object.keys(lineData.upstream.query).length">
            抽取配置：<code>{{ JSON.stringify(lineData.upstream.query) }}</code>
          </div>
        </div>
        <div class="lin-up" v-else style="color:var(--fg-dim)">来源数据源已被删除</div>

        <div class="lin-sec">下游 · 问答组件（{{ (lineData.downstream?.qaComponents || []).length }}）</div>
        <div class="lin-down">
          <template v-if="(lineData.downstream?.qaComponents || []).length">
            <span v-for="q in lineData.downstream.qaComponents" :key="q.id" class="lin-tag">
              🧩 {{ q.name }} <i class="lin-type">{{ TYPE_CN[q.type] || q.type }}</i>
            </span>
          </template>
          <span v-else style="color:var(--fg-dim); font-size:12px">暂无组件引用</span>
        </div>

        <div class="lin-sec">下游 · 报告（{{ (lineData.downstream?.reports || []).length }}）</div>
        <div class="lin-down">
          <template v-if="(lineData.downstream?.reports || []).length">
            <div v-for="r in lineData.downstream.reports" :key="r.id" class="lin-report">
              <b>🖥 {{ r.name }}</b>
              <span class="lin-status">{{ r.status === 'published' ? '已发布' : '草稿' }}</span>
              <span class="lin-desc">引用组件：{{ r.components.join('、') }}</span>
            </div>
          </template>
          <span v-else style="color:var(--fg-dim); font-size:12px">尚未用于任何报告</span>
        </div>
      </template>
      <template #footer>
        <el-button @click="lineDlg = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- 数据预览 -->
    <el-dialog v-model="previewDlg" :title="`数据预览 · ${previewRow?.name || ''}`" width="720px">
      <p style="color:var(--fg-dim); font-size:12px; margin-bottom:10px">
        {{ previewLoading ? '正在取数…' : previewInfo }}
      </p>
      <el-table :data="previewRows" size="small" max-height="420" v-loading="previewLoading">
        <el-table-column v-for="c in previewCols" :key="c" :prop="c" :label="c" min-width="110" show-overflow-tooltip />
      </el-table>
      <template #footer>
        <el-button @click="previewDlg = false">关闭</el-button>
      </template>
    </el-dialog>

    <!-- ============ 弹窗一：API 接口 ============ -->
    <el-dialog v-model="apiDlg" :title="editing ? '编辑 API 数据源' : '新增 API 数据源'" width="560px" :close-on-click-modal="false" @closed="closeEdit">
      <div class="mrow" v-if="editing"><label>数据集名称</label><el-input v-model="editDatasetName" /></div>
      <div class="mrow"><label>名称</label><el-input v-model="apiForm.name" placeholder="如：气象站实时数据 API" /></div>
      <div class="mgrid">
        <div class="mg"><label>请求方式</label><el-select v-model="apiForm.method" style="width:100%">
          <el-option label="GET" value="GET" /><el-option label="POST" value="POST" /><el-option label="PUT" value="PUT" /></el-select></div>
        <div class="mg"><label>返回格式</label><el-select v-model="apiForm.fmt" style="width:100%">
          <el-option label="JSON" value="JSON" /><el-option label="XML" value="XML" /><el-option label="CSV" value="CSV" /></el-select></div>
      </div>
      <div class="mrow"><label>接口地址</label><el-input v-model="apiForm.url" placeholder="https://api.xxx.com/v1/visitor/flow" /></div>
      <div class="mrow"><label>鉴权方式</label>
        <el-select v-model="apiForm.auth" style="flex:1" @change="apiForm.auth === '无鉴权' ? '' : null">
          <el-option label="无鉴权" value="无鉴权" /><el-option label="请求头 Token" value="请求头 Token" />
          <el-option label="Query 参数 Token" value="Query 参数 Token" /><el-option label="OAuth 2.0 客户端模式" value="OAuth 2.0 客户端模式" /></el-select></div>
      <div class="mrow" v-if="apiForm.auth !== '无鉴权'"><label>Token/Key</label><el-input v-model="apiForm.token" type="password" show-password /></div>
      <div class="mrow"><label>自定义请求头</label><el-input v-model="apiForm.headers" type="textarea" :rows="2" placeholder='JSON 格式，如 {"X-Region":"beijing"}' /></div>
      <div class="mrow"><label>数据路径</label><el-input v-model="apiForm.path" placeholder="JSONPath，数组所在节点，如 data.list" />
        <span class="mhint-inline">数组节点</span></div>
      <div class="mrow"><label>超时 / 重试</label><el-input v-model="apiForm.timeout" placeholder="5s / 3 次" /></div>
      <div class="mrow">
        <el-button :loading="apiTesting" @click="testApi">测试连接</el-button>
        <div class="test-res" :class="apiTest.ok ? 'ok' : 'wait'" v-if="apiTest.text" v-html="apiTest.text" />
      </div>
      <template #footer>
        <el-button @click="apiDlg = false">取消</el-button>
        <el-button type="primary" @click="saveApi">保存</el-button>
      </template>
    </el-dialog>

    <!-- ============ 弹窗二：直连数据库 ============ -->
    <el-dialog v-model="dbDlg" :title="editing ? '编辑数据库连接' : '新增数据库连接'" width="560px" :close-on-click-modal="false" @closed="closeEdit">
      <div class="mrow" v-if="editing"><label>数据集名称</label><el-input v-model="editDatasetName" /></div>
      <div class="mrow"><label>名称</label><el-input v-model="dbForm.name" placeholder="如：票务系统只读库" /></div>
      <div class="mrow"><label>数据库类型</label>
        <el-select v-model="dbForm.dbType" style="flex:1" @change="onDbTypeChange">
          <el-option v-for="t in DB_TYPES" :key="t.name" :label="t.label" :value="t.name" /></el-select></div>
      <div class="mgrid">
        <div class="mg"><label>主机</label><el-input v-model="dbForm.host" placeholder="192.168.1.100" /></div>
        <div class="mg"><label>端口</label><el-input v-model="dbForm.port" /></div>
      </div>
      <div class="mgrid">
        <div class="mg"><label>数据库</label><el-input v-model="dbForm.schema" placeholder="ticket_db" /></div>
        <div class="mg"><label>用户名</label><el-input v-model="dbForm.user" placeholder="建议使用只读账号" /></div>
      </div>
      <div class="mrow"><label>密码</label><el-input v-model="dbForm.pwd" type="password" show-password placeholder="••••••••" /></div>
      <div class="mrow"><label>附加参数</label><el-input v-model="dbForm.extra" /></div>
      <div class="mrow"><label>连接池大小</label>
        <el-select v-model="dbForm.pool" style="flex:1">
          <el-option v-for="p in [5, 10, 20, 50]" :key="p" :label="String(p)" :value="p" /></el-select></div>
      <div class="mrow">
        <el-button :loading="dbTesting" @click="testDb">测试连接</el-button>
        <div class="test-res" :class="dbTest.ok ? 'ok' : 'wait'" v-if="dbTest.text" v-html="dbTest.text" />
      </div>
      <template #footer>
        <el-button @click="dbDlg = false">取消</el-button>
        <el-button type="primary" @click="saveDb">保存</el-button>
      </template>
    </el-dialog>

    <!-- ============ 弹窗三：离线导入 ============ -->
    <input ref="fileInput" type="file" accept=".csv,.xlsx,.json" style="display:none" @change="onFileChosen" />
    <el-dialog v-model="fileDlg" :title="editing ? '编辑导入数据源' : '离线导入数据'" width="620px" :close-on-click-modal="false" @closed="closeEdit">
      <div class="mrow"><label>数据集名称</label><el-input v-model="fileForm.name" placeholder="导入后的数据集名称，如：12月票务明细" /></div>
      <div class="mrow"><label>选择文件</label>
        <el-input v-model="fileForm.path" readonly placeholder="点击右侧按钮选择本地文件（.xlsx / .csv / .json，单文件 ≤ 200MB）" style="flex:1" />
        <el-button style="margin-left:8px" :loading="fileParsing" @click="pickFile">{{ fileForm.path ? '重新选择' : '选择文件' }}</el-button></div>
      <div class="mgrid">
        <div class="mg"><label>文件编码</label><el-select v-model="fileForm.enc" style="width:100%" @change="reparse">
          <el-option label="UTF-8" value="UTF-8" /><el-option label="GBK" value="GBK" /></el-select></div>
        <div class="mg"><label>首行为表头</label><el-select v-model="fileForm.head" style="width:100%" @change="reparse">
          <el-option label="是" value="1" /><el-option label="否" value="0" /></el-select></div>
      </div>
      <div class="mgrid" v-if="!editing">
        <div class="mg"><label>导入模式</label><el-select v-model="fileForm.mode" style="width:100%">
          <el-option label="新建数据集" value="新建数据集" /><el-option label="追加到现有数据集" value="追加到现有数据集" />
          <el-option label="覆盖现有数据集" value="覆盖现有数据集" /></el-select></div>
        <div class="mg"><label>主键去重</label><el-select v-model="fileForm.dedup" style="width:100%">
          <el-option label="不去重" value="" /><el-option label="按第一列去重" value="按第一列" /></el-select></div>
      </div>
      <div class="mrow" v-if="!editing && fileForm.mode !== '新建数据集'">
        <label>目标数据集</label>
        <el-select v-model="fileForm.targetId" style="flex:1" placeholder="选择要追加/覆盖的数据集（仅文件导入类）">
          <el-option v-for="d in fileDatasets" :key="d.id" :label="d.name" :value="d.id" /></el-select>
      </div>
      <!-- 真实解析预览（后端解析返回） -->
      <div v-if="fileParsing" class="file-preview"><p class="mhint-block" style="margin-left:0">⏳ 正在上传并解析文件…</p></div>
      <div v-else-if="staged" class="file-preview">
        <div class="mgroup">解析预览（真实解析结果）</div>
        <table class="prev-table">
          <tr><th>字段名</th><th>推断类型</th></tr>
          <tr v-for="f in staged.fields" :key="f.name"><td>{{ f.name }}</td><td>{{ f.type }}</td></tr>
        </table>
        <table class="prev-table" style="margin-top:8px">
          <tr><th v-for="h in staged.fields.map((f: any) => f.name)" :key="h">{{ h }}</th></tr>
          <tr v-for="(r, i) in staged.sample" :key="i"><td v-for="h in staged.fields.map((f: any) => f.name)" :key="h">{{ r[h] }}</td></tr>
        </table>
        <p class="mhint-block" style="margin-left:0">解析成功：{{ staged.rowCount }} 行 × {{ staged.fields.length }} 字段 · 耗时 {{ (staged.elapsedMs / 1000).toFixed(1) }}s · 文件 {{ (staged.sizeBytes / 1024 / 1024).toFixed(1) }} MB</p>
      </div>
      <p class="mhint-block" v-if="importing" style="margin-left:0">⏳ 正在写入数据库…</p>
      <template #footer>
        <el-button @click="fileDlg = false">取消</el-button>
        <el-button type="primary" :disabled="!canCommit" :loading="importing" @click="startImport">{{ editing ? '保存' : '开始导入' }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { api } from '../api'

const DB_TYPES = [
  { name: 'MySQL', label: 'MySQL / MariaDB', port: '3306' },
  { name: 'PostgreSQL', label: 'PostgreSQL', port: '5432' },
  { name: 'Oracle', label: 'Oracle', port: '1521' },
  { name: 'SQLServer', label: 'SQL Server', port: '1433' },
  { name: 'DM', label: '达梦 DM8', port: '5236' },
  { name: 'ClickHouse', label: 'ClickHouse', port: '8123' }
]

const sources = ref<any[]>([])
const datasets = ref<any[]>([])
const apiDlg = ref(false)
const dbDlg = ref(false)
const fileDlg = ref(false)
/* 编辑态：非空表示正在编辑既有数据源（弹框复用新增弹框，按类型回填） */
const editing = ref<{ sourceId: number; datasetId: number } | null>(null)
const editDatasetName = ref('')

const apiForm = ref({ name: '', method: 'GET', fmt: 'JSON', url: '', auth: '请求头 Token', token: '', headers: '', path: 'data.list', timeout: '5s / 3 次' })
const dbForm = ref({ name: '', dbType: 'MySQL', host: '', port: '3306', schema: '', user: '', pwd: '', extra: 'useSSL=true&characterEncoding=utf8&connectTimeout=5000', pool: 10 })
const fileForm = ref({ name: '', path: '', enc: 'UTF-8', head: '1', mode: '新建数据集', dedup: '', targetId: null as number | null })
const fileInput = ref<HTMLInputElement | null>(null)
const pickedFile = ref<File | null>(null)
const staged = ref<any>(null)          // 后端解析结果（真实）
const fileParsing = ref(false)
const importing = ref(false)
const apiTesting = ref(false)
const dbTesting = ref(false)
const apiTest = ref({ ok: false, text: '' })
const dbTest = ref({ ok: false, text: '' })

/* 状态列真实取数状态（executor 每次取数后落库） */
function statusOf(row: any) {
  if (row.lastFetchOk === true) return '正常'
  if (row.lastFetchOk === false) return '异常'
  return '未取数'
}
function statusColor(row: any) {
  if (row.lastFetchOk === true) return '#6fd88f'
  if (row.lastFetchOk === false) return '#ff7b7b'
  return 'var(--fg-faint)'
}
function statusTip(row: any) {
  if (row.lastFetchOk == null) return '尚未执行过取数（预览或渲染后会更新）'
  return `${row.lastFetchAt} · ${row.lastFetchMsg || ''}`
}

function typeLabel(t?: string) {
  return ({ api: 'API', db: '数据库', file: '导入' } as any)[t || 'file'] || '导入'
}

/* 类型卡片上的真实统计：该类型当前已接入的数据集数 */
function countByType(t: string) {
  return datasets.value.filter(d => (d.sourceType || 'file') === t).length
}

async function load() {
  sources.value = await api.get('/api/datasource/sources')
  datasets.value = await api.get('/api/datasource/datasets')
  groups.value = await api.get('/api/datasource/groups')
}

/* ---- 分组（左栏文件夹）+ 模糊搜索 + 拖拽移动 ---- */
const groups = ref<any[]>([])
const groupSel = ref<'all' | number | null>('all')
const kw = ref('')
const dropTarget = ref<any>(null)
let draggingDs: any = null

function cntOf(gid: number) { return datasets.value.filter(d => d.groupId === gid).length }

/* 子序列模糊匹配：查询字符按顺序命中即算匹配（如 "客流门" 命中 "各门区客流"） */
function fuzzyMatch(hay: string, needle: string): boolean {
  if (!needle) return true
  const h = hay.toLowerCase()
  const n = Array.from(needle.toLowerCase())
  let i = 0
  for (const ch of h) { if (ch === n[i]) i++ }
  return i >= n.length
}

const filteredDatasets = computed(() => {
  let list = datasets.value
  if (groupSel.value !== 'all') list = list.filter(d => d.groupId === groupSel.value)
  const q = kw.value.trim()
  if (q) list = list.filter(d => fuzzyMatch(
    `${d.name} ${d.sourceName || ''} ${d.sourceDesc || ''} ${(d.fields || []).map((f: any) => f.name).join(' ')}`, q))
  return list
})

function onRowDrag(row: any) { draggingDs = row }
function onRowDragEnd() { draggingDs = null; dropTarget.value = null }

async function dropToGroup(gid: number | null) {
  dropTarget.value = null
  const row = draggingDs
  draggingDs = null
  if (!row || row.groupId === gid) return
  await api.put(`/api/datasource/datasets/${row.id}`, { groupId: gid })
  const target = gid === null ? '未分组' : (groups.value.find(g => g.id === gid)?.name || '分组')
  ElMessage.success(`「${row.name}」已移动到「${target}」`)
  await load()
}

async function createGroup() {
  try {
    const { value } = await ElMessageBox.prompt('分组名称', '新建分组')
    if (!value?.trim()) return
    await api.post('/api/datasource/groups', { name: value.trim() })
    await load()
  } catch { /* 取消 */ }
}

async function renameGroup(g: any) {
  try {
    const { value } = await ElMessageBox.prompt('分组名称', '重命名分组', { inputValue: g.name })
    if (!value?.trim()) return
    await api.put(`/api/datasource/groups/${g.id}`, { name: value.trim() })
    await load()
  } catch { /* 取消 */ }
}

async function delGroup(g: any) {
  try {
    await ElMessageBox.confirm(
      `删除分组「${g.name}」？组内 ${cntOf(g.id)} 个数据集将移到「未分组」。`, '删除分组', { type: 'warning' })
  } catch { return }
  await api.del(`/api/datasource/groups/${g.id}`)
  if (groupSel.value === g.id) groupSel.value = 'all'
  ElMessage.success('分组已删除')
  await load()
}

/* ---- 数据集：按类型分发编辑弹框 / 预览 / 血缘 / 删除 ---- */
const lineDlg = ref(false)
const lineData = ref<any>(null)
const previewDlg = ref(false)
const previewRow = ref<any>(null)
const previewRows = ref<any[]>([])
const previewCols = ref<string[]>([])
const previewLoading = ref(false)
const previewInfo = ref('')

const TYPE_CN: Record<string, string> = { metric: '指标卡', bar: '柱状图', line: '折线图', pie: '饼图', table: '表格', gauge: '仪表盘', rank: '排行', aitext: 'AI 文本' }

/* 编辑 = 与新增同一个弹框（三种类型各自走各自的），回填原连接配置 */
function openEdit(row: any) {
  const cfg = row.sourceConfig || {}
  const qy = row.query || {}
  editing.value = { sourceId: row.sourceId, datasetId: row.id }
  editDatasetName.value = row.name
  if (row.sourceType === 'api') {
    // seed 的公开 API 把 url/dataPath 放在 dataset.query，自建数据源放在 source.config——两处都兼容
    apiForm.value = { name: row.sourceName || row.name, method: cfg.method || 'GET', fmt: cfg.fmt || 'JSON',
                      url: cfg.url || qy.url || '', auth: cfg.auth || (cfg.token ? '请求头 Token' : '无鉴权'),
                      token: cfg.token || '', headers: cfg.headers ? JSON.stringify(cfg.headers) : '',
                      path: cfg.path || qy.dataPath || 'data.list', timeout: cfg.timeout || '5s / 3 次' }
    apiTest.value = { ok: false, text: '' }
    apiDlg.value = true
  } else if (row.sourceType === 'db') {
    dbForm.value = { name: row.sourceName || row.name, dbType: cfg.dbType || 'MySQL', host: cfg.host || '',
                     port: cfg.port || '3306', schema: cfg.schema || (qy.sql ? String(qy.sql).match(/FROM\s+"?([\w.]+)"?/i)?.[1] || '' : ''),
                     user: cfg.user || '', pwd: cfg.pwd || '',
                     extra: cfg.extra || 'useSSL=true&characterEncoding=utf8&connectTimeout=5000', pool: cfg.pool || 10 }
    dbTest.value = { ok: false, text: '' }
    dbDlg.value = true
  } else {
    const cfgPath = cfg.path || (cfg.desc ? String(cfg.desc).split(' · ')[0] : '')
    fileForm.value = { name: row.name, path: cfgPath || '（原始文件未记录，可重新选择）', enc: cfg.enc || 'UTF-8',
                       head: cfg.head || '1', mode: '新建数据集', dedup: '', targetId: null }
    pickedFile.value = null
    staged.value = null
    fileDlg.value = true
  }
}

async function openLineage(row: any) {
  lineData.value = null
  lineDlg.value = true
  lineData.value = await api.get(`/api/datasource/datasets/${row.id}/lineage`)
}

/* 弹框关闭时清编辑态，避免影响新增 */
function closeEdit() {
  editing.value = null
  fileParsing.value = false
  importing.value = false
  apiTest.value = { ok: false, text: '' }
  dbTest.value = { ok: false, text: '' }
  resetFileForm()
}

async function openPreview(row: any) {
  previewRow.value = row
  previewDlg.value = true
  previewLoading.value = true
  previewRows.value = []
  previewCols.value = (row.fields || []).map((f: any) => f.name)
  try {
    const r = await api.post('/api/datasource/data/fetch', { datasetId: row.id })
    const rows: any[] = r.rows || []
    const dynamic = [...new Set(rows.flatMap((x: any) => Object.keys(x)))]
    previewCols.value = previewCols.value.length ? previewCols.value : dynamic
    previewRows.value = rows.slice(0, 20)
    previewInfo.value = `字段 ${previewCols.value.length} 个 · 共 ${rows.length} 行 · 展示前 ${previewRows.value.length} 行`
  } catch (e: any) {
    previewInfo.value = `取数失败：${e?.message || '请检查数据源配置'}`
  } finally {
    previewLoading.value = false
  }
}

async function delDs(row: any) {
  try {
    await ElMessageBox.confirm(
      `确定删除数据集「${row.name}」吗？引用它的问答组件将一并删除。`, '删除数据集', { type: 'warning' })
  } catch { return }
  const r = await api.del(`/api/datasource/datasets/${row.id}`)
  ElMessage.success(`已删除${r?.removedComponents ? `（同时删除 ${r.removedComponents} 个关联组件）` : ''}`)
  await load()
}

function onDbTypeChange(t: string) {
  const hit = DB_TYPES.find(x => x.name === t)
  if (hit) dbForm.value.port = hit.port
}

/* ---- API 数据源：真实请求测试（与取数连接器同一链路） ---- */
async function testApi() {
  if (!apiForm.value.url.trim()) return ElMessage.warning('请先填写接口地址')
  apiTesting.value = true
  apiTest.value = { ok: false, text: '⏳ 正在真实请求接口…' }
  try {
    const r = await api.post('/api/datasource/test/api', {
      method: apiForm.value.method, fmt: apiForm.value.fmt, url: apiForm.value.url.trim(),
      auth: apiForm.value.auth, token: apiForm.value.token, headers: apiForm.value.headers, path: apiForm.value.path })
    if (!r.ok) apiTest.value = { ok: false, text: `✗ 请求失败：${r.error}` }
    else if (r.warn) apiTest.value = { ok: false, text: `⚠ HTTP ${r.status} · ${r.elapsedMs}ms，${r.warn}` }
    else apiTest.value = { ok: true, text: `✓ HTTP ${r.status} · ${r.elapsedMs}ms · 命中 <b>${r.recordCount}</b> 条记录 · ${r.fieldCount} 个字段` +
      (r.sampleFields?.length ? `<br>字段：${r.sampleFields.join('、')}` : '') }
  } catch (e: any) {
    apiTest.value = { ok: false, text: `✗ ${e?.message || '请求异常'}` }
  }
  apiTesting.value = false
}

async function saveApi() {
  if (!apiForm.value.name.trim() || !apiForm.value.url.trim()) return ElMessage.warning('名称与接口地址为必填')
  const payload = { name: apiForm.value.name.trim(), type: 'api',
                    config: { ...apiForm.value, desc: `${apiForm.value.method} ${apiForm.value.url.trim()}` } }
  if (editing.value) {
    await api.put(`/api/datasource/sources/${editing.value.sourceId}`, payload)
    await api.put(`/api/datasource/datasets/${editing.value.datasetId}`, { name: editDatasetName.value.trim() })
    ElMessage.success('API 数据源已更新')
  } else {
    await api.post('/api/datasource/sources', payload)
    ElMessage.success('API 数据源已创建')
  }
  apiDlg.value = false
  editing.value = null
  apiForm.value = { name: '', method: 'GET', fmt: 'JSON', url: '', auth: '请求头 Token', token: '', headers: '', path: 'data.list', timeout: '5s / 3 次' }
  apiTest.value = { ok: false, text: '' }
  await load()
}

/* ---- 数据库连接：真实建立连接并执行 SELECT 1 ---- */
async function testDb() {
  if (!dbForm.value.host.trim() || !dbForm.value.schema.trim()) return ElMessage.warning('请填写主机与数据库名')
  dbTesting.value = true
  dbTest.value = { ok: false, text: '⏳ 正在真实建立连接…' }
  try {
    const r = await api.post('/api/datasource/test/db', {
      dbType: dbForm.value.dbType, host: dbForm.value.host.trim(), port: dbForm.value.port,
      schema: dbForm.value.schema.trim(), user: dbForm.value.user, pwd: dbForm.value.pwd, extra: dbForm.value.extra })
    if (!r.ok) dbTest.value = { ok: false, text: `✗ 连接失败：${r.error}` }
    else dbTest.value = { ok: true, text: `✓ 连接成功 · ${dbForm.value.dbType} · ${r.elapsedMs}ms` + (r.tables != null ? ` · 可见 ${r.tables} 张表` : '') }
  } catch (e: any) {
    dbTest.value = { ok: false, text: `✗ ${e?.message || '连接异常'}` }
  }
  dbTesting.value = false
}

async function saveDb() {
  if (!dbForm.value.name.trim() || !dbForm.value.host.trim() || !dbForm.value.schema.trim())
    return ElMessage.warning('名称、主机、数据库为必填')
  const payload = { name: dbForm.value.name.trim(), type: 'db',
                    config: { ...dbForm.value, desc: `${dbForm.value.dbType} ${dbForm.value.host.trim()}:${dbForm.value.port}/${dbForm.value.schema.trim()}` } }
  if (editing.value) {
    await api.put(`/api/datasource/sources/${editing.value.sourceId}`, payload)
    await api.put(`/api/datasource/datasets/${editing.value.datasetId}`, { name: editDatasetName.value.trim() })
    ElMessage.success('数据库连接已更新')
  } else {
    await api.post('/api/datasource/sources', payload)
    ElMessage.success('数据库连接已创建')
  }
  dbDlg.value = false
  editing.value = null
  dbForm.value = { name: '', dbType: 'MySQL', host: '', port: '3306', schema: '', user: '', pwd: '', extra: 'useSSL=true&characterEncoding=utf8&connectTimeout=5000', pool: 10 }
  dbTest.value = { ok: false, text: '' }
  await load()
}

/* ---- 离线导入：真实文件选择 + 上传解析 + 入库 ---- */
const fileDatasets = computed(() => datasets.value.filter((d: any) => d.sourceType === 'file'))
const canCommit = computed(() => {
  if (importing.value) return false
  if (editing.value) return true  // 编辑态允许只改名
  if (!staged.value) return false
  if (fileForm.value.mode !== '新建数据集' && !fileForm.value.targetId) return false
  return true
})

function pickFile() { fileInput.value?.click() }

async function parsePicked() {
  if (!pickedFile.value) return
  fileParsing.value = true
  staged.value = null
  try {
    const fd = new FormData()
    fd.append('file', pickedFile.value)
    staged.value = await api.upload(
      `/api/datasource/import/parse?enc=${encodeURIComponent(fileForm.value.enc)}&head=${fileForm.value.head}`, fd)
    if (!staged.value?.stagedId) throw new Error('解析失败')
  } catch (e: any) {
    staged.value = null
    pickedFile.value = null
    fileForm.value.path = ''
    ElMessage.error(e?.message || '文件解析失败')
  }
  fileParsing.value = false
}

async function onFileChosen(e: Event) {
  const input = e.target as HTMLInputElement
  const f = input.files?.[0]
  input.value = ''  // 允许重复选择同一文件
  if (!f) return
  if (f.size > 200 * 1024 * 1024) return ElMessage.warning('单文件不能超过 200MB')
  pickedFile.value = f
  fileForm.value.path = `${f.name}（${(f.size / 1024 / 1024).toFixed(1)} MB）`
  if (!fileForm.value.name.trim()) fileForm.value.name = f.name.replace(/\.[^.]+$/, '')
  await parsePicked()
}

/* 编码/表头变化后自动重新解析（保持预览真实一致） */
async function reparse() { if (pickedFile.value) await parsePicked() }

async function startImport() {
  if (!fileForm.value.name.trim()) return ElMessage.warning('请填写数据集名称')
  importing.value = true
  try {
    if (editing.value) {
      // 编辑态：只更新名称/配置；若重新选了文件则覆盖导入到原数据集
      await api.put(`/api/datasource/sources/${editing.value.sourceId}`, {
        name: fileForm.value.name.trim(),
        config: { path: staged.value?.fileName || fileForm.value.path, enc: fileForm.value.enc,
                  head: fileForm.value.head, desc: staged.value ? `${staged.value.fileName} · ${staged.value.rowCount} 行（真实导入）` : fileForm.value.path }
      })
      let msg = '导入数据源已更新'
      if (staged.value) {
        const r = await api.post('/api/datasource/import/commit', {
          stagedId: staged.value.stagedId, mode: '覆盖现有数据集', targetId: editing.value.datasetId,
          dedup: fileForm.value.dedup, enc: fileForm.value.enc, head: fileForm.value.head })
        msg = `已覆盖导入 ${r.rows} 行（${(r.elapsedMs / 1000).toFixed(1)}s）`
        await api.put(`/api/datasource/datasets/${editing.value.datasetId}`, { name: fileForm.value.name.trim() })
      } else {
        await api.put(`/api/datasource/datasets/${editing.value.datasetId}`, { name: fileForm.value.name.trim() })
      }
      ElMessage.success(msg)
    } else {
      const r = await api.post('/api/datasource/import/commit', {
        stagedId: staged.value.stagedId, name: fileForm.value.name.trim(), mode: fileForm.value.mode,
        targetId: fileForm.value.targetId, dedup: fileForm.value.dedup,
        enc: fileForm.value.enc, head: fileForm.value.head })
      ElMessage.success(`导入完成：${r.rows} 行入库（${(r.elapsedMs / 1000).toFixed(1)}s）`)
    }
    fileDlg.value = false
    resetFileForm()
    await load()
  } catch (e: any) {
    ElMessage.error(e?.message || '导入失败')
  }
  importing.value = false
}

function resetFileForm() {
  fileForm.value = { name: '', path: '', enc: 'UTF-8', head: '1', mode: '新建数据集', dedup: '', targetId: null }
  pickedFile.value = null
  staged.value = null
}

onMounted(async () => {
  // 测试/演示辅助：?dlg=api|db|file 直开对应弹窗（file 同时模拟选好文件）；?preview=数据集id 直开数据预览
  // ?edit=数据集id 直开按类型的编辑弹框；?lineage=数据集id 直开血缘弹框
  const q = new URLSearchParams(location.search)
  const dlg = q.get('dlg')
  if (dlg === 'api') apiDlg.value = true
  if (dlg === 'db') dbDlg.value = true
  if (dlg === 'file') fileDlg.value = true
  await load()
  const pid = Number(q.get('preview'))
  if (pid) { const row: any = datasets.value.find((x: any) => x.id === pid); if (row) openPreview(row) }
  const eid = Number(q.get('edit'))
  if (eid) { const row: any = datasets.value.find((x: any) => x.id === eid); if (row) openEdit(row) }
  const lid = Number(q.get('lineage'))
  if (lid) { const row: any = datasets.value.find((x: any) => x.id === lid); if (row) openLineage(row) }
  const qkw = q.get('kw')
  if (qkw) kw.value = qkw
})
</script>

<style scoped>
.ds-cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
.ds-card { background: var(--bg-panel); border: 1px solid var(--bg-hover); border-radius: 10px; padding: 14px 16px; }
.ds-card h4 { margin: 8px 0 6px; color: var(--fg); font-size: 14.5px; display: flex; align-items: center; gap: 6px; }
.q-mark { width: 15px; height: 15px; border-radius: 50%; background: var(--bg-hover); color: var(--fg-dim); font-size: 10.5px; font-style: normal; display: inline-flex; align-items: center; justify-content: center; cursor: help; transition: color .15s, background .15s; }
.q-mark:hover { color: var(--accent); background: var(--bg-inset); }
.ds-meta { display: flex; align-items: center; gap: 12px; font-size: 11.5px; color: #6fd88f; }
.ds-badge { display: inline-block; padding: 1px 8px; border-radius: 4px; font-size: 11px; }
.ds-badge.api { background: rgba(106,166,255,.15); color: var(--accent); }
.ds-badge.db { background: rgba(111,216,143,.15); color: #6fd88f; }
.ds-badge.file { background: rgba(240,180,80,.15); color: #f0b450; }
.mrow { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; }
.mrow > label { width: 92px; text-align: right; color: var(--fg-dim); font-size: 12.5px; flex-shrink: 0; }
.mgrid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-bottom: 10px; }
.mg { display: flex; align-items: center; gap: 8px; }
.mg > label { width: 74px; text-align: right; color: var(--fg-dim); font-size: 12.5px; flex-shrink: 0; }
.mhint-inline { color: var(--fg-dim); font-size: 11.5px; white-space: nowrap; }
.mhint-block { color: var(--fg-dim); font-size: 11.5px; line-height: 1.6; margin: 4px 0 8px 102px; }
.mgroup { color: var(--fg-soft); font-size: 12.5px; font-weight: 600; margin: 8px 0; }
.test-res { font-size: 11.5px; line-height: 1.6; margin-left: 12px; color: #e0b060; }
.test-res.ok { color: #6fd88f; }
.file-preview { border: 1px dashed var(--bg-hover); border-radius: 8px; padding: 10px 12px; margin-top: 6px; }
.prev-table { width: 100%; border-collapse: collapse; font-size: 12px; color: var(--fg-soft); }
.prev-table th, .prev-table td { border: 1px solid var(--bg-hover); padding: 4px 8px; text-align: left; }
.prev-table th { color: var(--fg-dim); font-weight: 500; }
/* 血缘 */
.lin-sec { color: var(--fg); font-size: 12.5px; font-weight: 600; margin: 14px 0 8px; }
.lin-sec:first-child { margin-top: 0; }
.lin-up { background: var(--bg-inset); border: 1px solid var(--border); border-radius: 8px; padding: 10px 14px; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.lin-desc { color: var(--fg-dim); font-size: 12px; }
.lin-query { width: 100%; color: var(--fg-dim); font-size: 11.5px; }
.lin-query code { background: var(--bg-hover); padding: 1px 6px; border-radius: 4px; color: var(--fg-soft); }
.lin-down { display: flex; flex-wrap: wrap; gap: 8px; }
.lin-tag { background: var(--bg-inset); border: 1px solid var(--border); border-radius: 6px; padding: 4px 10px; font-size: 12px; color: var(--fg-soft); }
.lin-type { color: var(--fg-dim); font-style: normal; font-size: 11px; margin-left: 4px; }
.lin-report { background: var(--bg-inset); border: 1px solid var(--border); border-radius: 6px; padding: 6px 12px; font-size: 12px; color: var(--fg-soft); display: flex; align-items: center; gap: 10px; width: 100%; }
.lin-status { color: var(--fg-dim); font-size: 11px; }
/* 左分组 + 右列表布局 */
.ds-layout { display: flex; gap: 14px; margin-top: 16px; align-items: stretch; }
.ds-side { width: 218px; flex-shrink: 0; background: var(--bg-panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px;
           height: calc(100vh - 250px); min-height: 400px; display: flex; flex-direction: column; }
.side-hd { display: flex; align-items: center; justify-content: space-between; color: var(--fg); font-size: 12.5px; font-weight: 600; margin-bottom: 8px; padding: 0 4px; flex-shrink: 0; }
.grp-scroll { flex: 1; overflow-y: auto; min-height: 0; }
.grp-item { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 8px; cursor: pointer; color: var(--fg-soft); font-size: 12.5px; margin-bottom: 2px; border: 1px dashed transparent; transition: background .15s, border-color .15s; }
.grp-item:hover { background: var(--bg-hover); }
.grp-item.on { background: color-mix(in srgb, var(--accent) 14%, transparent); color: var(--accent); font-weight: 600; }
.grp-item.drop { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 10%, transparent); }
.grp-ic { font-size: 13px; flex-shrink: 0; }
.grp-name { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.grp-acts { display: none; gap: 4px; flex-shrink: 0; }
.grp-item:hover .grp-acts { display: inline-flex; }
.grp-item:hover .cnt { display: none; }
.ga { font-style: normal; font-size: 11px; color: var(--fg-dim); padding: 2px 4px; border-radius: 4px; cursor: pointer; }
.ga:hover { color: var(--accent); background: var(--bg-inset); }
.ga.warn:hover { color: #ff6b6b; }
.cnt { font-style: normal; font-size: 11px; color: var(--fg-faint); background: var(--bg-inset); border-radius: 8px; padding: 1px 7px; flex-shrink: 0; }
.side-tip { color: var(--fg-faint); font-size: 11px; line-height: 1.6; margin: 10px 4px 0; padding-top: 8px; border-top: 1px solid var(--bg-hover); flex-shrink: 0; }
.ds-main { flex: 1; min-width: 0; }
.ds-searchbar { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; }
.ds-search { flex: 1; background: var(--bg-panel); border: 1px solid var(--border); color: var(--fg); border-radius: 8px; padding: 8px 12px; font-size: 12.5px; transition: border-color .15s, box-shadow .15s; }
.ds-search:focus { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 15%, transparent); }
.ds-count { color: var(--fg-dim); font-size: 12px; white-space: nowrap; }
.ds-listpanel { background: var(--bg-panel); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; }
.ds-thead { display: flex; align-items: center; gap: 10px; padding: 10px 14px; color: var(--fg-dim); font-size: 12px; border-bottom: 1px solid var(--border); background: var(--bg-inset); }
.ds-tr { display: flex; align-items: center; gap: 10px; padding: 10px 14px; color: var(--fg-soft); font-size: 12.5px; border-bottom: 1px solid var(--bg-hover); cursor: grab; transition: background .15s; }
.ds-tr:last-child { border-bottom: none; }
.ds-tr:hover { background: var(--bg-hover); }
.ds-tr:active { cursor: grabbing; }
.td-name { min-width: 180px; display: flex; align-items: center; gap: 6px; color: var(--fg); font-weight: 500; }
.drag-dots { font-style: normal; color: var(--fg-faint); font-size: 12px; letter-spacing: -2px; }
.td-src { color: var(--fg-dim); font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.td-ops { text-align: right; white-space: nowrap; }
.ds-empty { padding: 30px; text-align: center; color: var(--fg-faint); font-size: 12.5px; }
</style>
