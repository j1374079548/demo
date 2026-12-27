import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import 'element-plus/theme-chalk/dark/css-vars.css'
import App from './App.vue'
import router from './router'
import './style.css'

// 主题切换：data-theme 控制整套色板，深色主题挂 .dark 走 Element Plus 暗色变量
const DARK_THEMES = ['blue']
const qTheme = new URLSearchParams(location.search).get('theme')
if (qTheme) {
  localStorage.setItem('sr-theme', qTheme)
  const u = new URL(location.href); u.searchParams.delete('theme')  // 只删 theme，保留 _t 等其他参数
  history.replaceState(null, '', u.toString())
}
const curTheme = localStorage.getItem('sr-theme') || 'blue'
document.documentElement.dataset.theme = curTheme
document.documentElement.classList.toggle('dark', DARK_THEMES.includes(curTheme))
// 测试钩子：?noanim=1 关闭全部动画/过渡（无头截图验证最终态用）
if (new URLSearchParams(location.search).has('noanim')) document.documentElement.classList.add('noanim')

// 发布链接带 token（架构：公开链接带 token）；?_t=xxx 自动写入登录态
const urlToken = new URLSearchParams(location.search).get('_t')
if (urlToken) {
  localStorage.setItem('token', urlToken)
  history.replaceState(null, '', location.pathname)
}

createApp(App)
  .use(createPinia()).use(router).use(ElementPlus)
  // 卡片追光：指针附近的边线高亮，移开后渐隐
  .directive('glow', {
    mounted(el: HTMLElement) {
      el.classList.add('glow-card')
      el.addEventListener('mousemove', (e: MouseEvent) => {
        const r = el.getBoundingClientRect()
        el.style.setProperty('--mx', `${e.clientX - r.left}px`)
        el.style.setProperty('--my', `${e.clientY - r.top}px`)
      })
    },
  })
  // 磁吸按钮：靠近时向光标靠拢，按下微缩，松手弹性回弹
  .directive('magnet', {
    mounted(el: HTMLElement) {
      el.style.transition = 'transform .22s cubic-bezier(.34, 1.8, .5, 1)'
      el.addEventListener('mousemove', (e: MouseEvent) => {
        const r = el.getBoundingClientRect()
        const dx = e.clientX - (r.left + r.width / 2)
        const dy = e.clientY - (r.top + r.height / 2)
        el.style.transform = `translate(${dx * 0.22}px, ${dy * 0.32}px) scale(.96)`
      })
      el.addEventListener('mouseleave', () => { el.style.transform = '' })
    },
  })
  .mount('#app')
