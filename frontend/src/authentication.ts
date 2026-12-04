import {ApiError,post} from './api'

export async function authenticateAccount(input:{username:string,password:string},register=false){
  // Snapshot both fields before the first request; never read a mutable form after await.
  const credentials={username:input.username,password:input.password}
  let conflict:ApiError|undefined
  if(register){
    try{await post('/auth/register',credentials)}
    catch(error){
      // A previous registration may have committed even if its response was lost.
      // Authenticate with the supplied password; never overwrite an existing account.
      if(error instanceof ApiError&&error.status===409&&['USERNAME_TAKEN','CONFLICT'].includes(error.code))conflict=error
      else throw error
    }
  }
  try{return await post('/auth/login',credentials)}
  catch(error){
    if(conflict&&error instanceof ApiError&&error.status===401)
      throw new ApiError(409,'USERNAME_TAKEN','该账号已存在，请检查密码或前往登录。忘记密码请联系课程运营人员。',conflict.requestId)
    throw error
  }
}
