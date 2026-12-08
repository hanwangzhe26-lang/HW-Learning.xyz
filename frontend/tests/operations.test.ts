import {describe,it,expect} from 'vitest'
import {orderPayload,orderSourceForEnvironment,yuanToCents} from '../src/operations'

const mappings=[
  {id:'one',shop_id:'shop-a',external_sku:'SKU-A',status:'active'},
  {id:'two',shop_id:'shop-b',external_sku:'SKU-B',status:'active'},
  {id:'three',shop_id:'shop-a',external_sku:'OLD',status:'disabled'}
]
const form={shop_id:'shop-a',external_order_id:' CHANNEL-123 ',external_line_id:' 1 ',sku:'SKU-A',amount_yuan:'99.90',source:'manual'}
describe('operator order entry',()=>{
  it('converts yuan exactly without rounding extra precision or accepting invalid money',()=>{
    expect(yuanToCents('99.90')).toBe(9990)
    expect(yuanToCents('0.29')).toBe(29)
    expect(yuanToCents('0')).toBe(0)
    expect(yuanToCents('10000000000')).toBe(1_000_000_000_000)
    for(const text of ['','-1','1.001','1e3','NaN','10000000000.01','Infinity'])expect(()=>yuanToCents(text)).toThrow()
  })
  it('uses deployment metadata rather than editable form source and preserves exact purchase identifiers',()=>{
    expect(orderPayload(form,'demo',mappings)).toEqual({shop_id:'shop-a',external_order_id:'CHANNEL-123',source:'demo',items:[{external_line_id:'1',sku:'SKU-A',quantity:1,amount:9990}]})
    expect(orderPayload(form,'manual',mappings).source).toBe('manual')
  })
  it('refuses a SKU belonging to another shop, a disabled mapping or a missing service state',()=>{
    for(const sku of ['SKU-B','OLD','unknown'])expect(()=>orderPayload({...form,sku},'demo',mappings)).toThrow('请先')
    expect(()=>orderPayload(form,'',mappings)).toThrow('状态尚未确认')
    expect(()=>orderPayload({...form,external_order_id:' '},'demo',mappings)).toThrow('订单编号')
  })
  it('does not default an unknown or failed environment probe to a real order source',()=>{
    expect(orderSourceForEnvironment('preview')).toBe('demo')
    expect(orderSourceForEnvironment('lan')).toBe('demo')
    expect(orderSourceForEnvironment('local')).toBe('manual')
    for(const value of [undefined,null,'','production'])expect(orderSourceForEnvironment(value)).toBe('')
  })
})

describe('actual Admin.vue order save handler',()=>{
  async function handler(form:any,source:string,mappings:any[]){
    const {readFileSync}=await import('node:fs'),{parse}=await import('@vue/compiler-sfc')
    const ts=await import('typescript'),vm=await import('node:vm')
    const {vi}=await import('vitest')
    const {descriptor}=parse(readFileSync(new URL('../src/Admin.vue',import.meta.url),'utf8'))
    const ast=ts.createSourceFile('Admin.ts',descriptor.scriptSetup!.content,ts.ScriptTarget.Latest,true)
    const fn=ast.statements.find(node=>ts.isFunctionDeclaration(node)&&node.name?.text==='submit')!
    const post=vi.fn(async()=>({})),err=vi.fn(),load=vi.fn(async()=>{})
    const context=vm.createContext({saving:{value:false},optionsBusy:{value:false},error:{value:''},form:{value:form},kind:{value:'orders'},orderSource:{value:source},mappings:{value:mappings},dialog:{value:true},uploadStage:{value:''},orderPayload,post,err,load,ElMessage:{success:vi.fn()},uploadController:undefined})
    vm.runInContext(ts.transpileModule(fn.getText(ast),{compilerOptions:{target:ts.ScriptTarget.ES2022}}).outputText,context)
    return {context,post,err,load}
  }
  it('submits the exact amount and deployment source through the real handler',async()=>{
    const {context,post,load}=await handler(form,'demo',mappings)
    await context.submit()
    expect(post).toHaveBeenCalledWith('/admin/orders',expect.objectContaining({source:'demo',items:[{external_line_id:'1',sku:'SKU-A',quantity:1,amount:9990}]}))
    expect(context.dialog.value).toBe(false)
    expect(load).toHaveBeenCalledOnce()
    expect(context.saving.value).toBe(false)
  })
  it('keeps the form open and does not create an order when the mapping or service state is invalid',async()=>{
    for(const source of ['','demo']){
      const {context,post,err}=await handler({...form,sku:'OLD'},source,mappings)
      await context.submit()
      expect(post).not.toHaveBeenCalled()
      expect(err).toHaveBeenCalledOnce()
      expect(context.dialog.value).toBe(true)
      expect(context.saving.value).toBe(false)
    }
  })
})
