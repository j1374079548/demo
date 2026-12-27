/* 动效/装饰组件的共享 HTML 渲染：编辑器、播放器、素材库预览共用 */
export function decoHtml(deco: string, cfg: any = {}, style: any = { fontSize: 14, radius: 10, colorHex: '#e8eaf0' }): string {
  const s = style
  const fs = s.fontSize ?? 14
  const rad = s.radius ?? 10
  if (deco === 'title')
    return `<div style="height:100%;display:flex;align-items:center;justify-content:center;letter-spacing:6px;font-weight:600;font-size:${fs + 8}px">${cfg.title || '大屏标题'}</div>`
  if (deco === 'border')
    return `<div style="height:100%;border:1px solid rgba(34,199,169,.6);border-radius:${rad}px;position:relative;opacity:.85">
      <i style="position:absolute;top:-1px;left:-1px;width:16px;height:16px;border-top:3px solid #22c7a9;border-left:3px solid #22c7a9"></i>
      <i style="position:absolute;bottom:-1px;right:-1px;width:16px;height:16px;border-bottom:3px solid #22c7a9;border-right:3px solid #22c7a9"></i>
      <span style="opacity:.5;font-size:12px;display:flex;height:100%;align-items:center;justify-content:center">装饰面板框</span></div>`
  if (deco === 'clock')
    return `<div class="fx-clock" style="font-size:${fs + 10}px"><span class="fx-clock-date"></span><span class="fx-clock-time"></span></div>`
  if (deco === 'deco')
    return `<div style="height:100%;display:flex;align-items:center"><div style="flex:1;height:2px;background:linear-gradient(90deg,transparent,#4f7cff,#22c7a9,transparent);position:relative">
      <i style="position:absolute;top:-3px;left:20%;width:8px;height:8px;border-radius:50%;background:#4fd1ff;box-shadow:0 0 8px #4fd1ff"></i></div></div>`
  /* ---- 动效素材 ---- */
  if (deco === 'glowborder')
    return `<div class="fx-gb" style="height:100%;padding:2px;border-radius:${rad}px">
      <div style="height:100%;background:${s.bgHex ? s.bgHex + 'e6' : '#0e2240'};border-radius:${Math.max(0, rad - 2)}px;display:flex;align-items:center;justify-content:center;color:#9fb3d9;font-size:12px">${cfg.title || '流光面板'}</div></div>`
  if (deco === 'flipnum') {
    const val = String(cfg.value ?? '8642918')
    const digits = '0123456789'
    const cols = val.split('').map((ch: string) =>
      digits.includes(ch)
        ? `<span class="fx-digit" data-d="${ch}">${digits.split('').map(d => `<i>${d}</i>`).join('')}</span>`
        : `<span class="fx-sep">${ch}</span>`).join('')
    return `<div class="fx-flip" style="font-size:${fs + 18}px;color:${s.colorHex || '#e8eaf0'}">${cols}</div>`
  }
  if (deco === 'countup') {
    const target = Number(cfg.value ?? 32768) || 0
    return `<div style="height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px">
      <b class="fx-countup" data-target="${target}" style="font-size:${fs + 18}px;color:${s.colorHex || '#e8eaf0'}">0</b>
      <span style="color:#8b91a3;font-size:12px">${cfg.title || '实时数据'}</span></div>`
  }
  return ''
}

/* 挂载动效行为：翻牌滚动到位 / 数字滚动 / 时钟走秒（幂等，可重复调用） */
let fxInstalled = false
export function runFx(root: ParentNode = document) {
  // 翻牌：数字条（i 序列）整体上移到目标位，窗口不动（下一帧再位移以触发过渡）
  root.querySelectorAll<HTMLElement>('.fx-digit').forEach(win => {
    const d = Number(win.dataset.d || 0)
    requestAnimationFrame(() => {
      win.querySelectorAll<HTMLElement>('i').forEach(strip => { strip.style.transform = `translateY(-${d}em)` })
    })
  })
  // 数字滚动：easeOutExpo 滚到目标值
  root.querySelectorAll<HTMLElement>('.fx-countup').forEach(el => {
    const target = Number(el.dataset.target || 0)
    if (el.dataset.done === '1') return
    el.dataset.done = '1'
    const t0 = performance.now(), dur = 1400
    const step = (t: number) => {
      const p = Math.min(1, (t - t0) / dur)
      const eased = p >= 1 ? 1 : 1 - Math.pow(2, -10 * p)
      el.textContent = Math.round(target * eased).toLocaleString()
      if (p < 1) requestAnimationFrame(step)
    }
    requestAnimationFrame(step)
  })
  // 时钟：全局一个走秒定时器
  if (!fxInstalled) {
    fxInstalled = true
    const tickClock = () => {
      const d = new Date()
      const date = d.toLocaleDateString('zh-CN', { month: 'long', day: 'numeric', weekday: 'long' })
      const time = d.toLocaleTimeString('zh-CN', { hour12: false })
      document.querySelectorAll<HTMLElement>('.fx-clock-date').forEach(el => { el.textContent = date })
      document.querySelectorAll<HTMLElement>('.fx-clock-time').forEach(el => { el.textContent = time })
    }
    tickClock()
    setInterval(tickClock, 1000)
  }
}
