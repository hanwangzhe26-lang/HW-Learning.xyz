// 引入 UnoCSS
import '@/plugins/unocss'

// 导入全局的 svg 图标
import '@/plugins/svgIcon'

// 初始化多语言
import { setupI18n } from '@/plugins/vueI18n'

// 引入状态管理
import { setupStore } from '@/store'

// 全局组件
import { setupGlobCom } from '@/components'

// 引入 Element Plus 与全局样式
import 'element-plus/dist/index.css'
import ElementPlus from 'element-plus'
import { setupElementPlus } from '@/plugins/elementPlus'
import '@/styles/index.less'
import '@/plugins/animate.css'

import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import './permission'

const setupAll = async () => {
  const app = createApp(App)

  await setupI18n(app)
  setupStore(app)
  setupGlobCom(app)
  app.use(ElementPlus)
  setupElementPlus(app)
  app.use(router)

  app.mount('#app')
}

setupAll()
