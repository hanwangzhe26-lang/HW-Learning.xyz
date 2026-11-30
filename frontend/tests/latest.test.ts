import {describe,it,expect,vi} from 'vitest'
import {LatestRequest,loadLatest} from '../src/latest'
function deferred<T>(){let resolve!:(value:T)=>void,reject!:(error:unknown)=>void;const promise=new Promise<T>((a,b)=>{resolve=a;reject=b});return {promise,resolve,reject}}
describe('admin asynchronous screen ownership',()=>{
 it('keeps the latest screen when the previous response finishes last',async()=>{const gate=new LatestRequest(),old=deferred<string>(),apply=vi.fn(),error=vi.fn(),finish=vi.fn();const pending=loadLatest(gate,()=>old.promise,apply,error,finish);await loadLatest(gate,async()=>'current orders',apply,error,finish);old.resolve('previous courses');await pending;expect(apply.mock.calls).toEqual([['current orders']]);expect(finish).toHaveBeenCalledTimes(1)})
 it('does not show an old screen failure over a successful new screen',async()=>{const gate=new LatestRequest(),old=deferred<string>(),apply=vi.fn(),error=vi.fn();const pending=loadLatest(gate,()=>old.promise,apply,error,()=>{});await loadLatest(gate,async()=>'new',apply,error,()=>{});old.reject(new Error('stale failure'));await pending;expect(error).not.toHaveBeenCalled()})
 it('discards responses after leaving the admin component',async()=>{const gate=new LatestRequest(),old=deferred<string>(),apply=vi.fn(),finish=vi.fn();const pending=loadLatest(gate,()=>old.promise,apply,vi.fn(),finish);gate.invalidate();old.resolve('late');await pending;expect(apply).not.toHaveBeenCalled();expect(finish).not.toHaveBeenCalled()})
 it('reports the current failure and completes its loading state',async()=>{const error=vi.fn(),finish=vi.fn();await loadLatest(new LatestRequest(),async()=>{throw new Error('offline')},vi.fn(),error,finish);expect(error).toHaveBeenCalledOnce();expect(finish).toHaveBeenCalledOnce()})
})
