import {describe,it,expect} from 'vitest'
import {parse} from '@vue/compiler-sfc'
import {parse as parseTemplate,NodeTypes} from '@vue/compiler-dom'
import {readFileSync} from 'node:fs'

function hasClass(node:any,name:string){return node.props?.some((p:any)=>p.type===NodeTypes.ATTRIBUTE&&p.name==='class'&&p.value?.content.split(/\s+/).includes(name))}
function find(node:any,test:(n:any)=>boolean):any{
  if(test(node))return node
  for(const child of node.children||[]){const found=find(child,test);if(found)return found}
}
describe('long editor form accessibility',()=>{
  it('keeps native submit and cancel controls in an action footer outside the scrolling fields',()=>{
    const source=readFileSync(new URL('../src/Admin.vue',import.meta.url),'utf8')
    const {descriptor}=parse(source)
    const template=parseTemplate(descriptor.template!.content)
    const form=find(template,n=>n.tag==='form'&&hasClass(n,'admin-form'))
    const fields=find(form,n=>hasClass(n,'admin-form-fields'))
    const footer=find(form,n=>hasClass(n,'admin-form-actions'))
    expect(fields).toBeTruthy();expect(footer).toBeTruthy()
    expect(form.children).toContain(fields);expect(form.children).toContain(footer)
    expect(find(fields,n=>n===footer)).toBeUndefined()
    const submit=find(footer,n=>n.tag==='button'&&n.props.some((p:any)=>p.name==='type'&&p.value?.content==='submit'))
    const cancel=find(footer,n=>n.tag==='button'&&n.props.some((p:any)=>p.name==='type'&&p.value?.content==='button'))
    expect(submit).toBeTruthy();expect(cancel).toBeTruthy()
  })
})
