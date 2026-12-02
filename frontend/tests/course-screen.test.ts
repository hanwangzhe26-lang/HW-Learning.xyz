import {describe,it,expect,vi,beforeAll,afterAll} from 'vitest'
import {courseScreen} from '../src/course-screen'

describe('course and player navigation states',()=>{
  it.each(['/courses/course-1','/learn/course-1/lesson-1'])(
    'keeps %s on a course loading screen until metadata arrives',path=>{
      expect(courseScreen(path,true,false)).toBe('loading')
    }
  )
  it.each(['/courses/course-1','/learn/course-1/lesson-1'])(
    'keeps failed metadata for %s out of the unknown-route state',path=>{
      expect(courseScreen(path,false,false)).toBe('unavailable')
    }
  )
  it('opens the actual player when course metadata is ready',()=>{
    expect(courseScreen('/learn/course-1/lesson-1',false,true)).toBe('player')
    expect(courseScreen('/courses/course-1',false,true)).toBe('detail')
  })
  it.each(['/unknown','/courses','/learn/course-1','/courses/course-1/invalid'])(
    'does not classify %s as a course page',path=>{
      expect(courseScreen(path,true,false)).toBe('other')
    }
  )
})

describe('real Student.vue loading render',()=>{
  let server:any
  let Student:any
  beforeAll(async()=>{
    const {createServer}=await import('vite')
    server=await createServer({root:process.cwd(),server:{middlewareMode:true,hmr:{server:(await import('node:http')).createServer()}},optimizeDeps:{noDiscovery:true,include:[]},appType:'custom'})
    Student=(await server.ssrLoadModule('/src/Student.vue')).default
  },30000)
  afterAll(async()=>{await server?.close();vi.unstubAllGlobals()})
  it.each(['/courses/course-1','/learn/course-1/lesson-1'])(
    'renders loading instead of page-not-found for slow %s',async path=>{
      const {createSSRApp}=await import('vue')
      const {createPinia}=await import('pinia')
      const {createRouter,createMemoryHistory}=await import('vue-router')
      const {renderToString}=await import('@vue/server-renderer')
      vi.stubGlobal('fetch',vi.fn(()=>new Promise(()=>{})))
      const router=createRouter({history:createMemoryHistory(),routes:[{path:'/:pathMatch(.*)*',component:Student}]})
      await router.push(path);await router.isReady()
      const html=await renderToString(createSSRApp(Student).use(createPinia()).use(router))
      expect(html).toContain('role="status"')
      expect(html).toContain(path.startsWith('/learn/')?'正在准备播放页面':'正在加载课程')
      expect(html).not.toContain('页面不存在')
    }
  )
})
