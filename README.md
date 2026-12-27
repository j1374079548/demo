# smart-report 开发环境启动说明

## 环境要求
- Python 3.11+（已验证 3.13）、Node 18+（已验证 22）
- Redis（可选）：缓存层失败自动降级进程内存
- 元数据库：开发期 SQLite（`smart_report.db` 自动创建），切 MySQL 改 `src/app/core/config.py` 的 `database_url`

## 启动

### 1. 启动 Redis（可选）
```
"D:\Program Files (x86)\Java\Redis-x64-3.2.100\redis-server.exe" redis.windows.conf
```

### 2. 启动后端（含前端托管）
```
cd smart-report
PYTHONPATH=src .venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8100
```
浏览器访问 http://127.0.0.1:8100 （前端 dist 已构建时同源托管；未构建时访问 /api/docs 看 API 文档）

### 3. 前端开发模式（热更新）
```
cd smart-report/frontend
npm run dev        # 5173 端口，/api 代理到 8100
npm run build      # 产物由后端托管
```

## 演示账号
| 账号 | 密码 | 角色 | 数据权限 |
|---|---|---|---|
| admin | admin123 | 管理员 | 全部数据 |
| wang | wang123 | 查看者 | 北区（北京+东京代表处） |
| li | li123 | 查看者 | 北京代表处 |

登录后看同一块大屏（报告页 → 预览），三人看到的数据不同——行级权限验证。

## 冒烟测试
```
cd smart-report
.venv/Scripts/python tests/smoke.py
```
覆盖：登录/组织树/组件渲染/权限隔离/发布快照/SQL 注入拦截，17 项断言。

## 已知边界（下一轮）
- 问答工作台、设计器画布尚未迁移（原型已验证交互模型）
- Alembic 迁移（当前 create_all）、Celery（当前 BackgroundTasks 未启用）、WebSocket 推送
- 报告编辑器页面、全局筛选器、组件联动
