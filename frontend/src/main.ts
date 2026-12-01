import {createApp} from 'vue'
import {createPinia} from 'pinia'
import {createRouter,createWebHistory} from 'vue-router'
import {ElDialog} from 'element-plus'
import 'element-plus/es/components/dialog/style/css'
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'
import App from './App.vue'
import {createRouteFeedback,routeFeedbackKey} from './route-feedback'
const Student=()=>import('./Student.vue')
const Admin=()=>import('./Admin.vue')
import './style.css'
import './refinements.css'
const routes=[{path:'/admin/:pathMatch(.*)*',component:Admin},{path:'/:pathMatch(.*)*',component:Student}]
const router=createRouter({history:createWebHistory(),routes})
const feedback=createRouteFeedback(router)
createApp(App).provide(routeFeedbackKey,feedback).use(createPinia()).use(router).component('ElDialog',ElDialog).mount('#app')
document.getElementById('startup-status')?.remove()
