/* Pointer-based sortable table. No native HTML drag/drop or browser drop targets. */
(function(){
 let drag=null;
 const rows=()=>Array.from(document.querySelectorAll('#station-order .order-row'));
 const clearMarks=()=>rows().forEach(r=>r.classList.remove('dragging','drop-before','drop-after'));
 function commit(ids,focusId){
  const bridge=window.dash_clientside?.set_props;
  if(typeof bridge!=='function'){document.getElementById('mapstatus').textContent='Reordering requires Dash 2.18 or newer.';return;}
  bridge('order-event',{data:{ids,t:Date.now()}});
  if(focusId)setTimeout(()=>rows().find(r=>r.dataset.station===focusId)?.querySelector('.drag-handle')?.focus(),250);
 }
 document.addEventListener('pointerdown',e=>{
  const handle=e.target.closest?.('#station-order .drag-handle');if(!handle||e.button!==0)return;
  const row=handle.closest('.order-row');e.preventDefault();handle.setPointerCapture(e.pointerId);
  drag={id:row.dataset.station,handle,pointer:e.pointerId,target:null};row.classList.add('dragging');
 });
 document.addEventListener('pointermove',e=>{
  if(!drag||e.pointerId!==drag.pointer)return;
  const list=rows();if(!list.length)return;
  const container=document.getElementById('station-order'), rect=container.getBoundingClientRect();
  if(e.clientX<rect.left-30||e.clientX>rect.right+30){drag.target=null;return;}
  if(e.clientY<rect.top+24)container.scrollTop-=12;else if(e.clientY>rect.bottom-24)container.scrollTop+=12;
  list.forEach(r=>r.classList.remove('drop-before','drop-after'));
  const target=list.reduce((best,r)=>{const b=r.getBoundingClientRect(),d=Math.abs(e.clientY-(b.top+b.height/2));return !best||d<best.d?{r,d,b}:best;},null);
  const after=e.clientY>target.b.top+target.b.height/2;drag.target={id:target.r.dataset.station,after};target.r.classList.add(after?'drop-after':'drop-before');
 });
 document.addEventListener('pointerup',e=>{
  if(!drag||e.pointerId!==drag.pointer)return;
  const {id,target}=drag;drag=null;clearMarks();
  if(!target||id===target.id)return;
  const ids=rows().map(r=>r.dataset.station).filter(v=>v!==id),n=ids.indexOf(target.id);
  if(n>=0){ids.splice(n+(target.after?1:0),0,id);commit(ids,id);}
 });
 document.addEventListener('pointercancel',()=>{drag=null;clearMarks();});
 document.addEventListener('keydown',e=>{const h=e.target.closest?.('#station-order .drag-handle');if(!h||!['ArrowUp','ArrowDown'].includes(e.key))return;e.preventDefault();const id=h.closest('.order-row').dataset.station,ids=rows().map(r=>r.dataset.station),i=ids.indexOf(id),j=i+(e.key==='ArrowUp'?-1:1);if(j>=0&&j<ids.length){[ids[i],ids[j]]=[ids[j],ids[i]];commit(ids,id);}});
 document.addEventListener('click',e=>{if(e.target.closest?.('#inspectwell'))setTimeout(()=>document.getElementById('spectrum')?.scrollIntoView({behavior:'smooth',block:'center'}),150);});
})();
