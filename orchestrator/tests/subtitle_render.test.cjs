// Run with node --test tests/subtitle_render.test.cjs. No app state or network.
const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const script=fs.readFileSync('ui/static/app.js','utf8');
const helper=script.slice(script.indexOf('function updateSubtitle('),script.indexOf('function notify('));
const render=script.slice(script.indexOf('async function renderTab('),script.indexOf('function watch('));
test('question subtitle stays mounted and populated across delayed polls and switches',async()=>{
  const elements=new Map();
  let writes=[];
  const get=id=>{
    if(!elements.has(id)){
      let text='';
      elements.set(id,{dataset:{},style:{},setAttribute(key,value){this[key]=value;},removeAttribute(key){delete this[key];},set textContent(value){text=value;if(id==='subtitle')writes.push(value);},get textContent(){return text;},replaceChildren(){},append(){}});
    }
    return elements.get(id);
  };
  let resolveHistory;
  const paths=[];
  const context=vm.createContext({history:{replaceState:(_,__,path)=>paths.push(path)},$:get,round:1,target:'Q01',roundData:{runs:[],workflow:{questions:[{question_id:'Q01',state:'COMPLETE'},{question_id:'Q02',state:'COMPLETE'}]}},state:{review_lock:null},activeRun:null,source:null,renderedConversation:null,stageLabel:()=>'',words:x=>x,button:()=>({}),document:{querySelectorAll:()=>[],createTextNode:x=>x},api:()=>new Promise(resolve=>{resolveHistory=resolve;})});
  vm.runInContext(helper+render,context);
  const history=title=>({items:[],context:{tool_context:{definition:{data:{title}},research:{data:{}},forecast:{data:{}},snapshot:{}}}});
  const subtitle=get('subtitle');
  let pending=context.renderTab();
  assert.equal(subtitle.textContent,'Loading question…');
  assert.equal(get('messages').style.visibility,'hidden','old question messages must not appear under the new heading');
  resolveHistory(history('A long question title'));await pending;
  assert.equal(get('messages').style.visibility,'visible');
  writes=[];
  for(let poll=0;poll<3;poll++){
    pending=context.renderTab();
    assert.equal(get('subtitle'),subtitle);
    assert.equal(subtitle.textContent,'A long question title');
    resolveHistory(history('A long question title'));await pending;
  }
  assert.deepEqual(writes,[],'polls must not clear or rewrite the subtitle');
  assert.ok(paths.every(path=>path==='/round/1/Q01'),'question URL must survive polling');
  pending=context.renderTab();const stale=resolveHistory;
  context.target='Q02';const next=context.renderTab();
  assert.equal(subtitle.textContent,'Loading question…');
  assert.equal(get('messages').style.visibility,'hidden');
  resolveHistory(history('Second question'));await next;
  stale(history('Stale first question'));await pending;
  assert.equal(subtitle.textContent,'Second question');
  assert.equal(get('messages').style.visibility,'visible');
  assert.equal(paths.at(-1),'/round/1/Q02');
  pending=context.renderTab();const oldRound=resolveHistory;
  context.round=2;
  oldRound(history('Stale round'));await pending;
  assert.equal(subtitle.textContent,'Second question');
});
test('subtitle reserves space without clipping long or mobile text',()=>{
  const css=fs.readFileSync('ui/static/app.css','utf8');
  const rule=css.match(/#subtitle\s*\{([^}]+)\}/)[1].replace(/\s+/g, '');
  assert.match(rule,/min-height:3\.2em/);
  assert.match(rule,/overflow-wrap:anywhere/);
  assert.doesNotMatch(rule,/(?:^|;)height:|overflow:hidden/);
  const html=fs.readFileSync('ui/templates/app.html','utf8');
  assert.match(html,/<p id="subtitle">/);
});

test('unchanged controls retain nodes and receive the latest handlers',()=>{
 const helper=script.slice(script.indexOf('function stableControls('),script.indexOf('function words('));
 const context=vm.createContext({});vm.runInContext(helper,context);
 const saved={onclick:()=>"old",isEqualNode:()=>true},newer={onclick:()=>"new"};
 let replacements=0;
 const current={childNodes:[saved],querySelectorAll:()=>[saved],replaceChildren(){replacements++;}};
 context.stableControls(current,{childNodes:[newer],querySelectorAll:()=>[newer]});
 assert.equal(replacements,0);assert.equal(saved.onclick(),"new");
 context.stableControls(current,{childNodes:[]});
 assert.equal(replacements,1);
});


test('phase reports share the normal chat renderer and retain AI attribution',()=>{
 const code=script.slice(script.indexOf('function message('),script.indexOf('function preview('));
 const node=()=>({dataset:{},children:[],classList:{add(){}},append(...children){this.children.push(...children);}});
 const container=node();let rendered='';
 const context=vm.createContext({$:()=>{throw Error('wrong chat container');},document:{createElement:node},window:{MarketMindText:true},MarketMindText:{render:(_,text)=>{rendered=text;}},visible:item=>item.content,URL});
 vm.runInContext(code,context);
 context.message({role:'assistant',actor:'ROUND_DIRECTOR_AGENT',content:'Research complete',provenance:{model:'account-sol',run_id:'review',phase_report:'immutable-version'}},container);
 assert.equal(rendered,'Research complete');assert.equal(container.children.length,1);
 assert.equal(container.children[0].children.find(n=>n.className==='speaker').textContent,'Round director');
 const html=fs.readFileSync('ui/templates/app.html','utf8');assert.match(html,/id="phase-reports" aria-live="polite"/);
 assert.match(script,/human-controls'\)\.hidden\s*=\s*automated/);
});
