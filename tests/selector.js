const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const script=fs.readFileSync('index.html','utf8').split('<script>')[1].split('</script>')[0]
const el={}, requests=[]
const ctx=vm.createContext({FormData,TextDecoder,setTimeout:f=>f(),document:{getElementById:id=>el[id]??={}},confirm:()=>false,
 fetch:async(url,opts)=>{
 if(url==='/session')return {ok:true,json:async()=>({name:'test',spaces:[{id:'a',title:'Hotel',role:'admin'}]})}
 if(url.endsWith('/stream')){
  requests.push(JSON.parse(opts.body))
  const payload=Buffer.from(JSON.stringify({type:'delta',text:'Hi ✓'})+'\n'+JSON.stringify({type:'done',id:1})+'\n')
  return {ok:true,body:new ReadableStream({start(c){for(const byte of payload)c.enqueue(Uint8Array.of(byte));c.close()}})}
 }
 return {ok:true,json:async()=>({mode:'Source search',docs:[],events:[],providers:['OpenAI','Claude']})}
 }})
vm.runInContext(script,ctx)
setImmediate(()=>{
 assert.match(el.view.innerHTML,/OpenAI/)
 el.provider={value:'Claude'}
 vm.runInContext('example(0)',ctx)
 assert.equal(requests.length,0)
 ctx.confirm=()=>true
 vm.runInContext('example(0)',ctx)
 assert.equal(requests[0].provider,'Claude')
 setImmediate(()=>{
 assert.equal(el.output.textContent,'Hi ✓');vm.runInContext('send(true)',ctx)
 assert.equal(requests[1].provider,'')
 console.log('Selector checks passed')
 })
})
