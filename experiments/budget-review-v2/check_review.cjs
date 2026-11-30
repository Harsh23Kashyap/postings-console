const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const source=fs.readFileSync('ui-src/review.js','utf8').replace('document.addEventListener(\'ui-content-restored\',mount);load();','document.addEventListener(\'ui-content-restored\',mount);globalThis.reviewTest={valid,summarize};');
const values={overlap:{value:'90'},allowed:{value:'0'},saving:{value:'20'}};const sandbox={document:{getElementById:id=>values[id],addEventListener(){}},console};vm.runInNewContext(source,sandbox);const api=sandbox.reviewTest,d=JSON.parse(fs.readFileSync('site-v2/evidence.json'));
assert.equal(api.valid(),true);values.allowed.value='.5';assert.equal(api.valid(),false);values.allowed.value='0';values.saving.value='';assert.equal(api.valid(),false);values.saving.value='20';
assert.equal(api.summarize(d,{overlap:90,allowed:0,saving:20}).filter(r=>r.meets).length,0);
assert.deepEqual(Array.from(api.summarize(d,{overlap:90,allowed:0,saving:0}).filter(r=>r.meets),r=>r.policy),['exact','alpha-1.00','certificate-90']);
assert.deepEqual(Array.from(api.summarize(d,{overlap:90,allowed:0,saving:2}).filter(r=>r.meets),r=>r.policy),['certificate-90']);
const all=api.summarize(d,{overlap:90,allowed:0,saving:0});assert.equal(all[7].zero_saving,198);assert.equal(all[5].below_floor,43);assert.equal(all[4].below_floor,167);assert.equal(all[7].minimum_overlap,90);assert.equal(all[7].below_floor,0);assert.equal(all[0].mean_total,all[6].mean_total);assert.equal(all[7].mean_bound,all[0].mean_bound);
console.log('Pass: invalid criteria, failed20%target, strongestcontrols, 2%certificatepass, alphaexceptions, zero-savingdenominator and bound-costparity.');
