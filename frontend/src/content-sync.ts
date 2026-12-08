import {courseRouteKind} from './course-screen'

export function isContentPath(path:string){
  return ['/', '/courses', '/my-courses', '/account', '/redeem'].includes(path)||courseRouteKind(path)!=='other'
}
export function needsAccount(path:string){
  return ['/my-courses','/account','/redeem'].includes(path)||courseRouteKind(path)==='player'
}

type Request=(path:string)=>Promise<any>
export async function readContent(path:string,userId:string|undefined,page:number,query:string,request:Request){
  if(['/', '/courses', '/my-courses'].includes(path)){
    const mine=path==='/my-courses'
    let currentPage=page
    let data=await request(mine?'/me/courses':'/courses?p='+currentPage+'&q='+encodeURIComponent(query))
    if(!mine){
      const lastPage=Math.max(1,Math.ceil(data.total/12))
      if(currentPage>lastPage){currentPage=lastPage;data=await request('/courses?p='+currentPage+'&q='+encodeURIComponent(query))}
    }
    return {kind:'list' as const,items:data.items,total:data.total,page:currentPage}
  }
  if(courseRouteKind(path)!=='other'){
    const [course,mine]=await Promise.all([
      request('/courses/'+path.split('/')[2]),
      userId?request('/me/courses'):Promise.resolve({items:[]})
    ])
    return {kind:'course' as const,course:{...course,owned:mine.items.some((x:any)=>x.id===course.id)}}
  }
  if(path==='/account')return {kind:'account' as const,sessions:await request('/auth/sessions')}
  return {kind:'other' as const}
}

export function playerUpdate(previous:any,next:any,lessonId:string,grant:any){
  const lesson=next.lessons.find((l:any)=>l.id===lessonId)
  if(!lesson)return 'lesson-unavailable'
  if(!next.owned)return 'no-access'
  const oldRevision=grant?.media_revision||previous?.lessons.find((l:any)=>l.id===lessonId)?.media_revision
  if(oldRevision&&lesson.media_revision&&oldRevision!==lesson.media_revision)return 'video-changed'
  return 'preserve'
}

/** Coalesce events; hidden tabs do not poll, and one mounted screen has one request in flight. */
export function startContentSync(options:{
  run:()=>Promise<void>;canRefresh:()=>boolean;onError:(error:unknown)=>void;
  window:EventTarget;document:EventTarget;visible:()=>boolean;intervalMs?:number
}){
  let disposed=false,pending:Promise<void>|undefined
  function request():Promise<void>{
    if(disposed||!options.visible()||!options.canRefresh())return Promise.resolve()
    if(pending)return pending
    pending=Promise.resolve().then(()=>{if(!disposed)return options.run()})
      .catch(error=>{if(!disposed)options.onError(error)})
      .finally(()=>{pending=undefined})
    return pending
  }
  const listener=()=>{void request()}
  for(const event of ['focus','online','pageshow'])options.window.addEventListener(event,listener)
  options.document.addEventListener('visibilitychange',listener)
  const timer=setInterval(listener,options.intervalMs??30000)
  function dispose(){
    disposed=true;clearInterval(timer)
    for(const event of ['focus','online','pageshow'])options.window.removeEventListener(event,listener)
    options.document.removeEventListener('visibilitychange',listener)
  }
  return {request,dispose}
}
