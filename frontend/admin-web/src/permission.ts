import router from './router'
import { useUserStore } from '@/store/modules/user'
import { usePermissionStore } from '@/store/modules/permission'
import { useTitle } from '@/hooks/web/useTitle'
import { useNProgress } from '@/hooks/web/useNProgress'
import { usePageLoading } from '@/hooks/web/usePageLoading'

const { start, done } = useNProgress()
const { loadStart, loadDone } = usePageLoading()

router.beforeEach(async (to, _from, next) => {
  start()
  loadStart()

  const userStore = useUserStore()
  await userStore.bootstrap()

  if (to.path === '/login') {
    if (userStore.isLoggedIn && userStore.isAdmin) {
      next('/dashboard')
    } else {
      next()
    }
    return
  }

  if (!userStore.isLoggedIn) {
    next(`/login?redirect=${encodeURIComponent(to.fullPath)}`)
    return
  }

  if (!userStore.isAdmin) {
    if (to.path === '/403') {
      next()
    } else {
      next('/403')
    }
    return
  }

  const permissionStore = usePermissionStore()
  if (!permissionStore.getIsAddRouters) {
    permissionStore.generateRoutes(userStore.roles)
  }
  next()
})

router.afterEach((to) => {
  useTitle((to.meta.title as string) || '运营后台')
  done()
  loadDone()
})
