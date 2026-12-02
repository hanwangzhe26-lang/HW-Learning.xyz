import {afterEach,describe,expect,it,vi} from 'vitest'
import {createRouter,createMemoryHistory} from 'vue-router'
import {createRouteFeedback} from '../src/route-feedback'
const disposers:Array<()=>void>=[]
afterEach(()=>{disposers.splice(0).forEach(fn=>fn());vi.useRealTimers()})
function setup(component:any){
  const router=createRouter({history:createMemoryHistory(),routes:[{path:'/:pathMatch(.*)*',component}]})
  const feedback=createRouteFeedback(router,15000);disposers.push(feedback.dispose)
  return {router,feedback}
}
describe('lazy route resource feedback',()=>{
  it('shows slow feedback while an actual route import is pending, then recovers',async()=>{
    vi.useFakeTimers()
    let resolve!:(value:any)=>void
    const {router,feedback}=setup(()=>new Promise(r=>{resolve=r}))
    const navigation=router.push('/courses')
    await vi.waitFor(()=>expect(resolve).toBeTypeOf('function'))
    expect(feedback.state.phase).toBe('loading')
    await vi.advanceTimersByTimeAsync(15000)
    expect(feedback.state.phase).toBe('slow')
    resolve({template:'<p>课程</p>'});await navigation
    expect(feedback.state.phase).toBe('ready')
  })
  it('turns a failed dependency import into a recoverable error state',async()=>{
    const {router,feedback}=setup(()=>Promise.reject(new Error('Failed to fetch dynamically imported module')))
    await expect(router.push('/learn/course/lesson')).rejects.toThrow('Failed to fetch')
    expect(feedback.state.phase).toBe('failed')
    expect(feedback.state.target).toBe('/learn/course/lesson')
  })
  it('does not leave a previous slow timer active after a successful navigation',async()=>{
    vi.useFakeTimers()
    const {router,feedback}=setup({template:'<p>课程</p>'})
    await router.push('/courses');await vi.advanceTimersByTimeAsync(16000)
    expect(feedback.state.phase).toBe('ready')
  })
})

describe('actual application loading and failure UI',()=>{
  it('renders useful slow and failure states in App.vue',async()=>{
    const {createServer}=await import('vite')
    const server=await createServer({root:process.cwd(),server:{middlewareMode:true,hmr:{server:(await import('node:http')).createServer()}},optimizeDeps:{noDiscovery:true,include:[]},appType:'custom'})
    try{
      const App=(await server.ssrLoadModule('/src/App.vue')).default
      const {routeFeedbackKey}=await server.ssrLoadModule('/src/route-feedback.ts')
      const {createSSRApp}=await import('vue')
      const {createPinia}=await import('pinia')
      const {renderToString}=await import('@vue/server-renderer')
      for(const [phase,message] of [['loading','正在打开学习平台'],['slow','页面加载较慢'],['failed','页面加载失败']]){
        const router=createRouter({history:createMemoryHistory(),routes:[{path:'/',component:{template:'<p>页面</p>'}}]})
        await router.push('/')
        const app=createSSRApp(App).provide(routeFeedbackKey,{state:{phase,target:'/'},retry:()=>{}}).use(createPinia()).use(router)
        const html=await renderToString(app)
        expect(html).toContain(message)
        if(phase!=='loading')expect(html).toContain('重新加载页面')
        if(phase==='failed')expect(html).toContain('role="alert"')
      }
    }finally{await server.close()}
  },30000)
})
