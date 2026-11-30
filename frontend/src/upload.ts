import {ApiError,csrfToken,api,post} from './api'

type UploadOptions={signal?:AbortSignal;onProgress?:(percent:number)=>void;timeoutMs?:number}

export function uploadPart(path:string,body:Blob,token:string,options:UploadOptions):Promise<any>{
  return new Promise((resolve,reject)=>{
    if(options.signal?.aborted){reject(new Error('已停止等待，请刷新资产列表确认结果'));return}
    const xhr=new XMLHttpRequest()
    const cancel=()=>xhr.abort()
    const clean=()=>options.signal?.removeEventListener('abort',cancel)
    xhr.open('PUT','/api/v1'+path)
    xhr.withCredentials=true
    xhr.timeout=options.timeoutMs??240000
    xhr.setRequestHeader('X-CSRF-Token',token)
    xhr.setRequestHeader('Content-Type','application/octet-stream')
    xhr.upload.onprogress=(event)=>{
      if(event.lengthComputable&&event.total>0)options.onProgress?.(Math.min(100,Math.floor(event.loaded/event.total*100)))
    }
    xhr.onload=()=>{
      clean()
      let data:any
      try{data=JSON.parse(xhr.responseText)}catch{
        reject(new ApiError(xhr.status,'INVALID_RESPONSE',xhr.status===413?'上传被入口大小限制拒绝，请选择更小文件':'上传响应异常，请刷新资产列表确认是否已入库',''));return
      }
      if(xhr.status<200||xhr.status>=300){
        reject(new ApiError(xhr.status,data.code||'UPLOAD_FAILED',data.message||'上传失败，请刷新资产列表核对后重试',data.request_id||''));return
      }
      resolve(data)
    }
    xhr.onerror=()=>{clean();reject(new Error('上传连接中断，请刷新资产列表确认结果后再重试'))}
    xhr.ontimeout=()=>{clean();reject(new Error('上传超时，请刷新资产列表确认结果后再重试'))}
    xhr.onabort=()=>{clean();reject(new Error('已停止等待，请刷新资产列表确认是否已入库'))}
    options.signal?.addEventListener('abort',cancel,{once:true})
    try{xhr.send(body)}catch(error){clean();reject(error)}
  })
}

function storageKey(file:File){return 'hw-upload:'+JSON.stringify([file.name,file.size,file.lastModified])}
function remembered(file:File){try{return sessionStorage.getItem(storageKey(file))||''}catch{return ''}}
function remember(file:File,id:string){try{sessionStorage.setItem(storageKey(file),id)}catch{}}
function forget(file:File){try{sessionStorage.removeItem(storageKey(file))}catch{}}
const inMemory=new WeakMap<File,string>()
export async function uploadAsset(file:File,options:UploadOptions={}){
  if(!file.size||file.size>500*1024*1024)throw new Error('请选择 500 MiB 以内的非空 MP4 视频')
  if(!/\.mp4$/i.test(file.name))throw new Error('请选择 MP4 视频')
  const check=()=>{if(options.signal?.aborted)throw new Error('已停止等待，再次确认上传可继续；请先核对资产列表')}
  check()
  let id=inMemory.get(file)||remembered(file)
  let status:any
  if(id){
    try{status=await api('/admin/asset-uploads/'+id,{signal:options.signal})}
    catch(error){
      if(error instanceof ApiError&&[404,410].includes(error.status)){id='';forget(file);inMemory.delete(file)}
      else throw error
    }
  }
  if(!id){status=await post('/admin/asset-uploads',{size:file.size});id=status.id;inMemory.set(file,id);remember(file,id)}
  if(status.completed){forget(file);inMemory.delete(file);return status.asset}
  if(status.size!==file.size||!Number.isInteger(status.chunk_size)||status.chunk_size<1||status.chunk_size>8*1024*1024)throw new Error('上传任务参数异常，请刷新后重试')
  const token=await csrfToken(),chunkSize=status.chunk_size
  for(let index=0;index*chunkSize<file.size;index++){
    check()
    const start=index*chunkSize,end=Math.min(file.size,start+chunkSize),part=file.slice(start,end)
    const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await part.arrayBuffer()))).map(x=>x.toString(16).padStart(2,'0')).join('')
    check()
    if(status.digests?.[String(index)]){
      if(status.digests[String(index)]!==hash)throw new Error('视频内容与已有任务不同，请选择原文件继续上传')
    }else{
      const data=await uploadPart('/admin/asset-uploads/'+id+'/chunks/'+index,part,token,{...options,onProgress:percent=>options.onProgress?.(Math.floor((start+(end-start)*percent/100)/file.size*100))})
      if(data.index!==index||data.bytes!==end-start)throw new Error('分片响应不完整，请再次确认上传以核对进度')
    }
    options.onProgress?.(Math.floor(end/file.size*100))
  }
  check()
  const asset=await api('/admin/asset-uploads/'+id+'/complete',{method:'POST',body:'{}',signal:options.signal})
  if(!asset.id)throw new Error('保存结果不完整，请刷新资产列表核对后重试')
  forget(file);inMemory.delete(file)
  return asset
}

export async function discardUpload(file:File){
  const id=inMemory.get(file)||remembered(file)
  if(id){
    try{await api('/admin/asset-uploads/'+id,{method:'DELETE'})}
    catch(error){if(!(error instanceof ApiError&&[404,410].includes(error.status)))throw error}
  }
  forget(file);inMemory.delete(file)
}
