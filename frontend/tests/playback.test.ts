import {describe,it,expect,vi} from 'vitest'
import {initializePlayback} from '../src/playback'
describe('legitimate playback initialization',()=>{
 it('ends the lease if progress cannot be loaded',async()=>{const end=vi.fn().mockResolvedValue({ok:true});await expect(initializePlayback(async()=>({session_id:'lease'}),async()=>{throw new Error('offline')},end,()=>true)).rejects.toThrow('offline');expect(end).toHaveBeenCalledWith('lease')})
 it('does not install a lease returned after navigation',async()=>{const end=vi.fn().mockResolvedValue({ok:true}),progress=vi.fn();const value=await initializePlayback(async()=>({session_id:'old'}),progress,end,()=>false);expect(value).toBeNull();expect(progress).not.toHaveBeenCalled();expect(end).toHaveBeenCalledWith('old')})
 it('releases a lease if navigation changes during progress retrieval',async()=>{let current=true;const end=vi.fn().mockResolvedValue({ok:true});const value=await initializePlayback(async()=>({session_id:'old'}),async()=>{current=false;return {position_seconds:4}},end,()=>current);expect(value).toBeNull();expect(end).toHaveBeenCalledWith('old')})
 it('returns a valid grant with resume position when current',async()=>{const end=vi.fn();await expect(initializePlayback(async()=>({session_id:'valid'}),async()=>({position_seconds:17}),end,()=>true)).resolves.toEqual({grant:{session_id:'valid'},position:17});expect(end).not.toHaveBeenCalled()})
})
