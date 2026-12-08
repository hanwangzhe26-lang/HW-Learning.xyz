import {afterEach,describe,it,expect,vi} from 'vitest'
import {isContentPath,needsAccount,readContent,playerUpdate,startContentSync} from '../src/content-sync'

afterEach(()=>vi.useRealTimers())
const oldCourse={id:'course',title:'旧名称',owned:true,lessons:[{id:'lesson',media_revision:'media-a',title:'旧课时'}]}
const grant={session_id:'session-a',media_revision:'media-a'}

describe('content and access snapshots',()=>{
 it('queries the latest course and actual account rights instead of assuming ownership from an earlier visit',async()=>{
  let entitled=true
  const request=vi.fn(async(path:string)=>path==='/me/courses'?{items:entitled?[{id:'course'}]:[]}:{...oldCourse,title:'新名称'})
  expect((await readContent('/courses/course','user',1,'',request) as any).course).toMatchObject({title:'新名称',owned:true})
  entitled=false
  expect((await readContent('/learn/course/lesson','user',1,'',request) as any).course.owned).toBe(false)
  expect(request.mock.calls.filter(([path])=>path==='/me/courses')).toHaveLength(2)
 })
 it('does not request private course lists for anonymous visitors',async()=>{
  const request=vi.fn(async()=>oldCourse)
  const data=await readContent('/courses/course',undefined,1,'',request)
  expect((data as any).course.owned).toBe(false)
  expect(request).toHaveBeenCalledExactlyOnceWith('/courses/course')
 })
 it('moves to the last valid catalogue page after an administrator removes courses',async()=>{
  const request=vi.fn().mockResolvedValueOnce({items:[],total:12}).mockResolvedValueOnce({items:[{id:'remaining'}],total:12})
  expect(await readContent('/courses',undefined,2,'A & B',request)).toMatchObject({kind:'list',page:1,items:[{id:'remaining'}]})
  expect(request.mock.calls.map(([path])=>path)).toEqual(['/courses?p=2&q=A%20%26%20B','/courses?p=1&q=A%20%26%20B'])
 })
 it('preserves an unchanged video when titles, sorting or duration are edited',()=>{
  const next={...oldCourse,title:'新课程名称',lessons:[{id:'another',media_revision:'other'}, {...oldCourse.lessons[0],title:'新课时名',duration:180}]}
  expect(playerUpdate(oldCourse,next,'lesson',grant)).toBe('preserve')
 })
 it('distinguishes video replacement, removed lessons and revoked access',()=>{
  expect(playerUpdate(oldCourse,{...oldCourse,lessons:[{id:'lesson',media_revision:'media-b'}]},'lesson',grant)).toBe('video-changed')
  expect(playerUpdate(oldCourse,{...oldCourse,lessons:[]},'lesson',grant)).toBe('lesson-unavailable')
  expect(playerUpdate(oldCourse,{...oldCourse,owned:false},'lesson',grant)).toBe('no-access')
 })
 it('refreshes supported content pages without disturbing authentication forms',()=>{
  expect(isContentPath('/register')).toBe(false);expect(isContentPath('/login')).toBe(false)
  expect(isContentPath('/learn/course/lesson')).toBe(true)
  expect(needsAccount('/learn/course/lesson')).toBe(true);expect(needsAccount('/courses/course')).toBe(false)
 })
})

describe('page refresh scheduling',()=>{
 function setup(run=vi.fn(async()=>{})){
  const window=new EventTarget(),document=new EventTarget(),onError=vi.fn()
  let visible=true,available=true
  const sync=startContentSync({run,window,document,onError,visible:()=>visible,canRefresh:()=>available})
  return {sync,window,document,run,onError,visibility:(v:boolean)=>{visible=v},available:(v:boolean)=>{available=v}}
 }
 it('checks periodically while visible and immediately after returning from the background',async()=>{
  vi.useFakeTimers();const t=setup()
  await vi.advanceTimersByTimeAsync(30000);expect(t.run).toHaveBeenCalledTimes(1)
  t.visibility(false);await vi.advanceTimersByTimeAsync(60000);expect(t.run).toHaveBeenCalledTimes(1)
  t.visibility(true);t.document.dispatchEvent(new Event('visibilitychange'));await t.sync.request()
  expect(t.run).toHaveBeenCalledTimes(2);t.sync.dispose()
 })
 it('coalesces focus, reconnection and page restore events while a request is in flight',async()=>{
  let finish!:()=>void
  const t=setup(vi.fn(()=>new Promise<void>(resolve=>{finish=resolve})))
  t.window.dispatchEvent(new Event('focus'));t.window.dispatchEvent(new Event('online'));t.window.dispatchEvent(new Event('pageshow'))
  const pending=t.sync.request();await Promise.resolve();expect(t.run).toHaveBeenCalledTimes(1)
  finish();await pending;t.sync.dispose()
 })
 it('skips busy forms, allows recovery after an error and removes listeners on unmount',async()=>{
  vi.useFakeTimers();const t=setup()
  t.available(false);await t.sync.request();expect(t.run).not.toHaveBeenCalled()
  t.available(true);t.run.mockRejectedValueOnce(new Error('offline'));await t.sync.request()
  expect(t.onError).toHaveBeenCalledOnce();await t.sync.request();expect(t.run).toHaveBeenCalledTimes(2)
  t.sync.dispose();t.window.dispatchEvent(new Event('focus'));await vi.advanceTimersByTimeAsync(60000)
  expect(t.run).toHaveBeenCalledTimes(2)
 })
})

