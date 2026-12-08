import {describe,it,expect,vi,beforeEach} from 'vitest'
import {createPinia,setActivePinia} from 'pinia'
const mocks=vi.hoisted(()=>({api:vi.fn(),post:vi.fn()}))
vi.mock('../src/api',()=>({api:mocks.api,post:mocks.post,ApiError:class extends Error{constructor(public status:number){super('auth')}}}))
import {useAuth} from '../src/store'
beforeEach(()=>{setActivePinia(createPinia());vi.clearAllMocks();mocks.post.mockResolvedValue({ok:true})})
describe('authentication state races',()=>{
 it('does not clear a valid account on transient network failure',async()=>{const s=useAuth();s.user={id:'existing'};mocks.api.mockRejectedValue(new Error('offline'));await expect(s.load()).rejects.toThrow('offline');expect(s.user).toEqual({id:'existing'})})
 it('shares in-flight identity checks',async()=>{const s=useAuth();let resolve!:(v:any)=>void;mocks.api.mockReturnValue(new Promise(r=>{resolve=r}));const a=s.load(),b=s.load();expect(mocks.api).toHaveBeenCalledTimes(1);resolve({id:'current'});await Promise.all([a,b]);expect(s.user.id).toBe('current')})
 it('cannot restore stale account data after logout',async()=>{const s=useAuth();let resolve!:(v:any)=>void;mocks.api.mockReturnValue(new Promise(r=>{resolve=r}));const pending=s.load();await s.logout();resolve({id:'old-account'});await pending;expect(s.user).toBeNull()})
})

 it('clears a cached identity only when the server confirms the account is disabled',async()=>{
  const s=useAuth();s.user={id:'existing'}
  const error:any=new (await import('../src/api')).ApiError(403);error.code='ACCOUNT_DISABLED'
  mocks.api.mockRejectedValueOnce(error);await s.load();expect(s.user).toBeNull();expect(s.ready).toBe(true)
 })
