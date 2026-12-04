import {beforeEach,describe,expect,it,vi} from 'vitest'
const mocks=vi.hoisted(()=>({post:vi.fn()}))
vi.mock('../src/api',async importOriginal=>({...await importOriginal<typeof import('../src/api')>(),post:mocks.post}))
import {ApiError} from '../src/api'
import {authenticateAccount} from '../src/authentication'
beforeEach(()=>vi.resetAllMocks())

describe('registration followed by login',()=>{
 it('uses one snapshot even if the form changes while registration is pending',async()=>{
  let finish!:(value:any)=>void
  const input={username:'original-user',password:' original-password '}
  mocks.post.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve})).mockResolvedValueOnce({id:'original-id'})
  const request=authenticateAccount(input,true)
  input.username='edited-user';input.password='different-password'
  finish({id:'original-id'})
  expect(await request).toEqual({id:'original-id'})
  expect(mocks.post.mock.calls).toEqual([
   ['/auth/register',{username:'original-user',password:' original-password '}],
   ['/auth/login',{username:'original-user',password:' original-password '}]
  ])
 })
 it('recovers a retry after registration succeeded but login temporarily failed',async()=>{
  let exists=false,firstLogin=true
  mocks.post.mockImplementation(async(path:string)=>{
   if(path==='/auth/register'){
    if(exists)throw new ApiError(409,'USERNAME_TAKEN','exists','request')
    exists=true;return {id:'registered'}
   }
   if(firstLogin){firstLogin=false;throw new Error('temporary network failure')}
   return {id:'registered'}
  })
  const input={username:'new-user',password:'sample-password'}
  await expect(authenticateAccount(input,true)).rejects.toThrow('network')
  expect(await authenticateAccount(input,true)).toEqual({id:'registered'})
  expect(mocks.post.mock.calls.map(x=>x[0])).toEqual(['/auth/register','/auth/login','/auth/register','/auth/login'])
 })
 it('recovers a user retry after a committed registration response was lost',async()=>{
  mocks.post.mockRejectedValueOnce(new Error('response lost'))
   .mockRejectedValueOnce(new ApiError(409,'USERNAME_TAKEN','exists','request'))
   .mockResolvedValueOnce({id:'already-created'})
  const input={username:'retry-user',password:'sample-password'}
  await expect(authenticateAccount(input,true)).rejects.toThrow('response lost')
  expect(mocks.post).toHaveBeenCalledTimes(1)
  expect(await authenticateAccount(input,true)).toEqual({id:'already-created'})
 })
 it('does not treat an existing username with a wrong password as authenticated',async()=>{
  mocks.post.mockRejectedValueOnce(new ApiError(409,'USERNAME_TAKEN','exists','register-id'))
   .mockRejectedValueOnce(new ApiError(401,'INVALID_CREDENTIALS','incorrect','login-id'))
  await expect(authenticateAccount({username:'existing',password:'wrong-password'},true)).rejects.toMatchObject({status:409,code:'USERNAME_TAKEN'})
  expect(mocks.post.mock.calls.map(x=>x[0])).toEqual(['/auth/register','/auth/login'])
 })
 it('does not bypass registration validation or service errors by signing in',async()=>{
  mocks.post.mockRejectedValue(new ApiError(422,'VALIDATION_ERROR','invalid','request'))
  await expect(authenticateAccount({username:'invalid',password:'short'},true)).rejects.toMatchObject({status:422})
  expect(mocks.post).toHaveBeenCalledTimes(1)
 })
 it('keeps busy and rate-limit errors recoverable after an existing-username response',async()=>{
  mocks.post.mockRejectedValueOnce(new ApiError(409,'CONFLICT','exists','register-id'))
   .mockRejectedValueOnce(new ApiError(503,'SERVICE_BUSY','retry later','login-id'))
  await expect(authenticateAccount({username:'existing',password:'sample-password'},true)).rejects.toMatchObject({status:503,code:'SERVICE_BUSY'})
 })
 it('does not register when the user is on the login page',async()=>{
  mocks.post.mockResolvedValue({id:'signed-in'})
  expect(await authenticateAccount({username:'existing',password:'sample-password'})).toEqual({id:'signed-in'})
  expect(mocks.post.mock.calls.map(x=>x[0])).toEqual(['/auth/login'])
 })
})

describe('Student.vue auth form submission',()=>{
 async function actualHandler(){
  const {readFileSync}=await import('node:fs')
  const {parse}=await import('@vue/compiler-sfc')
  const ts=await import('typescript')
  const vm=await import('node:vm')
  const {descriptor}=parse(readFileSync(new URL('../src/Student.vue',import.meta.url),'utf8'))
  const ast=ts.createSourceFile('Student.ts',descriptor.scriptSetup!.content,ts.ScriptTarget.Latest,true)
  const fn=ast.statements.find(node=>ts.isFunctionDeclaration(node)&&node.name?.text==='submitAuth')
  if(!fn)throw new Error('Actual submitAuth handler missing')
  const code=ts.transpileModule(fn.getText(ast),{compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText
  const context=vm.createContext({
   busy:{value:false},authSubmitting:false,error:{value:''},path:{value:'/register'},
   form:{value:{username:'original-user',password:'original-password'}},
   route:{fullPath:'/register',query:{}},router:{push:vi.fn(async()=>{})},
   auth:{setUser:vi.fn()},localTarget:()=>'/my-courses',authenticateAccount,msg:vi.fn()
  })
  vm.runInContext(code,context)
  return context
 }
 it('keeps one auth submission in flight even if unrelated page loading clears busy',async()=>{
  let finish!:(value:any)=>void
  mocks.post.mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve})).mockResolvedValueOnce({id:'original-id'})
  const context=await actualHandler()
  const first=context.submitAuth()
  context.busy.value=false
  await context.submitAuth()
  expect(mocks.post).toHaveBeenCalledTimes(1)
  context.form.value.username='edited-user'
  finish({id:'original-id'});await first
  expect(mocks.post.mock.calls[1][1].username).toBe('original-user')
  expect(context.auth.setUser).toHaveBeenCalledWith({id:'original-id'})
  expect(context.authSubmitting).toBe(false)
 })
 it('does not force navigation back after the user has left the auth route',async()=>{
  let finish!:(value:any)=>void
  mocks.post.mockResolvedValueOnce({id:'original-id'}).mockImplementationOnce(()=>new Promise(resolve=>{finish=resolve}))
  const context=await actualHandler()
  const request=context.submitAuth()
  await vi.waitFor(()=>expect(finish).toBeTypeOf('function'))
  context.route.fullPath='/courses'
  finish({id:'original-id'});await request
  expect(context.router.push).not.toHaveBeenCalled()
  expect(context.auth.setUser).toHaveBeenCalledWith({id:'original-id'})
 })
})
