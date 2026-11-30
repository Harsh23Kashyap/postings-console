(() => {
  'use strict';
  const policies=['exact','alpha-0.25','alpha-0.50','alpha-0.75','alpha-0.90','alpha-0.95','alpha-1.00','certificate-90'];
  const $=id=>document.getElementById(id);
  const limitations='Post-run review of 800 fixed held-out queries on a nonrepresentative 100k BP-order prefix. Exact-set membership is not relevance or correctness. All policies share an audited u32 driver. Products are an arithmetic proxy; shared-Mac latency does not establish an isolated serving gain. No new retrieval run or production recommendation.';
  let data=null,loading=false;
  const fmt=n=>n.toLocaleString('en-US',{maximumFractionDigits:3});
  function limits(){return {overlap:Number($('overlap').value),allowed:Number($('allowed').value),saving:Number($('saving').value)};}
  function valid(){const l=limits();return ['overlap','allowed','saving'].every(k=>$(k).value.trim()!==''&&Number.isFinite(l[k]))&&l.overlap>=0&&l.overlap<=100&&l.saving>=0&&l.saving<=100&&Number.isInteger(l.allowed)&&l.allowed>=0&&l.allowed<=800;}
  function summarize(d,l){
    const exact=d.rows.reduce((s,r)=>s+r[0][1],0);
    return policies.map((policy,i)=>{const values=d.rows.map(r=>r[i]),total=values.reduce((s,r)=>s+r[1],0),below=values.filter(r=>r[0]*10<l.overlap).length,saving=100*(exact-total)/exact;return {policy,queries:800,minimum_overlap:Math.min(...values.map(r=>r[0]))*10,below_floor:below,mean_total:total/800,mean_bound:values.reduce((s,r)=>s+r[2],0)/800,mean_scoring:values.reduce((s,r)=>s+r[3],0)/800,saving,zero_saving:values.filter((r,j)=>r[1]===d.rows[j][0][1]).length,meets:below<=l.allowed&&saving>=l.saving};});
  }
  function selectedRows(){const i=Number($('policy').value),l=limits();return data.rows.map((r,j)=>({query_id:data.ids[j],exact_members:r[i][0],total_products:r[i][1],bound_products:r[i][2],scoring_products:r[i][3],below_floor:r[i][0]*10<l.overlap}));}
  function render(){
    if(!data||!$('rows'))return;const okay=valid(),l=limits(),all=summarize(data,l),selected=all[Number($('policy').value)],passed=all.filter(r=>r.meets);
    $('export-json').disabled=$('export-md').disabled=!okay;
    $('decision').textContent=!okay?'Enter valid criteria: percentages 0–100; allowed failures an integer 0–800.':passed.length?`${passed.length} of 8 saved policies meet your criteria on this cohort. This is not a production guarantee.`:'No saved policy meets both your quality and work criteria. The frozen primary remains missed.';
    $('rows').innerHTML=all.map(r=>`<tr><th scope="row">${r.policy}</th><td>${r.minimum_overlap}%</td><td>${okay?r.below_floor+' / 800':'Check criteria'}</td><td>${fmt(r.saving)}%</td><td>${okay?(r.meets?'Meets criteria':'Outside criteria'):'Check criteria'}</td></tr>`).join('');
    const scale=Math.max(all[0].mean_total,selected.mean_total);
    $('cost').innerHTML='<p class="cost-legend">Mean integer products per query · bound work + scoring work. Both bars use the same scale.</p>'+[all[0],selected].map(r=>`<div class="cost-row"><p><strong>${r.policy}</strong> · ${fmt(r.mean_total)} total = ${fmt(r.mean_bound)} bound + ${fmt(r.mean_scoring)} scoring</p><div class="cost-track" aria-hidden="true"><span class="bound" style="width:${100*r.mean_bound/scale}%"></span><span class="score" style="width:${100*r.mean_scoring/scale}%"></span></div></div>`).join('')+`<p class="muted">${selected.zero_saving} / 800 queries have no product saving against exact.</p>`;
    const bad=selectedRows().filter(r=>r.below_floor);
    $('exceptions-info').textContent=!okay?'Enter valid criteria to inspect exceptions.':bad.length?`${bad.length} / 800 queries fall below your ${l.overlap}% membership floor under ${selected.policy}. Showing the first ${Math.min(20,bad.length)} in original cohort order.`:`No membership exceptions under ${selected.policy} at your ${l.overlap}% floor. All 800 queries remain in the denominator.`;
    $('exceptions').innerHTML=okay?bad.slice(0,20).map(r=>`<tr><th scope="row">${r.query_id}</th><td>${r.exact_members} / 10</td><td>${fmt(r.total_products)}</td></tr>`).join(''):'';
  }
  function packet(){const l=limits();return {task:'Saved-cohort retrieval budget review',evidence_sha256:document.querySelector('meta[name="evidence-sha256"]').content,source_hashes:data.source_hashes,reader_criteria:l,cohort_queries:800,policies:summarize(data,l),inspected_policy:policies[Number($('policy').value)],inspected_queries:selectedRows(),reader_note:$('note').value,original_primary:data.primary,development_selected_control:'alpha-1.00 (identical to exact work/results)',limitations};}
  function download(kind){
    if(!data||!valid())return;const p=packet();let text;
    if(kind==='json')text=JSON.stringify(p,null,2)+'\n';
    else text='# Postings Console budget memo\n\n'+p.task+'\n\nEvidence SHA-256: '+p.evidence_sha256+'\n\nReader criteria: '+JSON.stringify(p.reader_criteria)+'\n\n'+p.policies.map(r=>`- ${r.policy}: minimum overlap ${r.minimum_overlap}%; ${r.below_floor}/800 below floor; mean ${r.mean_total} products (${r.mean_bound} bound + ${r.mean_scoring} scoring); ${r.saving}% saved; ${r.meets?'meets criteria':'outside criteria'}`).join('\n')+'\n\n## Membership exceptions: '+p.inspected_policy+'\n\n'+(p.inspected_queries.filter(r=>r.below_floor).map(r=>`- Query ${r.query_id}: ${r.exact_members}/10 exact members; ${r.total_products} total products`).join('\n')||'No membership exceptions at the chosen floor.')+'\n\n## Reader note\n\n'+p.reader_note+'\n\n## Boundary\n\n'+limitations+'\n\nOriginal primary: '+p.original_primary.status+'. Development-selected control: '+p.development_selected_control+'.\n';
    const url=URL.createObjectURL(new Blob([text],{type:kind==='json'?'application/json':'text/markdown;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='retrieval-budget-memo.'+(kind==='json'?'json':'md');a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);$('status').textContent='Budget memo downloaded.';
  }
  function mount(){if(!data||$('ui-content').isContentEditable)return;['overlap','allowed','saving','policy'].forEach(k=>$(k).disabled=false);render();}
  async function load(){
    if(loading)return;loading=true;$('retry').hidden=true;$('status').textContent='Loading saved evidence…';
    try{
      const r=await fetch('evidence.json',{signal:AbortSignal.timeout(15000)});if(!r.ok)throw Error();const raw=await r.arrayBuffer();if(raw.byteLength>750000)throw Error();const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),b=>b.toString(16).padStart(2,'0')).join('');if(hash!==document.querySelector('meta[name="evidence-sha256"]').content)throw Error();
      const d=JSON.parse(new TextDecoder().decode(raw));if(d.ids.length!==800||new Set(d.ids).size!==800||!d.ids.every(id=>/^\d+$/.test(id))||d.rows.length!==800||JSON.stringify(d.policies)!==JSON.stringify(policies))throw Error();
      for(const row of d.rows){if(row.length!==8)throw Error();for(const v of row)if(v.length!==4||!v.every(Number.isSafeInteger)||v.some(n=>n<0)||v[0]>10||v[1]!==v[2]+v[3])throw Error();}if(!d.rows.some(r=>r[0][1]>0))throw Error();
      data=d;mount();$('status').textContent='Verified saved evidence loaded.';
    }catch(e){$('decision').textContent='Saved evidence could not be verified.';$('status').textContent=e.name==='TimeoutError'?'Evidence loading timed out. Retry when connected.':'Evidence unavailable or invalid. Retry the saved file.';$('retry').hidden=false;}finally{loading=false;}
  }
  document.addEventListener('click',e=>{if($('ui-content').isContentEditable)return;const id=e.target.closest('button')?.id;if(e.target.closest('a[href="#review"]'))$('review-details').open=true;if(id==='theme'){document.documentElement.classList.toggle('dark');$('theme').textContent=document.documentElement.classList.contains('dark')?'Light view':'Dark view';}if(id==='reset'){$('overlap').value='90';$('allowed').value='0';$('saving').value='20';render();}if(id==='export-json')download('json');if(id==='export-md')download('md');if(id==='retry')load();});
  document.addEventListener('input',e=>{if(['overlap','allowed','saving'].includes(e.target.id))render();});
  document.addEventListener('change',e=>{if(e.target.id==='policy'){$('note').value='';render();}});document.addEventListener('ui-content-restored',mount);load();
})();
