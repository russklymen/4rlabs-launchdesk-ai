const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const html=fs.readFileSync('LaunchDesk_Demo.html','utf8'),els={}
const ctx=vm.createContext({document:{getElementById:id=>els[id]??={}},performance,assert,console,
 report:JSON.parse(fs.readFileSync('comparison.json','utf8'))})
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx)
setImmediate(()=>{
 vm.runInContext(`
 for(const group of Object.values(report))for(const [mode,data] of Object.entries(group)){
  for(const row of data.results){
   const event=offline('chat',{q:row.q,method:mode,preview:true})
   const s=event.sources[0],nearest=s?.doc==='hotel'?s.page:null
   assert.equal(nearest,row.nearest,row.q+' '+mode)
   assert.equal(event.route==='answer'?nearest||-1:0,row.actual)
  }
 }
 compareSample()
 assert.equal(local.events.length,0)
 `,ctx)
 setImmediate(()=>{
  assert.match(els.matches.innerHTML,/§34/)
  assert.match(els.matches.innerHTML,/§2</)
  console.log('375 offline rankings and decisions match Python. Comparison rendered without a ticket.')
 })
})
