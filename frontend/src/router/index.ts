import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  { path: '/login', component: () => import('../views/Login.vue') },
  { path: '/workbench', component: () => import('../views/Workbench.vue') },
  { path: '/editor/:id', component: () => import('../views/ReportEditor.vue') },
  {
    path: '/',
    component: () => import('../views/Layout.vue'),
    children: [
      { path: '', redirect: '/datasource' },
      { path: 'datasource', component: () => import('../views/DataSource.vue') },
      { path: 'qa', component: () => import('../views/QaLibrary.vue') },
      { path: 'asset', component: () => import('../views/AssetLibrary.vue') },
      { path: 'report', component: () => import('../views/Reports.vue') },
      { path: 'player/:id', component: () => import('../views/Player.vue') }
    ]
  }
]

const router = createRouter({ history: createWebHistory(), routes })

router.beforeEach((to) => {
  if (to.path !== '/login' && !localStorage.getItem('token')) return '/login'
})

export default router