describe('actual Student.vue background refresh',()=>{
 async function handler(next:any={kind:'course',course:{...oldCourse,title:'后台修改后的名称'}},path='/learn/course/lesson'){
  const {readFileSync}=await import('node:fs'),{parse}=await import('@vue/compiler-sfc'),ts=await import('typescript'),vm=await import('node:vm')
  const {descriptor}=parse(readFileSync(new URL('../src/Student.vue',import.meta.url),'utf8'))
  const ast=ts.createSourceFile('Student.ts',descriptor.scriptSetup!.content,ts.ScriptTarget.Latest,true)
  const fn=ast.statements.find(node=>ts.isFunctionDeclaration(node)&&node.name?.text==='refreshPage')!
  const stop=vi.fn(async()=>{}),read=vi.fn(async()=>next),auth={user:{id:'student'},load:vi.fn(async()=>{}),setUser:vi.fn()}
  const ctx=vm.createContext({Error,busy:{value:false},isAuth:{value:false},loadEpoch:1,route:{path},page:{value:1},listQuery:'applied',refreshing:{value:false},auth,stop,course:{value:oldCourse},list:{value:[]},sessions:{value:[]},result:{value:null},code:{value:'typed-code'},pw:{value:{old_password:'typed',new_password:'new'}},lastSynced:{value:null},needsAccount,router:{replace:vi.fn()},readContent:read,api:vi.fn(),courseRouteKind:(p:string)=>p.startsWith('/learn/')?'player':'detail',playerUpdate,grant:{value:grant},contentNotice:{value:''},playerNotice:(action:string)=>action,error:{value:''},readError:'',syncError:{value:''},applyList:vi.fn(),ApiError:(await import('../src/api')).ApiError})
  vm.runInContext(ts.transpileModule(fn.getText(ast),{compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText,ctx)
  return {ctx,read,stop,auth}
 }
 it('updates titles in place without ending the current playback or overwriting saved form input',async()=>{
  const {ctx,stop}=await handler();await ctx.refreshPage()
  expect(ctx.course.value.title).toBe('后台修改后的名称');expect(stop).not.toHaveBeenCalled()
  expect(ctx.grant.value).toEqual(grant);expect(ctx.code.value).toBe('typed-code')
  expect(ctx.lastSynced.value).toBeTypeOf('number')
 })
 it('ends old playback when the linked video changes or access is removed',async()=>{
  for(const course of [{...oldCourse,owned:false},{...oldCourse,lessons:[{id:'lesson',media_revision:'media-b'}]}]){
   const {ctx,stop}=await handler({kind:'course',course});await ctx.refreshPage()
   expect(stop).toHaveBeenCalledOnce();expect(ctx.contentNotice.value).not.toBe('')
  }
 })
 it('discards a response from the previous route',async()=>{
  let finish!:(value:any)=>void
  const {ctx,read}=await handler();read.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve}))
  const pending=ctx.refreshPage();await vi.waitFor(()=>expect(finish).toBeTypeOf('function'))
  ctx.loadEpoch++;ctx.route.path='/courses/another';finish({kind:'course',course:{...oldCourse,title:'stale'}});await pending
  expect(ctx.course.value.title).toBe('旧名称')
 })
 it('reports failed updates instead of presenting the old contents as newly synchronized',async()=>{
  const {ctx,read,stop}=await handler();read.mockRejectedValueOnce(new Error('offline'));await ctx.refreshPage()
  expect(ctx.lastSynced.value).toBeNull();expect(ctx.syncError.value).toContain('offline')
  expect(ctx.course.value).toEqual(oldCourse);expect(stop).not.toHaveBeenCalled()
 })
})

describe('late progress response',()=>{
 it('cannot overwrite the current lesson progress after navigation',async()=>{
  const {readFileSync}=await import('node:fs'),{parse}=await import('@vue/compiler-sfc'),ts=await import('typescript'),vm=await import('node:vm')
  const {descriptor}=parse(readFileSync(new URL('../src/Student.vue',import.meta.url),'utf8'))
  const ast=ts.createSourceFile('Student.ts',descriptor.scriptSetup!.content,ts.ScriptTarget.Latest,true)
  const fn=ast.statements.find(node=>ts.isFunctionDeclaration(node)&&node.name?.text==='progress')!
  let finish!:(v:any)=>void
  const api=vi.fn(()=>new Promise(resolve=>{finish=resolve}))
  const ctx=vm.createContext({video:{value:{currentTime:80,pause:vi.fn()}},lesson:{value:{id:'old-lesson'}},grant:{value:{session_id:'old-session'}},loadEpoch:1,savedAt:0,saved:{value:0},api,msg:vi.fn()})
  vm.runInContext(ts.transpileModule(fn.getText(ast),{compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText,ctx)
  const pending=ctx.progress(true)
  ctx.loadEpoch++;ctx.lesson.value={id:'new-lesson'};ctx.grant.value={session_id:'new-session'};ctx.saved.value=5
  finish({position_seconds:80});await pending
  expect(ctx.saved.value).toBe(5)
  expect(api.mock.calls[0][0]).toBe('/lessons/old-lesson/progress')
 })
})
