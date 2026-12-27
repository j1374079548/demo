// 主题图表调色板：echarts 渲染时按当前主题覆盖默认配色，保证图表与页面氛围一致
export const THEME_PALETTE: Record<string, string[]> = {
  blue:   ['#4f7cff', '#22c7a9', '#f59e0b', '#e06bd8', '#8b5cf6', '#ff8a5c'],
  daylight: ['#4f7cff', '#22c7a9', '#f59e0b', '#e06bd8', '#8b5cf6', '#ff8a5c'],
  dawn:     ['#e0901e', '#0ea5e9', '#16a34a', '#e11d48', '#8b5cf6', '#0e9f77'],
}

export function themePalette(): string[] {
  return THEME_PALETTE[document.documentElement.dataset.theme || 'blue'] || THEME_PALETTE.blue
}

// 返回合并了主题色板的 echarts option（不改动原对象）
export function withThemeOption(opt: any): any {
  return opt ? { ...opt, color: themePalette() } : opt
}
