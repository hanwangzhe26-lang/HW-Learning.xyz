import type {InjectionKey,Ref} from 'vue'

export type OrderSource='manual'|'demo'
export const orderSourceKey:InjectionKey<Ref<OrderSource|''>>=Symbol('order-source')

// Source is deployment metadata, never an editable purchase-channel field.
export function orderSourceForEnvironment(environment:unknown):OrderSource|''{
  if(environment==='preview'||environment==='lan')return 'demo'
  if(environment==='local')return 'manual'
  return ''
}

export function yuanToCents(value:unknown):number{
  const text=String(value??'').trim()
  if(!/^\d+(\.\d{1,2})?$/.test(text))throw new Error('请输入有效金额，最多保留两位小数')
  const [yuan,fraction='']=text.split('.')
  const cents=Number(yuan)*100+Number(fraction.padEnd(2,'0'))
  if(!Number.isSafeInteger(cents)||cents>1_000_000_000_000)throw new Error('金额超出允许范围')
  return cents
}

export function orderPayload(form:any,source:OrderSource|'',mappings:any[]){
  if(!source)throw new Error('订单服务状态尚未确认，请重新检查后再保存')
  const mapping=mappings.find(m=>m.shop_id===form.shop_id&&m.external_sku===form.sku&&m.status==='active')
  if(!mapping)throw new Error('请先为所选店铺设置商品与课程的关联，再选择商品')
  const order=String(form.external_order_id||'').trim(),line=String(form.external_line_id||'').trim()
  if(!order||!line)throw new Error('请填写购买渠道中的订单编号和订单明细编号')
  return {shop_id:form.shop_id,external_order_id:order,source,items:[{
    external_line_id:line,sku:mapping.external_sku,quantity:1,amount:yuanToCents(form.amount_yuan)
  }]}
}

export const actionNames:Record<string,string>={
  'auth.register':'注册账号','auth.login':'登录账号','auth.logout':'退出登录',
  'auth.revoke_others':'退出其他会话','auth.password_changed':'修改密码',
  'course.create':'创建课程','course.update':'更新课程','lesson.create':'新增课时','lesson.update':'更新课时',
  'asset.upload':'视频入库','asset.upload.start':'开始上传视频','asset.upload.cancel':'取消视频上传',
  'asset.export':'访问视频原文件','asset.delete':'删除视频','user.status':'变更账号状态','user.roles':'变更账号角色',
  'shop.create':'添加店铺','mapping.create':'关联商品与课程','mapping.update':'更新商品关联',
  'order.create':'录入订单','order.verify':'核验付款','order.refund':'登记退款并撤权',
  'code.issue':'生成兑换码','code.void':'作废兑换码','code.redeem':'兑换课程',
  'entitlement.revoke':'撤销学习权限','play.create':'申请视频播放',
  'request.denied':'请求被拒绝','csrf.denied':'请求校验未通过','host.denied':'访问地址被拒绝'
}
