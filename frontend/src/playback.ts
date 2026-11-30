/** A stale navigation must never install a new playback lease into the current view. */
export async function initializePlayback<T extends {session_id:string}>(create:()=>Promise<T>,readProgress:()=>Promise<{position_seconds:number}>,end:(id:string)=>Promise<unknown>,isCurrent:()=>boolean){
  const grant=await create()
  try{
    if(!isCurrent()){await end(grant.session_id);return null}
    const progress=await readProgress()
    if(!isCurrent()){await end(grant.session_id);return null}
    return {grant,position:progress.position_seconds}
  }catch(e){try{await end(grant.session_id)}catch{}throw e}
}
