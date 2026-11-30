import {describe,it,expect,vi,beforeEach,afterEach} from 'vitest'
import {uploadAsset,uploadPart,discardUpload} from '../src/upload'
import {api,post} from '../src/api'

vi.mock('../src/api',async()=>{
  const actual=await vi.importActual<typeof import('../src/api')>('../src/api')
  return {...actual,csrfToken:vi.fn().mockResolvedValue('csrf-test'),api:vi.fn(),post:vi.fn()}
})

class FakeXHR {
  static instances:FakeXHR[]=[]
  upload:{onprogress?:Function}={}
  onload?:Function;onerror?:Function;ontimeout?:Function;onabort?:Function
  timeout=0;withCredentials=false;status=0;responseText='';headers:Record<string,string>={}
  open=vi.fn();send=vi.fn();abort=vi.fn(()=>this.onabort?.())
  constructor(){FakeXHR.instances.push(this)}
  setRequestHeader(name:string,value:string){this.headers[name]=value}
  respond(status:number,body:unknown){this.status=status;this.responseText=typeof body==='string'?body:JSON.stringify(body);this.onload?.()}
}
const file=()=>new File(['test'],'clip.mp4',{type:'video/mp4'})
async function started(options:Parameters<typeof uploadAsset>[1]={}){
  const promise=uploadPart('/admin/asset-uploads/task/chunks/0',file(),'csrf-test',options)
  await Promise.resolve();await Promise.resolve()
  return {promise,xhr:FakeXHR.instances.at(-1)!}
}
beforeEach(()=>{FakeXHR.instances=[];vi.stubGlobal('XMLHttpRequest',FakeXHR)})
afterEach(()=>{vi.unstubAllGlobals();vi.clearAllMocks()})
describe('asset upload delivery feedback',()=>{
  it('sends credentials and CSRF but leaves multipart boundaries to the browser',async()=>{
    const {promise,xhr}=await started()
    expect(xhr.open).toHaveBeenCalledWith('PUT','/api/v1/admin/asset-uploads/task/chunks/0')
    expect(xhr.headers).toEqual({'X-CSRF-Token':'csrf-test','Content-Type':'application/octet-stream'})
    expect(xhr.withCredentials).toBe(true)
    expect(xhr.timeout).toBe(240000)
    xhr.respond(201,{id:'asset-1'});await expect(promise).resolves.toMatchObject({id:'asset-1'})
  })
  it('reports transfer progress without treating 100 percent as saved',async()=>{
    const onProgress=vi.fn();const {promise,xhr}=await started({onProgress})
    let saved=false;void promise.then(()=>{saved=true})
    xhr.upload.onprogress?.({lengthComputable:true,loaded:50,total:100})
    xhr.upload.onprogress?.({lengthComputable:true,loaded:100,total:100})
    await Promise.resolve();expect(onProgress.mock.calls).toEqual([[50],[100]]);expect(saved).toBe(false)
    xhr.respond(201,{id:'asset-1'});await promise;expect(saved).toBe(true)
  })
  it('reports a proxy HTML size rejection without success or blind retry',async()=>{
    const {promise,xhr}=await started();xhr.respond(413,'<html>too large</html>')
    await expect(promise).rejects.toMatchObject({status:413,message:expect.stringContaining('大小限制')})
    expect(FakeXHR.instances).toHaveLength(1)
  })
  it('preserves permission errors and request identifiers',async()=>{
    const {promise,xhr}=await started();xhr.respond(403,{code:'FORBIDDEN',message:'无权限',request_id:'req-1'})
    await expect(promise).rejects.toMatchObject({status:403,code:'FORBIDDEN',requestId:'req-1'})
  })
  it('does not retry after an ambiguous timeout',async()=>{
    const {promise,xhr}=await started();xhr.ontimeout?.()
    await expect(promise).rejects.toThrow('刷新资产列表确认结果')
    expect(FakeXHR.instances).toHaveLength(1)
  })
  it('aborts the network wait when requested without claiming server rollback',async()=>{
    const controller=new AbortController();const {promise,xhr}=await started({signal:controller.signal})
    controller.abort();await expect(promise).rejects.toThrow('是否已入库');expect(xhr.abort).toHaveBeenCalledOnce()
  })
  it('reports a lost connection without replaying a write',async()=>{
    const {promise,xhr}=await started();xhr.onerror?.();await expect(promise).rejects.toThrow('上传连接中断');expect(FakeXHR.instances).toHaveLength(1)
  })
})

describe('bounded multipart delivery',()=>{
  it('rejects over-limit files before starting a server task',async()=>{
    const oversized={name:'huge.mp4',size:500*1024*1024+1} as File
    await expect(uploadAsset(oversized)).rejects.toThrow('500 MiB')
  })
  it('sends bounded chunks and finalizes only after every chunk is acknowledged',async()=>{
    vi.mocked(post).mockResolvedValue({id:'task-1',size:4,chunk_size:2,digests:{}})
    vi.mocked(api).mockResolvedValue({id:'saved-asset'})
    const promise=uploadAsset(file())
    await vi.waitFor(()=>expect(FakeXHR.instances).toHaveLength(1))
    expect(api).not.toHaveBeenCalled()
    FakeXHR.instances[0].respond(200,{index:0,bytes:2})
    await vi.waitFor(()=>expect(FakeXHR.instances).toHaveLength(2))
    expect(api).not.toHaveBeenCalled()
    FakeXHR.instances[1].respond(200,{index:1,bytes:2})
    await expect(promise).resolves.toEqual({id:'saved-asset'})
    expect(api).toHaveBeenCalledWith('/admin/asset-uploads/task-1/complete',expect.objectContaining({method:'POST'}))
  })
})

describe('resume integrity',()=>{
  it('rejects a different file with the same metadata instead of mixing saved chunks',async()=>{
    const values=new Map<string,string>();vi.stubGlobal('sessionStorage',{getItem:(key:string)=>values.get(key)||null,setItem:(key:string,value:string)=>values.set(key,value),removeItem:(key:string)=>values.delete(key)})
    const selected=file();values.set('hw-upload:'+JSON.stringify([selected.name,selected.size,selected.lastModified]),'resume-task')
    vi.mocked(api).mockResolvedValue({id:'resume-task',size:4,chunk_size:2,digests:{'0':'different-hash'}})
    await expect(uploadAsset(selected)).rejects.toThrow('视频内容与已有任务不同')
    expect(FakeXHR.instances).toHaveLength(0)
    expect(vi.mocked(api).mock.calls.every(([path])=>!path.endsWith('/complete'))).toBe(true)
  })
})

describe('abandoned task cleanup',()=>{
  it('deletes a remembered unfinished task and clears its browser reference',async()=>{
    const values=new Map<string,string>();vi.stubGlobal('sessionStorage',{getItem:(key:string)=>values.get(key)||null,setItem:(key:string,value:string)=>values.set(key,value),removeItem:(key:string)=>values.delete(key)})
    const selected=file();const key='hw-upload:'+JSON.stringify([selected.name,selected.size,selected.lastModified]);values.set(key,'unfinished-task')
    vi.mocked(api).mockResolvedValue({ok:true})
    await discardUpload(selected)
    expect(api).toHaveBeenCalledWith('/admin/asset-uploads/unfinished-task',{method:'DELETE'})
    expect(values.has(key)).toBe(false)
  })
})
