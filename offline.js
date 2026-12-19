function project(q){
 const counts=new Map(),v=Array(demo.vectors[1].length).fill(0)
 for(const k of tokens(q))counts.set(k,(counts.get(k)||0)+1)
 for(const [k,n] of counts)if(Object.hasOwn(demo.terms,k))
  demo.terms[k].forEach((a,i)=>v[i]+=a*(1+Math.log(n)))
 const length=Math.hypot(...v)
 return v.map(a=>length<1e-10?0:a/length)
}
const local={events:[],docs:[{id:'hotel',name:'Hotel operations handbook',chunks:40,kind:'Sample'},{id:'help',name:'LaunchDesk user guide',chunks:5,kind:'Guide'}],mode:'Offline demo'}
function tokens(text){return (text.toLowerCase().match(/[\p{L}\p{N}_]+/gu)||[]).filter(t=>t.length>1&&!demo.stop.includes(t)).map(t=>t.length>4?t.replace(/s+$/,''):t)}
function vec(text){const w=tokens(text),m=new Map();for(const k of w.concat(w.slice(1).map((b,i)=>w[i]+' '+b)))m.set(k,(m.get(k)||0)+1);return m}
const articles=demo.articles.map(x=>({doc:'hotel',page:x.id,heading:x.title,text:x.answer,extra:demo.aliases[x.id]})).concat(demo.help.map(([heading,text],i)=>({doc:'help',page:i+1,heading,text,extra:''}))).map((x,i)=>({...x,chunk:i+1,name:local.docs.find(d=>d.id===x.doc).name,vector:vec([x.heading,x.heading,x.text,x.extra].join(' '))}))
function retrieve(q,scope,method='keyword'){
 const vq=project(q)
 const items=articles.filter(x=>!scope||scope===x.doc),df=new Map()
 for(const x of items)for(const k of x.vector.keys())df.set(k,(df.get(k)||0)+1)
 const weight=v=>new Map([...v].map(([k,n])=>[k,(1+Math.log(n))*(df.has(k)?1+Math.log((items.length+1)/(df.get(k)+1)):2)]))
 const norm=v=>Math.hypot(...v.values())||1
 const query=weight(vec(q)),keys=[...new Set(tokens(q))]
 return items.map(({vector,extra,...x})=>{
   let v=weight(vector),dot=0
   for(const [k,z] of query)dot+=z*(v.get(k)||0)
   const hits=keys.filter(k=>v.has(k)).length,head=keys.filter(k=>tokens(x.heading).includes(k)).length
   const raw=.45*dot/norm(v)/norm(query)+(.4*hits+.15*head)/(keys.length||1)
   const keyword=+raw.toFixed(4)
   const semantic=method==='keyword'?null:+demo.vectors[x.chunk].reduce((n,z,i)=>n+z*vq[i],0).toFixed(4)
   const score=method==='semantic'?semantic:method==='hybrid'?.75*keyword+.25*semantic:keyword
   return {...x,hits,keyword,semantic,score:+score.toFixed(4)}
 }).filter(x=>x.hits||x.semantic>0).sort((a,b)=>b.score-a.score).slice(0,3)
}
function offline(path,data){
 if(path==='state')return local
 if(path==='compare')return Object.fromEntries(['keyword','semantic','hybrid'].map(method=>[method,offline('chat',{...data,method,preview:true})]))
 if(path==='chat'){
  const t=performance.now(),{q,scope,manual}=data
  let e={q,thread:data.thread,id:local.events.length+1,sources:[],trace:[],route:'review',reason:'You requested a human review.'}
  const ref=q.match(/\b(?:ORD[- ]?|order\s*#?\s*)([0-9]{4})\b/i)
  if(!manual){
   if(new RegExp(demo.sensitive,'i').test(q))e.reason='This request needs confirmation from staff.'
   else if(ref){
    const row=demo.orders.find(x=>x[0]==='ORD-'+ref[1])
    if(row){
     e.route='order';e.reason='Read-only sample record'
     e.reply=row[0]+' · '+row[1]+' plan. Status is '+row[2]+'. Renewal date is '+row[3]+'.'
     e.sources=[{name:'Sample orders',heading:row[0],text:e.reply}]
    }else e.reason='Order not found in the demo records.'
   }else if(/\b(order|charged|renewal|invoice status)\b/i.test(q))e.reason='An order reference or staff verification is required.'
   else{
    const r=retrieve(q,scope,data.method);e.sources=r.slice(0,2)
    e.trace.push({step:'search',method:data.method||'keyword',candidates:r.map(x=>[x.chunk,x.score])})
    if(!r[0]||r[0].hits<2||r[0].keyword<.30||r[0].score<.30)e.reason='Insufficient evidence.'
    else if(r[1]&&r[0].score-r[1].score<.035)e.reason='Two sources are too close to choose reliably.'
    else{e.route='answer';e.reason='Source passage';e.reply=r[0].text;e.sources=[r[0]]}
   }
  }
  if(!e.reply)e.reply='I’ve queued this for a person to review. '+e.reason
  e.trace.push({step:e.route,reason:e.reason});e.ms=Math.round(performance.now()-t);if(!data.preview){local.events.unshift(e);persist()}
  return e
 }
 const row=local.events.find(x=>x.id===Number(path.split('/')[1]))
 if(data.action==='resolve'){row.resolved=true;row.review=data.text}
 else if(data.action==='review'){row.route='review';row.reason='Requested by user'}
 else row.feedback=data.action==='up'?1:-1
 persist();return row
}

let cacheKey='launchdesk.v6.palm'
let persistent=false
try{
 const saved=JSON.parse(localStorage.getItem(cacheKey)||'[]')
 if(Array.isArray(saved))local.events=saved
 persistent=true
}catch{}
function persist(){
 try{localStorage.setItem(cacheKey,JSON.stringify(local.events));persistent=true}
 catch{persistent=false}
}
function contextual(data){
 const last=local.events.find(x=>x.thread===data.thread)
 if(!last||last.route==='review'||data.manual||new RegExp(demo.sensitive,'i').test(data.q))return
 const normalized=data.q.toLowerCase().trim().replace(/[?.!]+$/,'').trim()
 const kind=Object.keys(demo.followups).find(k=>new RegExp('^'+demo.followups[k]+'$').test(normalized))
 if(!kind)return
 const s=last.sources[0]
 let reply
 if(last.route==='order'){
  const order=demo.orders.find(x=>x[0]===s.heading)
  if(!order)return
  const index={plan:1,status:2,renewal:3}[kind]
  if(index)reply=order[0]+' · '+kind[0].toUpperCase()+kind.slice(1)+' · '+order[index]
  if(kind==='repeat')reply=s.text
 }else{
  if(data.scope&&data.scope!==s.doc)return
  if(kind==='source')reply=s.name+' · section '+s.page+' · '+s.heading
  if(kind==='repeat'||(kind==='uat'&&s.doc==='hotel'&&s.page===36))reply=s.text
 }
 if(!reply)return
 return {q:data.q,id:local.events.length+1,thread:data.thread,reply,route:last.route,reason:'Conversation context',ms:0,
  sources:[s],trace:[{step:'context',request:last.id,intent:kind}]}
}
