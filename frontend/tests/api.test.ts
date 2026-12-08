import {describe,it,expect,vi,afterEach} from 'vitest'
import {localTarget,api,ApiError} from '../src/api'
afterEach(()=>vi.restoreAllMocks())
describe('navigation and API failures',()=>{
 it('only accepts internal redirect targets',()=>{expect(localTarget('//evil.example')).toBe('/my-courses');expect(localTarget('https://evil.example')).toBe('/my-courses');expect(localTarget('/courses/abc')).toBe('/courses/abc')})
 it('preserves structured errors instead of reporting success',async()=>{vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,status:403,json:async()=>({code:'NO_ENTITLEMENT',message:'无有效权益',request_id:'r1'})}));await expect(api('/me/courses')).rejects.toMatchObject({status:403,code:'NO_ENTITLEMENT',message:'无有效权益',requestId:'r1'})})
 it('reports network failure as retryable message',async()=>{vi.stubGlobal('fetch',vi.fn().mockRejectedValue(new Error('offline')));await expect(api('/courses')).rejects.toThrow('网络连接失败')})
})
describe('security and recovery regressions',()=>{
 it('rejects backslash and control-character redirect targets',()=>{expect(localTarget('/\\evil.example')).toBe('/my-courses');expect(localTarget('/\nevil')).toBe('/my-courses')})
 it('recovers once from CSRF rejection without blindly retrying other writes',async()=>{
   vi.resetModules();const {post}=await import('../src/api');let calls=0
   vi.stubGlobal('fetch',vi.fn().mockImplementation(async(url:string)=>{
     calls++;if(url.endsWith('/auth/csrf'))return {ok:true,status:200,json:async()=>({csrf_token:'test-token'})}
     if(calls===2)return {ok:false,status:403,json:async()=>({code:'CSRF_REJECTED',message:'refresh',request_id:'csrf'})}
     return {ok:true,status:200,json:async()=>({ok:true})}
   }))
   await expect(post('/auth/logout')).resolves.toEqual({ok:true});expect(calls).toBe(4)
 })
 it('reports proxy HTML failures using a structured error',async()=>{
   vi.stubGlobal('fetch',vi.fn().mockResolvedValue({ok:false,status:502,json:async()=>{throw new SyntaxError('html')}}))
   await expect(api('/courses')).rejects.toMatchObject({status:502,code:'INVALID_RESPONSE'})
 })
})

 it('bypasses browser read caches so a successful administrator update is not hidden by an older response',async()=>{
  const fetch=vi.fn().mockResolvedValue({ok:true,status:200,json:async()=>({items:[]})});vi.stubGlobal('fetch',fetch)
  await api('/courses',{cache:'force-cache'})
  expect(fetch.mock.calls[0][1]).toMatchObject({cache:'no-store',method:'GET'})
 })
