import { createRouter, createWebHashHistory } from 'vue-router'
import { getToken } from '../api'
import AppLayout from '../components/AppLayout.vue'
import Login from '../views/Login.vue'
import Dashboard from '../views/Dashboard.vue'
import Qa from '../views/Qa.vue'
import Knowledge from '../views/Knowledge.vue'
import Evaluation from '../views/Evaluation.vue'
import Settings from '../views/Settings.vue'
import Users from '../views/Users.vue'

const routes = [
  { path: '/login', name: 'login', component: Login, meta: { public: true } },
  {
    path: '/',
    component: AppLayout,
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', name: 'dashboard', component: Dashboard, meta: { title: '运行总览', subtitle: '知识库、问答与评测核心指标' } },
      { path: 'qa', name: 'qa', component: Qa, meta: { title: '智能问答', subtitle: '条款级引用 · 版本过滤 · 证据不足拒答' } },
      { path: 'knowledge', name: 'knowledge', component: Knowledge, meta: { title: '知识库管理', subtitle: '法规、制度、SOP 与版本维护' } },
      { path: 'evaluation', name: 'evaluation', component: Evaluation, meta: { title: '评测中心', subtitle: '金标集回归与分层指标' } },
      { path: 'settings', name: 'settings', component: Settings, meta: { title: '系统设置', subtitle: '模型、检索、部署与接口配置' } },
      { path: 'users', name: 'users', component: Users, meta: { title: '用户与权限', subtitle: '企业账号、角色权限与密码管理' } },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
]

const router = createRouter({
  history: createWebHashHistory(),
  routes,
})

router.beforeEach((to) => {
  if (to.meta.public) return true
  if (!getToken()) return { path: '/login' }
  return true
})

export default router
