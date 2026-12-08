import {defineStore} from 'pinia'
import {ref} from 'vue'
import {api,post,ApiError} from './api'
export const useAuth=defineStore('auth',()=>{
  const user=ref<any>(null),ready=ref(false)
  let pending:Promise<void>|null=null,generation=0
  function setUser(value:any){generation++;user.value=value;ready.value=true}
  function load():Promise<void>{
    if(pending)return pending
    const current=generation
    pending=(async()=>{
      try{const value=await api('/auth/me');if(current===generation){user.value=value;ready.value=true}}
      catch(e){
        if(current!==generation)return
        if(e instanceof ApiError&&(e.status===401||e.code==='ACCOUNT_DISABLED')){user.value=null;ready.value=true;return}
        throw e
      }
    })().finally(()=>{pending=null})
    return pending
  }
  async function logout(){await post('/auth/logout');setUser(null)}
  return {user,ready,load,logout,setUser}
})
