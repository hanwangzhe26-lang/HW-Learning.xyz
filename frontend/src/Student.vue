<script setup lang="ts">
import BrandLogo from './BrandLogo.vue'
import {initializePlayback} from './playback'
import {authenticateAccount} from './authentication'
import {courseRouteKind,courseScreen} from './course-screen'
import {ref,computed,watch,onMounted,onBeforeUnmount,nextTick} from 'vue'
import {isContentPath,needsAccount,readContent,playerUpdate,startContentSync} from './content-sync'
import {useRoute,useRouter} from 'vue-router'
import {BookOpen,Ticket,LayoutGrid,UserRound,ArrowUpRight,Play,ShieldCheck,Clock,Check,LogOut,GraduationCap,Menu,X} from 'lucide-vue-next'
import {ElMessage,ElMessageBox} from 'element-plus'
import {api,post,localTarget,ApiError} from './api'
import {useAuth} from './store'
const route=useRoute(),router=useRouter(),auth=useAuth()
const list=ref<any[]>([]),course=ref<any>(null),sessions=ref<any[]>([]),busy=ref(false),error=ref(''),query=ref(''),code=ref(''),result=ref<any>(null),grant=ref<any>(null),video=ref<HTMLVideoElement|null>(null),saved=ref(0),mobile=ref(false),page=ref(1),total=ref(0)
const form=ref({username:'',password:''}),pw=ref({old_password:'',new_password:''})
let timer:ReturnType<typeof setInterval>|undefined;let savedAt=0;let loadEpoch=0;let playbackBusy=false;let authSubmitting=false
const refreshing=ref(false),lastSynced=ref<number|null>(null),syncError=ref(''),contentNotice=ref('')
let liveSync:ReturnType<typeof startContentSync>|undefined,listQuery='',readError=''
const syncTime=computed(()=>lastSynced.value?new Date(lastSynced.value).toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',second:'2-digit'}):'')
const path=computed(()=>route.path),isAuth=computed(()=>['/login','/register'].includes(path.value)),isLearn=computed(()=>courseRouteKind(path.value)==='player'),isMine=computed(()=>path.value==='/my-courses'),isDetail=computed(()=>courseRouteKind(path.value)==='detail'),title=computed(()=>isMine.value?'我的课程':path.value==='/courses'?'探索课程':'学习中心')
const courseView=computed(()=>courseScreen(path.value,busy.value,!!course.value))
const lesson=computed(()=>course.value?.lessons?.find((x:any)=>x.id===path.value.split('/')[3]))
const completion=(c:any)=>{if(!c.lessons?.length)return 0;return Math.round(100*(c.progress||[]).filter((x:any)=>x.completed).length/c.lessons.length)}
function closeNavigation(event:MouseEvent){if((event.target as Element).closest('a'))mobile.value=false}
function msg(e:any){error.value=e.message+(e.requestId?' · 请求 '+e.requestId.slice(0,8):'')}
async function logout(){try{await auth.logout();router.push('/login')}catch(e){msg(e)}}
async function stop(){
 if(timer)clearInterval(timer);timer=undefined
 const old=grant.value;grant.value=null;video.value?.pause()
 if(old)try{await post('/play-sessions/'+old.session_id+'/end')}catch{}
}
function applyList(data:any){list.value=data.items;total.value=data.total;page.value=data.page}
function playerNotice(action:string){return action==='video-changed'?'本课时视频已更新，请重新开始播放。':action==='lesson-unavailable'?'当前课时已调整，请从最新课程目录选择课时。':action==='no-access'?'当前账号的学习权限已变更，请返回我的课程核对。':''}
async function load(){
 const epoch=++loadEpoch,requestedPath=route.path,requestedPage=page.value,requestedQuery=query.value
 const current=()=>epoch===loadEpoch&&requestedPath===route.path
 error.value='';readError='';syncError.value='';contentNotice.value='';result.value=null;course.value=null;list.value=[];sessions.value=[];lastSynced.value=null;refreshing.value=false;busy.value=true;mobile.value=false
 await stop();if(!current())return
 try{
  if(!auth.ready)await auth.load()
  if(!current())return
  if(needsAccount(requestedPath)&&!auth.user){router.replace('/login?next='+encodeURIComponent(requestedPath));return}
  const userId=auth.user?.id
  const data=await readContent(requestedPath,userId,requestedPage,requestedQuery,api)
  if(!current()||userId!==auth.user?.id)return
  if(data.kind==='list'){applyList(data);listQuery=requestedQuery}
  else if(data.kind==='account')sessions.value=data.sessions
  else if(data.kind==='course'){
   course.value=data.course
   if(courseRouteKind(requestedPath)==='player'){
    const action=playerUpdate(null,data.course,requestedPath.split('/')[3],null)
    if(action==='preserve')await begin(false,epoch)
    else contentNotice.value=playerNotice(action)
   }
  }
  if(current())lastSynced.value=Date.now()
 }catch(e){if(current()){msg(e);readError=error.value}}finally{if(current())busy.value=false}
}
async function refreshPage(){
 if(busy.value||isAuth.value)return
 const epoch=loadEpoch,requestedPath=route.path,requestedPage=page.value,requestedQuery=listQuery
 const current=()=>epoch===loadEpoch&&requestedPath===route.path
 refreshing.value=true
 try{
  const previousUserId=auth.user?.id
  await auth.load()
  if(!current())return
  const userId=auth.user?.id
  if(previousUserId!==userId){
   const ending=stop();course.value=null;list.value=[];sessions.value=[];result.value=null;code.value='';pw.value={old_password:'',new_password:''};lastSynced.value=null
   await ending;if(!current())return
  }
  if(needsAccount(requestedPath)&&!auth.user){router.replace('/login?next='+encodeURIComponent(requestedPath));return}
  const data=await readContent(requestedPath,userId,requestedPage,requestedQuery,api)
  if(!current()||userId!==auth.user?.id)return
  if(data.kind==='list')applyList(data)
  else if(data.kind==='account')sessions.value=data.sessions
  else if(data.kind==='course'){
   const action=courseRouteKind(requestedPath)==='player'?playerUpdate(course.value,data.course,requestedPath.split('/')[3],grant.value):'preserve'
   if(action!=='preserve'){
    const ending=stop();course.value=data.course;contentNotice.value=playerNotice(action)
    await ending;if(!current())return
   }else{course.value=data.course;contentNotice.value=''}
  }
  if(error.value===readError)error.value=''
  readError='';syncError.value='';lastSynced.value=Date.now()
 }catch(e){
  if(!current())return
  if(e instanceof ApiError&&[401,403,404].includes(e.status)){
   const ending=stop();course.value=null;list.value=[];sessions.value=[];result.value=null
   if(e.status===401||e.code==='ACCOUNT_DISABLED'){
    auth.setUser(null)
    if(needsAccount(requestedPath))router.replace('/login?next='+encodeURIComponent(requestedPath))
   }
   await ending;if(!current())return
  }
  syncError.value='暂未获取最新内容：'+(e instanceof Error?e.message:'请检查网络后重试')
 }finally{if(current())refreshing.value=false}
}
function refreshNow(){return liveSync?.request()}
onMounted(()=>{liveSync=startContentSync({run:refreshPage,canRefresh:()=>!busy.value&&isContentPath(route.path),onError:e=>{syncError.value=e instanceof Error?e.message:'内容更新失败，请重试'},window,document,visible:()=>document.visibilityState!=='hidden'})})
watch(()=>route.fullPath,()=>{page.value=1;load()},{immediate:true})
async function submitAuth(){
 if(busy.value||authSubmitting)return
 authSubmitting=true;busy.value=true;error.value=''
 const requestedRoute=route.fullPath,target=localTarget(route.query.next),register=path.value==='/register'
 try{
  const user=await authenticateAccount(form.value,register)
  auth.setUser(user)
  if(route.fullPath===requestedRoute)await router.push(target)
 }catch(e){msg(e)}finally{authSubmitting=false;busy.value=false}
}
async function redeem(){if(busy.value)return;busy.value=true;error.value='';try{result.value=await post('/redeem',{code:code.value});code.value='';ElMessage.success('课程兑换成功')}catch(e){if(e instanceof ApiError&&e.code==='ALREADY_REDEEMED_BY_YOU'){code.value='';ElMessage.info(e.message);await router.push('/my-courses')}else msg(e)}finally{busy.value=false}}
async function begin(replace:boolean,epoch=loadEpoch){
 if(playbackBusy||epoch!==loadEpoch)return
 const l=lesson.value;if(!l)return
 playbackBusy=true;error.value=''
 const current=()=>epoch===loadEpoch&&lesson.value?.id===l.id
 try{
  const initialized=await initializePlayback(()=>post('/lessons/'+l.id+'/play-sessions',{replace_existing:replace}),()=>api('/lessons/'+l.id+'/progress'),id=>post('/play-sessions/'+id+'/end'),current)
  if(!initialized||!current())return
  grant.value=initialized.grant;saved.value=initialized.position;savedAt=0;await nextTick()
  const sessionId=initialized.grant.session_id
  timer=setInterval(async()=>{
    if(!current()||grant.value?.session_id!==sessionId)return
    try{await post('/play-sessions/'+sessionId+'/heartbeat')}
    catch(e){if(current()&&grant.value?.session_id===sessionId){grant.value=null;video.value?.pause();if(timer)clearInterval(timer);msg(e);void liveSync?.request()}}
  },30000)
 }catch(e){
  if(!current())return
  if(e instanceof ApiError&&e.code==='PLAY_CONFLICT'){
    try{await ElMessageBox.confirm(e.message,'结束旧播放会话？',{confirmButtonText:'结束旧会话并播放',cancelButtonText:'取消'});playbackBusy=false;if(current())await begin(true,epoch)}catch{if(current())msg(e)}
  }else msg(e)
 }finally{playbackBusy=false}
}
async function progress(force=false,event?:Event){
 const v=video.value,l=lesson.value,g=grant.value,epoch=loadEpoch
 if(!v||!l||!g||(event&&event.target!==v))return
 if(!force&&Date.now()-savedAt<5000)return
 savedAt=Date.now();const position=Math.floor(v.currentTime)
 const current=()=>epoch===loadEpoch&&lesson.value?.id===l.id&&grant.value?.session_id===g.session_id
 try{const data=await api('/lessons/'+l.id+'/progress',{method:'PUT',body:JSON.stringify({position_seconds:position})});if(current())saved.value=data.position_seconds??position}
 catch(e){if(current()){v.pause();msg(e)}}
}
function metadata(event:Event){const v=event.target as HTMLVideoElement;if(v!==video.value||!grant.value)return;v.currentTime=Number.isFinite(v.duration)?Math.min(saved.value,v.duration):saved.value}
function mediaError(event:Event){if(event.target!==video.value||!grant.value)return;error.value='视频暂时无法加载，请刷新页面后重试，或联系课程客服';void liveSync?.request()}
function learn(c:any){if(c.lessons?.length)router.push('/learn/'+c.id+'/'+c.lessons[0].id);else error.value='这门课程暂时没有可学习的课时，请联系课程运营人员'}
async function changePassword(){if(busy.value)return;busy.value=true;try{await post('/auth/password/change',pw.value);auth.setUser(null);ElMessage.success('密码已更新，请重新登录');router.push('/login')}catch(e){msg(e)}finally{busy.value=false}}
async function others(){try{await post('/auth/sessions/revoke-others');sessions.value=await api('/auth/sessions');ElMessage.success('其他登录会话已退出')}catch(e){msg(e)}}
onBeforeUnmount(()=>{loadEpoch++;liveSync?.dispose();void stop()})
</script>
<template>
<div class="student-shell" @keydown.esc="mobile=false">
<header class="topbar"><RouterLink to="/" class="brand"><BrandLogo/></RouterLink><nav id="student-navigation" :class="{open:mobile}" @keydown.esc="mobile=false" @click="closeNavigation"><RouterLink to="/my-courses"><LayoutGrid :size="17"/>我的课程</RouterLink><RouterLink to="/courses"><BookOpen :size="17"/>探索课程</RouterLink><RouterLink to="/redeem"><Ticket :size="17"/>课程兑换</RouterLink></nav><div class="userbar"><RouterLink v-if="auth.user?.roles.length" to="/admin" class="admin-link">运营后台</RouterLink><RouterLink v-if="auth.user" to="/account" class="avatar-link"><span class="avatar">{{auth.user.username[0].toUpperCase()}}</span><span class="username">{{auth.user.public_code}}</span></RouterLink><RouterLink v-else to="/login" class="button small">登录 / 注册</RouterLink><button class="icon-button mobile-toggle" :aria-expanded="mobile" aria-controls="student-navigation" aria-label="切换导航" @click="mobile=!mobile"><Menu/></button></div></header>
<main :class="['student-main',{'auth-main':isAuth}]">
<div v-if="!isAuth&&isContentPath(path)" class="content-sync-bar" data-content-sync="automatic-30s"><span>{{refreshing?'正在检查内容更新…':lastSynced?'内容更新于 '+syncTime:'课程内容与账号信息'}}</span><button type="button" class="text-button" :disabled="busy||refreshing" @click="refreshNow">{{refreshing?'更新中…':'刷新内容'}}</button></div>
<div v-if="syncError" role="alert" class="error-banner">{{syncError}}<button type="button" :disabled="busy||refreshing" @click="refreshNow">重试更新</button></div>
<p v-if="contentNotice" class="content-update-notice" role="status">{{contentNotice}}</p>
<div v-if="error" role="alert" class="error-banner">{{error}}<button @click="load">重新加载</button></div>
<div v-if="busy&&!isAuth&&courseView!=='loading'" class="loading" aria-live="polite">正在加载课程…</div>
<template v-if="isAuth">
<section class="auth-layout"><div class="auth-story"><span class="eyebrow">弘文寰宇 · 数字学习空间</span><h1>把每一次学习，<br>变成下一步的底气。</h1><p>竞赛、表达与职业成长。<br>属于你的课程，在这里持续积累。</p><div class="abstract-books" aria-hidden="true"><div><span>学以致用</span></div><div><span>知行合一</span></div><div><span>不断生长</span></div></div></div><form class="auth-card" @submit.prevent="submitAuth"><span class="eyebrow">WELCOME TO HW LEARNING</span><h2>{{path==='/register'?'创建你的学习账号':'欢迎回到学习中心'}}</h2><p class="muted">{{path==='/register'?'注册后即可兑换已购买的课程':'登录，继续你的成长旅程'}}</p><label>登录账号<input v-model="form.username" :disabled="busy" required minlength="3" maxlength="160" autocomplete="username" pattern="[a-zA-Z0-9_@.\-]+" placeholder="用户名或邮箱，至少 3 位"><span v-if="path==='/register'" class="field-hint">支持字母、数字、下划线、短横线、@ 和英文句点。邮箱仅作为登录名，不进行邮件验证。</span></label><label>密码<input v-model="form.password" :disabled="busy" required type="password" minlength="6" maxlength="128" :autocomplete="path==='/register'?'new-password':'current-password'" placeholder="至少 6 位字符"></label><button class="primary full" :disabled="busy">{{busy?'正在处理…':path==='/register'?'注册并登录':'登录学习中心'}}</button><p class="muted">{{path==='/register'?'已有账号？':'还没有账号？'}} <RouterLink :to="path==='/register'?'/login':'/register'">{{path==='/register'?'前往登录':'创建账号'}}</RouterLink></p><p class="small-note">请妥善保管账号与密码。暂不支持自助找回密码，请妥善保存。</p></form></section>
</template>
<template v-else-if="courseView==='loading'"><section class="panel empty" role="status" aria-live="polite"><BookOpen :size="40"/><h1>{{isLearn?'正在准备播放页面':'正在加载课程'}}</h1><p>正在读取课程信息并核验学习权限，请稍候。</p></section></template>
<template v-else-if="courseView==='unavailable'"><section class="panel empty"><BookOpen :size="40"/><h1>课程暂时无法打开</h1><p>{{error?'请根据上方提示重试，或联系课程运营人员。':'课程信息尚未成功加载，请重新加载。'}}</p><button class="primary" @click="load">重新加载课程</button><RouterLink to="/my-courses" class="text-button">返回我的课程</RouterLink></section></template>
<template v-else-if="path==='/'||path==='/courses'||isMine">
<div class="page-heading"><div><div class="eyebrow">YOUR SPACE TO GROW</div><h1>{{isMine?'每一份积累，都在这里。':path==='/courses'?'从感兴趣，到真正掌握。':'学习有方向，成长有回响。'}}</h1><p>{{isMine?'回到熟悉的课程，继续今天的进步。':'面向大学生的竞赛实战与职业能力课程。'}}</p></div><RouterLink to="/redeem" class="button outline"><Ticket :size="18"/>兑换我的课程</RouterLink></div>
<section class="feature-banner" :class="{'compact-learning':isMine}"><div class="banner-copy"><span class="tag light">{{isMine?'弘文寰宇 · 学习中心':'HW LEARNING · 实践与成长'}}</span><h2>让知识，<br>成为你能用的能力。</h2><p>从一份竞赛作品开始，<br>把学到的东西，变成拿得出手的成果。</p><RouterLink :to="isMine?'/courses':'/my-courses'" class="button white">{{isMine?'发现更多课程':'进入我的课程'}}</RouterLink></div><div class="banner-art" aria-hidden="true"><span class="art-orbit"></span><div class="art-sheet sheet-back"></div><div class="art-sheet sheet-front"><span class="art-mini">HW / GROWTH NOTES</span><BrandLogo emblem/><strong>学有所获<br>行有所成</strong><span class="art-line"></span><small>每一步，都算数。</small></div><span class="art-dot"></span><span class="art-cross">✳</span></div></section>
<div class="section-heading"><div class="tabs"><span class="active tab-label">{{isMine?'已开通课程':'全部课程'}} <span>{{total}}</span></span></div><form v-if="!isMine" @submit.prevent="page=1;load()" class="search"><input v-model="query" maxlength="160" placeholder="搜索课程" aria-label="搜索课程"><button>搜索</button></form><span v-else class="muted">按课程自由安排学习节奏</span></div>
<div v-if="!list.length&&!busy" class="empty"><BookOpen :size="40"/><h3>{{isMine?'你的学习旅程，即将开始':query?'未找到匹配课程':'课程正在准备中'}}</h3><p>{{isMine?'获得兑换码后，在这里开通属于你的课程。':query?'试试其他关键词，或清空搜索查看全部课程。':'更多课程即将上线，敬请期待。'}}</p><RouterLink to="/redeem" class="button primary">兑换课程</RouterLink></div>
<div class="course-grid"><article v-for="c in list" :key="c.id" class="course-card"><RouterLink :to="'/courses/'+c.id" class="cover" :class="c.code.includes('PPT')?'cover-peach':c.code.includes('XC')?'cover-green':'cover-blue'"><img v-if="c.cover" :src="c.cover" :alt="c.title"><template v-else><span class="cover-code">HW LEARNING / {{c.code}}</span><strong>{{c.title}}</strong><BookOpen :size="62" :stroke-width="1"/></template><span class="cover-type">{{isMine?'已授权':'实战课程'}}</span></RouterLink><div class="course-info"><span class="category">能力成长 · 实践课程</span><h3><RouterLink :to="'/courses/'+c.id">{{c.title}}</RouterLink></h3><p>{{c.description}}</p><div class="course-meta"><span><BookOpen :size="14"/>{{c.lessons.length}} 课时</span><span><Clock :size="14"/>{{Math.ceil(c.lessons.reduce((a:number,l:any)=>a+l.duration,0)/60)}} 分钟</span><span v-if="isMine">已授权</span></div><template v-if="isMine"><div class="progress-track"><span :style="{width:completion(c)+'%'}"></span></div><div class="course-bottom"><small>已完成 {{completion(c)}}%</small><button class="text-button" @click="learn(c)"><Play :size="14"/>继续学习</button></div></template><div v-else class="course-bottom"><span class="small-note">兑换开通 · 专属学习</span><RouterLink :to="'/courses/'+c.id" class="text-button">查看课程</RouterLink></div></div></article></div>
<div v-if="!isMine&&total>12" class="pagination"><button :disabled="page===1" @click="page--;load()">上一页</button><span>{{page}}</span><button :disabled="page*12>=total" @click="page++;load()">下一页</button></div>
<aside class="help-strip"><span class="help-icon"><Ticket :size="25"/></span><div><h3>已购买课程？让学习从这里开始。</h3><p>输入购买渠道提供的课程兑换码，课程将绑定到当前账号。</p></div><RouterLink to="/redeem" class="text-button">前往兑换</RouterLink></aside>
</template>
<template v-else-if="courseView==='detail'&&course"><div class="breadcrumb"><RouterLink to="/courses">探索课程</RouterLink> / 课程详情</div><section class="detail-hero"><div><span class="eyebrow">HW LEARNING / {{course.code}}</span><h1>{{course.title}}</h1><p>{{course.description}}</p><p class="muted">{{course.lessons.length}} 课时 · 个人学习</p><button v-if="course.owned" class="primary" @click="learn(course)">开始学习</button><RouterLink v-else to="/redeem" class="button primary">兑换开通课程</RouterLink></div><div class="detail-illustration"><GraduationCap :size="110" :stroke-width=".8"/><span>{{course.owned?'已开通学习权限':'使用兑换码开通课程'}}</span></div></section><section class="panel"><h2>课程目录</h2><div v-for="(l,i) in course.lessons" :key="l.id" class="lesson-row"><span class="lesson-num">{{String(i+1).padStart(2,'0')}}</span><strong>{{l.title}}</strong><span class="muted">{{Math.ceil(l.duration/60)}} 分钟</span><button v-if="course.owned" class="text-button" @click="router.push('/learn/'+course.id+'/'+l.id)">学习</button><ShieldCheck v-else :size="18"/></div><p v-if="!course.lessons.length" class="muted">课时正在准备中</p></section></template>
<template v-else-if="path==='/redeem'"><div class="redeem-layout"><section class="redeem-intro"><span class="eyebrow">UNLOCK YOUR NEXT CHAPTER</span><h1>下一段成长，<br>从这里开启。</h1><p>你已经迈出重要的一步。<br>用一枚兑换码，把新的能力带进学习日常。</p><div class="redeem-tile"><Ticket :size="70" :stroke-width="1"/><span>一人一码 · 个人学习</span></div></section><form class="panel redeem-form" @submit.prevent="redeem"><span class="tag">课程授权</span><h2>兑换我的课程</h2><p class="muted">输入购买后由购买渠道提供的课程兑换码。</p><label>当前账号<div class="account-preview"><span class="avatar">{{auth.user?.username[0]}}</span><div><strong>{{auth.user?.username}}</strong><small>学员编号 {{auth.user?.public_code}}</small></div></div></label><label>课程兑换码<input v-model="code" required minlength="10" maxlength="160" placeholder="HW-XXXXX-XXXXX-…" autocomplete="off"></label><p class="small-note">兑换后将绑定当前账号。请确认账号后再操作。</p><button class="primary full" :disabled="busy">{{busy?'核验中…':'确认兑换'}}</button><div v-if="result" role="status" class="success-box"><Check :size="20"/>兑换成功！<RouterLink :to="'/courses/'+result.course_id">查看课程</RouterLink></div><div class="form-help"><h4>找不到兑换码？</h4><p>请联系购买渠道的客服或课程运营人员获取兑换码。</p></div></form></div></template>
<template v-else-if="courseView==='player'&&course"><div class="breadcrumb"><RouterLink to="/my-courses">我的课程</RouterLink> / {{course.title}}</div><div class="learn-heading"><h1>{{lesson?.title||'课时已调整'}}</h1><span class="tag">个人学习</span></div><div class="learn-layout"><section><div class="video-wrap"><video v-if="grant" ref="video" :src="grant.media_url" controls playsinline controlslist="nodownload" @loadedmetadata="metadata" @timeupdate="progress(false,$event)" @pause="progress(true,$event)" @ended="progress(true,$event)" @error="mediaError"/><div v-else class="video-empty"><ShieldCheck :size="45"/><p>{{!lesson?'请从最新课程目录选择课时。':course.owned===false?'当前账号暂无本课程的学习权限。':'播放前将核验当前账号的学习权限'}}</p><button v-if="lesson&&course.owned!==false" class="primary" @click="begin(false)">开始播放</button><RouterLink v-else :to="!lesson?'/courses/'+course.id:'/my-courses'" class="button primary">{{!lesson?'查看最新课程目录':'返回我的课程'}}</RouterLink></div><span v-if="grant" class="watermark">{{grant.watermark}}</span></div><div class="play-notes"><span><Check :size="16"/>已保存进度： {{saved}} 秒</span><span>课程仅限当前账号学习</span></div><div class="panel"><h3>学以致用，让每一次进步可见。</h3><p class="muted">{{course.description}}</p><p class="small-note">请合理安排学习时间。如遇播放问题，请联系课程运营人员。</p></div></section><aside class="panel chapter-list"><h3>课程目录 <span>{{course.lessons.length}} 课时</span></h3><button v-for="(l,i) in course.lessons" :key="l.id" :class="{selected:l.id===lesson?.id}" @click="router.push('/learn/'+course.id+'/'+l.id)"><span>{{String(i+1).padStart(2,'0')}}</span><div>{{l.title}}<small>{{Math.ceil(l.duration/60)}} 分钟</small></div><Play :size="14"/></button></aside></div></template>
<template v-else-if="path==='/account'"><div class="page-heading"><div><span class="eyebrow">YOUR ACCOUNT</span><h1>个人中心</h1><p>查看账号信息、管理登录记录和密码。</p></div><button class="outline" @click="logout"><LogOut :size="16"/>退出登录</button></div><div class="account-grid"><section class="panel"><span class="avatar large">{{auth.user?.username[0].toUpperCase()}}</span><h2>{{auth.user?.username}}</h2><p>学员编号 {{auth.user?.public_code}}</p><p class="muted">个人学习账号</p><button class="outline" @click="others">退出其他设备</button><h3>登录记录</h3><div v-for="s in sessions" :key="s.id" class="session-row"><ShieldCheck :size="18"/><div>{{s.current?'当前设备':'其他登录记录'}}<small>最近活动：{{new Date(s.last_seen_at).toLocaleString()}}</small></div><span v-if="s.current" class="tag">当前</span></div></section><form class="panel" @submit.prevent="changePassword"><h2>修改密码</h2><p class="muted">修改后需要使用新密码重新登录，其他设备也会退出。</p><label>当前密码<input v-model="pw.old_password" type="password" required autocomplete="current-password"></label><label>新密码<input v-model="pw.new_password" type="password" minlength="6" required autocomplete="new-password" placeholder="至少 6 位字符"></label><button class="primary" :disabled="busy">保存新密码</button></form></div></template>
<template v-else><section class="empty"><h1>页面不存在</h1><RouterLink to="/">返回学习中心</RouterLink></section></template>
</main><nav v-if="!isAuth" class="mobile-bottom-nav" aria-label="学员手机导航"><RouterLink to="/my-courses"><LayoutGrid :size="20"/><span>我的课程</span></RouterLink><RouterLink to="/courses"><BookOpen :size="20"/><span>探索课程</span></RouterLink><RouterLink to="/redeem"><Ticket :size="20"/><span>兑换课程</span></RouterLink><RouterLink to="/account"><UserRound :size="20"/><span>个人中心</span></RouterLink></nav><footer class="footer"><div class="footer-brand"><BrandLogo compact/><span>让成长，有迹可循。</span></div><span>HW Learning · 弘文寰宇学习平台</span><span><ShieldCheck :size="14"/>课程仅供本人授权学习</span></footer>
</div>
</template>
