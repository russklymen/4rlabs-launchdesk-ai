const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const html=fs.readFileSync('LaunchDesk_Demo.html','utf8')
const els={}
const js=html.split('<script>')[1].split('</script>')[0]
const ctx=vm.createContext({document:{getElementById:id=>els[id]??={}},performance,assert,console})
vm.runInContext(js,ctx)
setImmediate(()=>{
 vm.runInContext("for (const q of samples)offline('chat',{q,manual:false});draw();console.log(local.events.map(e=>[e.route,e.reply]));assert.deepEqual(Array.from(local.events,x=>x.route).join(','),'answer,review,order,answer');offline('event/3',{action:'resolve',text:'Checked'});go(2);assert.ok($('view').innerHTML.includes('Checked'));go(3);go(1);go(0)",ctx)
})
