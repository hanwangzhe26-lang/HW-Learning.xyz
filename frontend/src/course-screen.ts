export type CourseScreen='other'|'loading'|'unavailable'|'detail'|'player'

export function courseRouteKind(path:string):'detail'|'player'|'other'{
  if(/^\/courses\/[^/]+\/?$/.test(path))return 'detail'
  if(/^\/learn\/[^/]+\/[^/]+\/?$/.test(path))return 'player'
  return 'other'
}

export function courseScreen(path:string,loading:boolean,hasCourse:boolean):CourseScreen{
  const kind=courseRouteKind(path)
  if(kind==='other')return 'other'
  if(hasCourse)return kind
  return loading?'loading':'unavailable'
}
