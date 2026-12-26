// Test the exact offline rasterizer without browser or GPU dependencies.
const fs = require('node:fs')
const assert = require('node:assert/strict')
const code = fs.readFileSync(__dirname+'/normal_review.html','utf8').split('<script>')[1].split('</script>')[0]
new Function(code)
const raster = new Function('const clamp=(v,l,h)=>Math.max(l,Math.min(h,v)),rad=Math.PI/180;'+
  code.slice(code.indexOf('function rasterize'),code.indexOf('function setMode'))+';return rasterize')()
const pixel = (r,g,b) => ({data:[r,g,b,255],w:1,h:1})
const inputs=[pixel(200,150,230),pixel(90,80,213),pixel(230,110,40)]
function run(mode='relief',position=500,az=30,gain=1,spec=0,el=24,gloss=40){
 const buf=new Uint8ClampedArray(16)
 raster(buf,inputs,2,2,1,1,0,0,position,az,el,1.05,gain,mode,spec,gloss)
 return [...buf]
}
assert.deepEqual(run('rgb').slice(0,8),inputs.slice(0,2).flatMap(i=>i.data))
assert.deepEqual(run('rgb',0).slice(0,4),inputs[1].data)
assert.deepEqual(run('rgb',1000).slice(4,8),inputs[0].data)
for(const mode of ['relief','material']){
 assert.notDeepEqual(run(mode),run(mode,500,205))
 assert.notDeepEqual(run(mode),run(mode,500,30,0))
 assert.deepEqual(run(mode).slice(0,4),run(mode,500,30,0).slice(0,4))
 assert.notDeepEqual(run(mode),run(mode,500,30,1,0,8))
 assert.notDeepEqual(run(mode),run(mode,500,30,1,1))
 assert.notDeepEqual(run(mode,500,30,1,.21),run(mode,500,30,1,.21,24,4))
}
assert(run('material')[0]>run('material')[1])
assert.equal(run('diff')[0],255)
inputs[1]=inputs[0]
assert.equal(run('diff')[0],12)
assert.deepEqual(run('material').slice(0,4),run('material').slice(4,8))
console.log('Passed lighting, material, split and difference tests.')
module.exports=raster
