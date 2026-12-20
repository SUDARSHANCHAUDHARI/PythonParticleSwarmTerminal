import { existsSync, readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
process.on('uncaughtException', (e) => { console.error(e); process.exit(2); });

const TOL = 1e-9;
const CONTROL = process.argv.includes('--control');
const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const PAGE = resolve(ROOT, '../../ThreeJS/ThreeJSParticleSwarm/index.html');
function fail2(message) { console.error(message); process.exit(2); }
if (!existsSync(PAGE)) fail2(`Page missing: ${PAGE}`);
const html = readFileSync(PAGE, 'utf8');
function grabFunction(name) {
  const start = html.indexOf(`function ${name}(`);
  if (start < 0) fail2(`function ${name}() missing from page`);
  let depth = 0, end = html.indexOf('{', start);
  for (; end < html.length; end++) {
    if (html[end] === '{') depth++;
    else if (html[end] === '}' && --depth === 0) break;
  }
  if (end >= html.length) fail2(`function ${name}() is incomplete`);
  return html.slice(start, end + 1);
}
function grabShader(name, next) {
  const start = html.indexOf(`const ${name} =`);
  const end = html.indexOf(`const ${next} =`, start + 1);
  if (start < 0 || end < 0) fail2(`shader block ${name}/${next} missing`);
  return html.slice(start, end);
}
const fillTargetsSource = grabFunction('fillTargets');
const frameSource = grabFunction('frame');
const velocitySource = grabShader('velShader', 'posShader');
const positionSource = grabShader('posShader', 'pointsMat');
for (const marker of ['curl(p * 0.3', 'uPull * uForm', 'uBrush, r', 'v += acc * uDt', 'p + v * uDt']) {
  if (!(velocitySource + positionSource).includes(marker)) fail2(`page shader marker missing: ${marker}`);
}

function mulberry32(a) {
  return function () {
    a |= 0; a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}
function python(args) {
  try { return execFileSync('python3', ['-B', resolve(ROOT, 'particleswarm.py'), ...args], { encoding: 'utf8', maxBuffer: 1 << 26 }).trim(); }
  catch (e) { fail2(`python dump failed: ${e.message}`); }
}
function compare(name, js, py) {
  let bad = 0, values = 0, first = '';
  function walk(x, y, path) {
    if (typeof x === 'number' && typeof y === 'number') {
      values++;
      const d = Math.abs(x - y);
      const rel = d === 0 ? 0 : d / Math.max(Math.abs(x), Math.abs(y));
      const within = (Number.isNaN(x) && Number.isNaN(y)) || d <= TOL || rel <= TOL;
      if (!within) { if (!bad++) first = `${path}: page ${x}; Python ${y}`; }
    } else if (Array.isArray(x) && Array.isArray(y) && x.length === y.length) {
      x.forEach((v, i) => walk(v, y[i], `${path}[${i}]`));
    } else if (x && y && typeof x === 'object' && typeof y === 'object' && !Array.isArray(x) && !Array.isArray(y)) {
      const keys = new Set([...Object.keys(x), ...Object.keys(y)]);
      for (const k of keys) walk(x[k], y[k], `${path}.${k}`);
    } else if (x !== y && !bad++) first = `${path}: page ${JSON.stringify(x)}; Python ${JSON.stringify(y)}`;
  }
  walk(js, py, name);
  return { bad, values, first };
}

// CPU execution of the extracted page shader equations for a bounded seeded set.
function simplex3(x, y, z) {
  const c1 = 1 / 6, c2 = 1 / 3;
  const s = (x + y + z) * c2;
  let ix = Math.floor(x + s), iy = Math.floor(y + s), iz = Math.floor(z + s);
  const skew = (ix + iy + iz) * c1;
  const x0 = x - ix + skew, y0 = y - iy + skew, z0 = z - iz + skew;
  let i1x, i1y, i1z;
  if (x0 >= y0 && x0 >= z0) [i1x,i1y,i1z]=[1,0,0];
  else if (y0 > x0 && y0 >= z0) [i1x,i1y,i1z]=[0,1,0];
  else [i1x,i1y,i1z]=[0,0,1];
  let i2x, i2y, i2z;
  if (z0 <= x0 && z0 <= y0) [i2x,i2y,i2z]=[1,1,0];
  else if (y0 <= x0) [i2x,i2y,i2z]=[1,0,1];
  else [i2x,i2y,i2z]=[0,1,1];
  const corners=[[x0,y0,z0],[x0-i1x+c1,y0-i1y+c1,z0-i1z+c1],
    [x0-i2x+2*c1,y0-i2y+2*c1,z0-i2z+2*c1],[x0-.5,y0-.5,z0-.5]];
  const mod289=v=>v-Math.floor(v*(1/289))*289;
  const permute=v=>mod289(((v*34)+10)*v);
  ix=mod289(ix); iy=mod289(iy); iz=mod289(iz);
  const offsets=[[0,0,0],[i1x,i1y,i1z],[i2x,i2y,i2z],[1,1,1]];
  let accum=0;
  for(let j=0;j<4;j++){
    const [qx,qy,qz]=offsets[j], p=permute(permute(permute(iz+qz)+iy+qy)+ix+qx);
    const ji=p-49*Math.floor(p*(1/7)*(1/7));
    const xx=Math.floor(ji*(1/7)), yy=Math.floor(ji-7*xx);
    let gx=xx*(2/7)-13/14, gy=yy*(2/7)-13/14;
    const [cx,cy,cz]=corners[j]; let h=1-Math.abs(gx)-Math.abs(gy);
    if(h<0){gx-=(gx>=0?1:-1);gy-=(gy>=0?1:-1);}
    const gz=h, norm=1.79284291400159-.85373472095314*(gx*gx+gy*gy+gz*gz);
    const dot=(gx*cx+gy*cy+gz*cz)*norm;
    const m=Math.max(.5-(cx*cx+cy*cy+cz*cz),0);
    accum+=(m*m)*(m*m)*dot;
  }
  return 105*accum;
}
function curlNoise(x,y,z){
  const e=.1, n=simplex3(x,y,z), n2=simplex3(x+31.4,y+17.2,z+5.9);
  const a=[simplex3(x+e,y,z)-n,simplex3(x,y+e,z)-n,simplex3(x,y,z+e)-n];
  const b=[simplex3(x+31.4+e,y+17.2,z+5.9)-n2,simplex3(x+31.4,y+17.2+e,z+5.9)-n2,simplex3(x+31.4,y+17.2,z+5.9+e)-n2];
  const ax=a[0]/e,ay=a[1]/e,az=a[2]/e,bx=b[0]/e,by=b[1]/e,bz=b[2]/e;
  return [ay*bz-az*by,az*bx-ax*bz,ax*by-ay*bx];
}
function particleFrame(pos,vel,targets,params,dt){
  const damp=Math.exp(-dt*(.8+4*params.form));
  for(let i=0;i<pos.length;i++){
    const p=pos[i],v=vel[i],t=targets[i];
    const [cx,cy,cz]=curlNoise(p[0]*.3,p[1]*.3,p[2]*.3+params.time*.04);
    const flow=params.flow;
    const acc=[cx*.15*flow*(1-.9*params.form)-p[0]*.05*(1-params.form),
      cy*.15*flow*(1-.9*params.form)-p[1]*.05*(1-params.form),
      cz*.15*flow*(1-.9*params.form)-p[2]*.05*(1-params.form)];
    acc[0]+=(t[0]-p[0])*params.pull*params.form;
    acc[1]+=(t[1]-p[1])*params.pull*params.form;
    acc[2]+=(t[2]-p[2])*params.pull*params.form;
    const dx=p[0]-params.mouse.x,dy=p[1]-params.mouse.y,r=Math.hypot(dx,dy);
    const q=Math.min(1,Math.max(0,r/params.brush)), sm=q*q*(3-2*q), k=(1-sm)*params.mouseOn;
    const inv=1/(r+1e-3),ux=dx*inv,uy=dy*inv;
    acc[0]+=(ux*60-uy*20)*k; acc[1]+=(uy*60+ux*20)*k;
    v[0]+=acc[0]*dt;v[1]+=acc[1]*dt;v[2]+=acc[2]*dt;
    v[0]*=damp;v[1]*=damp;v[2]*=damp;
    p[0]+=v[0]*dt;p[1]+=v[1]*dt;p[2]+=v[2]*dt;
  }
}

// The page's own target writer runs against the same seeded build sequence.
const M = Object.create(Math); M.random = mulberry32(20261220);
const pageFillTargets = new Function('Math', `return (${fillTargetsSource})`)(M);
for (let i = 0; i < 24; i++) { M.random(); M.random(); M.random(); }
const px = { filled: [11,12,19,20,27,28,35,36], W: 16, minX: 3, maxX: 12, minY: 1, maxY: 8 };
const data = new Array(24 * 4).fill(0);
const visH = 2 * 10 * Math.tan(45 * Math.PI / 360);
pageFillTargets(data, 24, px, visH * 1.5, visH, M.random);
const pyTargets = JSON.parse(python(['--dump-targets']));
const targetResult = compare('targets', Array.from({ length: 24 }, (_, i) => data.slice(i * 4, i * 4 + 4)), pyTargets);
const positions=[], velocities=[], targets=[];
const initRandom=mulberry32(20261220);
for(let i=0;i<24;i++){
  positions.push([(initRandom()-.5)*12,(initRandom()-.5)*7,(initRandom()-.5)*4]);
  velocities.push([0,0,0]);
  targets.push(pyTargets[i].slice(0,3));
}

// Run the page's exact animation function against inert renderer/GPU stubs for every frame.
const sim = { form: 0, flow: 1, pull: 8, brush: 1.2, hasWord: true, mouse: { x: 99, y: 99, copy(v) { this.x = v.x; this.y = v.y; } }, mouseOn: 0, time: 0 };
const uniforms = Object.fromEntries(['uTime','uDt','uForm','uFlow','uPull','uBrush','uMouseOn','uMouse'].map(k => [k, { value: 0 }]));
uniforms.uMouse.value = { copy(v) { this.x = v.x; this.y = v.y; } };
const env = {
  Math, sim, hasWord: true, reduceMotion: { matches: false }, velVar: { material: { uniforms } }, posVar: { material: { uniforms: { uDt: { value: 0 } } } },
  gpu: { compute() {}, getCurrentRenderTarget() { return { texture: null }; } }, pointsMat: { uniforms: { tPos: { value: null }, tVel: { value: null } } },
  renderer: { render() {} }, scene: {}, camera: {}, requestAnimationFrame() {},
};
const frame = new Function(...Object.keys(env), 'last', `${frameSource}; return { frame, get last() { return last; }, set last(v) { last = v; } };`)(...Object.values(env), 0);
const pageRows = [];
let now = 0;
for (let n = 1; n <= 60; n++) {
  if (n === 12) { sim.mouse.x = 0.35; sim.mouse.y = -0.2; sim.mouseOn = 1; }
  if (n >= 37 && n < 48) env.reduceMotion.matches = true;
  else env.reduceMotion.matches = false;
  const dt = n % 17 === 0 ? 0.02 : 1 / 30;
  now += dt * 1000;
  if (CONTROL && n === 9) now += 0.0001;
  frame.frame(now);
  const dtFrame = uniforms.uDt.value;
  particleFrame(positions, velocities, targets, {form:uniforms.uForm.value,flow:uniforms.uFlow.value,pull:uniforms.uPull.value,
    time:uniforms.uTime.value,mouse:sim.mouse,mouseOn:uniforms.uMouseOn.value,brush:uniforms.uBrush.value}, dtFrame);
  if (CONTROL && n === 9) sim.form += 1e-6;
  pageRows.push({ n, form: sim.form, flow: uniforms.uFlow.value, pull: uniforms.uPull.value, brush: uniforms.uBrush.value,
    mouse_on: sim.mouseOn, time: sim.time, pos:positions.map(p=>p.slice()), vel:velocities.map(v=>v.slice()) });
}
const pyRows = JSON.parse(`[${python(['--dump-frames', '60']).split('\n').join(',')}]`);
const frameResult = compare('frames', pageRows, pyRows);
if (targetResult.bad || frameResult.bad) {
  console.error(`DIFF: ${targetResult.bad + frameResult.bad} values; ${targetResult.first || frameResult.first}; compared ${targetResult.values + frameResult.values}`);
  process.exit(1);
}
console.log(`MATCH: ${pageRows.length} page frames and ${targetResult.values} target values; ${frameResult.values} frame values`);
