// Render preview.html's own script into a small in-memory DOM, without Fusion.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/../RoundPinGenerator_PRO/preview.html','utf8');
const element=()=>({classList:{add(){}},setAttribute(k,v){this[k]=v},appendChild(){},
  replaceChildren(...v){this.children=v},querySelector(){return this}});
const elements={},buttons=Array.from({length:4},element);
const document={documentElement:{},body:{classList:{add(){}}},getElementById:id=>elements[id]??=element(),
  createElement:element,querySelectorAll:()=>buttons};
const window={addEventListener(){}};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document,window,setInterval(){}});
for(const v of JSON.parse(fs.readFileSync(0,'utf8'))){
  window.fusionJavaScriptHandler.handle('profile',JSON.stringify(v));
  assert.equal(document.documentElement.lang,v.lang);
  assert.equal(buttons[v.mode].textContent,v.labels[v.mode===3?10:v.mode]);
  assert.equal(elements.title.textContent,v.labels[3]);
  if(v.error){assert.equal(elements.note.textContent,v.error);continue}
  assert.match(elements.view.innerHTML,/<path/);
  assert.doesNotMatch(elements.view.innerHTML,/NaN|undefined|Infinity/);
  assert.ok(elements.note.textContent.includes(v.decimal));
}
