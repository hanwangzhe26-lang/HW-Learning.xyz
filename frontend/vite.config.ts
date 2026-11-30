import {defineConfig,Plugin} from 'vite'
import vue from '@vitejs/plugin-vue'
function responsiveReview():Plugin{return {name:'local-responsive-review',apply:'serve',configureServer(server){server.middlewares.use('/__qa/responsive',(_req,res)=>{res.setHeader('Content-Type','text/html; charset=utf-8');res.setHeader('Cache-Control','no-store');res.end(`<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>HW Learning · 手机宽度验收</title><style>*{box-sizing:border-box}body{margin:0;padding:24px;background:#edf1ed;color:#254b37;font:15px system-ui,sans-serif}header{max-width:1000px;margin-bottom:20px}h1{font-size:22px;margin:0 0 10px}p{line-height:1.8;color:#607765}.screens{display:flex;gap:24px;align-items:flex-start;overflow:auto;padding-bottom:20px}.device{flex-shrink:0}label{display:flex;gap:10px;align-items:center;margin:8px 0 15px;font-weight:600}select{font:inherit;padding:8px;border:1px solid #c3d0c4;border-radius:6px;background:white}iframe{box-sizing:content-box;display:block;background:white;border:1px solid #b9cabb;border-radius:16px;box-shadow:0 8px 24px #24482d17}small{font-size:12px;font-weight:400}</style><header><h1>手机尺寸独立验收</h1><p>每个窗口加载实际应用与真实 API；没有替换业务数据。375px / 390px 指内部 CSS 视口。此开发工具不随生产构建发布。</p></header><div class="screens"><section class="device"><label>375 × 812 <select aria-label="375 页面" onchange="document.getElementById('phone375').src=this.value"><option value="/">首页</option><option value="/courses">课程列表</option><option value="/redeem">课程兑换</option><option value="/my-courses">我的课程</option><option value="/account">个人中心</option><option value="/login">登录</option><option value="/register">注册</option><option value="/admin">运营后台</option></select></label><div style="display:flex;gap:6px;margin-bottom:10px"><input aria-label="375 路径" id="path375" value="/" style="width:240px;padding:8px;font:14px system-ui"><button onclick="let v=document.getElementById('path375').value;if(v.startsWith('/')&&!v.startsWith('//')&&!v.includes(String.fromCharCode(92)))document.getElementById('phone375').src=v" style="padding:8px">打开路径</button></div><iframe id="phone375" title="375px 学习平台" width="375" height="812" src="/"></iframe></section><section class="device"><label>390 × 844 <select aria-label="390 页面" onchange="document.getElementById('phone390').src=this.value"><option value="/">首页</option><option value="/courses">课程列表</option><option value="/redeem">课程兑换</option><option value="/my-courses">我的课程</option><option value="/account">个人中心</option><option value="/login">登录</option><option value="/register">注册</option><option value="/admin">运营后台</option></select></label><label>验收视口宽度 <select aria-label="右侧视口宽度" onchange="document.getElementById('phone390').width=this.value"><option value="390">390px 手机</option><option value="1440">1440px 桌面</option></select></label><iframe id="phone390" title="390px 学习平台" width="390" height="844" src="/"></iframe></section></div></html>`)})}}}
export default defineConfig({
  plugins:[vue(),responsiveReview()],
  server:{
    host:'127.0.0.1',allowedHosts:['localhost','127.0.0.1'],
    proxy:{
      '/api':{
        target:'http://127.0.0.1:8000',
        configure(proxy){proxy.on('proxyReq',(outgoing,req)=>{
          outgoing.setHeader('X-Forwarded-For',req.socket.remoteAddress||'127.0.0.1')
        })}
      }
    }
  }
})
