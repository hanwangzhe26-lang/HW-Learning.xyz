let csrf=''
let csrfPending:Promise<string>|null=null
export class ApiError extends Error { constructor(public status:number,public code:string,message:string,public requestId:string){super(message)} }
async function request(url:string,options:RequestInit){
  const controller=new AbortController()
  const cancelled=()=>controller.abort()
  const external=options.signal
  external?.addEventListener('abort',cancelled,{once:true})
  if(external?.aborted)controller.abort()
  let timedOut=false
  const timer=setTimeout(()=>{timedOut=true;controller.abort()},30000)
  try{
    let r:Response
    try{r=await fetch(url,{...options,credentials:'same-origin',signal:controller.signal})}
    catch{throw new Error(timedOut?'请求超时，尚未确认操作结果，请刷新列表核对后再重试':external?.aborted?'请求已取消':'网络连接失败，请检查网络后重试')}
    let data:any
    try{data=await r.json()}catch{throw new ApiError(r.status,'INVALID_RESPONSE',timedOut?'响应超时，请刷新列表确认操作结果':'服务暂不可用，请稍后重试','')}
    if(!r.ok)throw new ApiError(r.status,data.code||'REQUEST_FAILED',data.message||'请求失败，请重试',data.request_id||'')
    return data
  }finally{clearTimeout(timer);external?.removeEventListener('abort',cancelled)}
}
export async function csrfToken(){
  if(csrf)return csrf
  if(!csrfPending)csrfPending=request('/api/v1/auth/csrf',{}).then(d=>{
    if(typeof d.csrf_token!=='string'||!d.csrf_token)throw new Error('请求校验初始化失败，请刷新重试')
    csrf=d.csrf_token;return csrf
  }).finally(()=>{csrfPending=null})
  return csrfPending
}
export async function api(path:string,options:RequestInit={}) {
  const method=(options.method||'GET').toUpperCase()
  const write=!['GET','HEAD','OPTIONS'].includes(method)
  const headers:Record<string,string>={...(options.headers as Record<string,string>||{})}
  if(options.body && !(options.body instanceof FormData))headers['Content-Type']='application/json'
  if(write)headers['X-CSRF-Token']=await csrfToken()
  try{return await request('/api/v1'+path,{...options,cache:write?options.cache:'no-store',method,headers})}
  catch(e){
    // This rejection occurs in middleware before the business operation. Never retry other write failures.
    if(write&&e instanceof ApiError&&e.code==='CSRF_REJECTED'){
      csrf='';headers['X-CSRF-Token']=await csrfToken()
      return request('/api/v1'+path,{...options,method,headers})
    }
    throw e
  }
}
export const post=(path:string,body:unknown={})=>api(path,{method:'POST',body:JSON.stringify(body)})
export const patch=(path:string,body:unknown)=>api(path,{method:'PATCH',body:JSON.stringify(body)})
export function localTarget(value:unknown){
  const s=typeof value==='string'?value:''
  if(!s.startsWith('/')||s.startsWith('//')||/[\u0000-\u0020\\]/.test(s))return '/my-courses'
  try{if(new URL(s,'https://hw.invalid').origin!=='https://hw.invalid')return '/my-courses'}catch{return '/my-courses'}
  return s
}
