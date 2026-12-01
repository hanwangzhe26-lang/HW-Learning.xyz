import {reactive,type InjectionKey} from 'vue'
import type {Router} from 'vue-router'

export function createRouteFeedback(router:Router,slowAfter=15000){
  const state=reactive({phase:'loading' as 'loading'|'slow'|'failed'|'ready',target:''})
  let timer:ReturnType<typeof setTimeout>|undefined
  function clear(){if(timer!==undefined)clearTimeout(timer);timer=undefined}
  const removeBefore=router.beforeEach(to=>{
    clear();state.target=to.fullPath;state.phase='loading'
    timer=setTimeout(()=>{state.phase='slow'},slowAfter)
  })
  const removeAfter=router.afterEach((to,_from,failure)=>{
    if(to.fullPath!==state.target)return
    clear();state.phase=failure&&!router.currentRoute.value.matched.length?'failed':'ready'
  })
  const removeError=router.onError((_error,to)=>{
    if(to.fullPath!==state.target)return
    clear();state.phase='failed'
  })
  return {state,retry(){
    // Reload only the requested page. Never replay a form submission.
    const target=state.target
    if(target.startsWith('/')&&!target.startsWith('//')&&!target.includes('\\'))window.location.assign(target)
    else window.location.reload()
  },dispose(){clear();removeBefore();removeAfter();removeError()}}
}
export type RouteFeedback=ReturnType<typeof createRouteFeedback>
export const routeFeedbackKey:InjectionKey<RouteFeedback>=Symbol('route-feedback')
