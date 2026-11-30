/** Prevent a response from a previous screen/search from replacing the current state. */
export class LatestRequest {
  private revision=0
  start(){const revision=++this.revision;return ()=>revision===this.revision}
  invalidate(){this.revision++}
}
export async function loadLatest<T>(gate:LatestRequest,request:()=>Promise<T>,apply:(value:T)=>void,reject:(error:unknown)=>void,finish:()=>void){
  const current=gate.start()
  try{const value=await request();if(current())apply(value)}
  catch(error){if(current())reject(error)}
  finally{if(current())finish()}
}
