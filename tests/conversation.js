const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const html=fs.readFileSync('LaunchDesk_Demo.html','utf8')
const cache=new Map(), els={}
const load=()=>{
 const ctx=vm.createContext({document:{getElementById:id=>els[id]??={focus(){}},querySelectorAll:()=>[]},performance,assert,console,
 localStorage:{getItem:k=>cache.get(k),setItem:(k,v)=>cache.set(k,v)},confirm:()=>true,setTimeout:f=>f()})
 vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx)
 return code=>vm.runInContext(code,ctx)
}
const ready=()=>new Promise(r=>setImmediate(r))
;(async()=>{
 let run=load();await ready()
 await run("$('question').value='Check ORD-1001';send(false)")
 const first=run('thread')
 await run("switchChat();$('question').value='Check ORD-1002';send(false)")
 await run("$('question').value='When does it renew?';send(false)")
 assert.match(run('state.events[0].reply'),/2027-02-12/)
 run=load();await ready()
 assert.equal(run('state.events.length'),3)
 run('switchChat('+JSON.stringify(first)+')')
 await run("$('question').value='When does it renew?';send(false)")
 assert.match(run('state.events[0].reply'),/2027-01-15/)
 assert.ok(!els.view.innerHTML.split('<h2>Conversation history</h2>').pop().includes('ORD-1002'))
 run('clearHistory()')
 assert.equal(run('state.events.length'),0)
 console.log('Offline playback, persistence, isolated chats and clear passed.')
})().catch(e=>{console.error(e);process.exitCode=1})
