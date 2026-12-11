// Game-condition preview for ClaudeTextures models.
// Uses the game's own three.js build, and copies its fitting rules (js/local-art.js) and
// lighting (js/render.js) so a model looks here the way it will in a corridor.
//   ?m=<model>&v=a|b|c|d|h   optional: steady (no flicker), flicker=<seconds> (hold a moment), own=<0..1> (player's light), ceilm=<ceiling tile> walk (jointed models: animate the bones; walk=<radians> holds a phase) wall=<name> mix=<wall>,<wall> floorm=<name> theme=0..5 floor=0|1 clean (no caption)
//   In the page: drag to orbit, wheel to zoom, keys 1-4 switch view, H = torch held in hand,
//   L = light the torch / put it out (lit=1 starts lit), K = the player's own light on/off.
//                          cam=x,y,z look=x,y,z bright=1
import * as T from '../../vendor/three.module.min.js';
import {OBJLoader} from '../../vendor/OBJLoader.js';
import {flicker} from './flicker.js';

const q=new URLSearchParams(location.search);
const name=q.get('m')||'crypt-wall', view=(q.get('v')||(q.has('walk')?'b':'a'));
const placement={
  wall:[.997,2.12,.075,Math.PI/2],floor:[.997,.045,.997],
  'crypt-wall':[.997,2.12,.075,Math.PI/2],'crypt-floor':[.997,.045,.997],
  'service-concrete':[.997,2.12,.075,Math.PI/2],'service-tile':[.997,.045,.997],
  'plant-wall':[.997,2.12,.075,Math.PI/2],'plant-wall-b':[.997,2.12,.075,Math.PI/2],'plant-floor':[.997,.045,.997],'cave-wall-b':[.997,2.12,.11,Math.PI/2],'wall-b':[.997,2.12,.075,Math.PI/2],'wall-c':[.997,2.12,.075,Math.PI/2],'service-concrete-b':[.997,2.12,.075,Math.PI/2],'service-concrete-c':[.997,2.12,.075,Math.PI/2],
  'cistern-wall-b':[.997,2.12,.075,Math.PI/2],'tower-wall-b':[.997,2.12,.075,Math.PI/2],'crypt-wall-b':[.997,2.12,.075,Math.PI/2],'crypt-wall-c':[.997,2.12,.075,Math.PI/2],'cave-wall':[.997,2.12,.11,Math.PI/2],'cistern-wall':[.997,2.12,.075,Math.PI/2],'crypt-ceiling':[.997,.045,.997],'castle-ceiling':[.997,.045,.997],
  'cave-floor':[.997,.05,.997],'cave-ceiling':[.997,.053,.997],'cistern-floor':[.997,.045,.997],   // not in the game's table yet: same fit as the other panels
  'castle-table':[.68,.74,.57],'castle-chair':[.49,.94,.49],'castle-candle':[.075,.25,.075],
  'castle-bottle':[.085,.24,.085],'crypt-barrel':[.58,.82,.58],'crypt-basket':[.44,.38,.46],
  'crypt-vase':[.30,.54,.30],'crypt-bonfire':[.58,.43,.58],'crypt-wardrobe':[.86,1.94,.5,Math.PI/2],
  'crypt-table':[.62,.68,.55],'crypt-torch':[.16,.4,.13],'under-altar':[.65,.84,.48],
  'under-pillar':[.32,2.01,.32],'under-arch':[.95,2.07,.20],'under-ornament':[.25,.62,.08],
  'under-box':[.45,.36,.42],key:[.26,.26,.26],hunter:[.97,1.90,.75],lurker:[.98,1.97,.78],keeper:[.95,1.96,.78],
  'service-locker':[.89,1.96,.50],'service-breaker':[.35,.42,.20],'service-key':[.23,.24,.20],
  'service-door':[.93,2.07,.15],wardrobe:[.88,1.96,.5,Math.PI/2],'real-barrel':[.59,.86,.59],
  boulder:[.72,.44,.62],tomb:[.78,.53,.74],skeleton:[.76,.25,.74],
  'potion-speed':[.15,.28,.15],'potion-invisible':[.15,.27,.15],
  // not in the game's table yet: each is shown at the size it was modelled
  'service-pipe':[.997,.13,.123],'service-pipe-elbow':[.22,.22,.114],'service-pipe-bracket':[.075,.122,.105],
  'service-lamp':[.58,.068,.22],'service-fuse':[.036,.172,.034],'service-sign':[.56,.164,.004],
  'service-camera':[.262,.231,.146],'service-terminal':[.44,.581,.274],'service-shutter':[.93,2.07,.15],
  'service-shutter-box':[.18,.285,.12],'service-vent':[.5,.3,.13],
  'key-bronze':[.274,.093,.029],'stone-throw':[.095,.055,.07],'map-fragment':[.19,.145,.06],'door-wedge':[.15,.055,.06],
  'door-wedge-snapped':[.195,.055,.176],'noise-decoy':[.115,.112,.09],lantern:[.152,.331,.12],'oil-flask':[.1,.158,.063],
  'ladder-wood':[.47,1.0,.032],'ladder-iron':[.44,1.0,.153],'trap-plate':[.64,.053,.64],
  'door-wood':[.93,2.07,.15],portcullis:[.93,2.07,.15],'gate-chain':[.058,.547,.058],'gate-pulley':[.224,.279,.1],
  'gate-lever':[.366,.437,.09],'stone-arch':[.95,2.07,.2],
  'cave-outcrop':[.619,.92,.388],'cave-rubble':[.851,.107,.639],'secret-door':[.916,2.056,.15],'shortcut-lever':[.2,.474,.13],
  'sliding-slab':[.93,2.07,.23],'route-plaque':[.42,.3,.045],
  'walkway-straight':[1.0,.4,.8],'walkway-corner':[.8,.4,.8],'walkway-end':[1.01,.4,.8],'walkway-railing':[1.0,.965,.029],'stone-steps':[.8,.4,.6],
  'cistern-pump':[.64,.925,.46],'water-gauge':[.16,.9,.059],'intake-grate':[.5,.5,.03],'drain-outlet':[.44,.44,.25],'sluice-gate':[.93,2.052,.284],
  'cistern-arch':[.95,2.07,.2],
  'spiral-step':[.6,.19,.372],'spiral-handrail':[.105,.212,.248],'tower-bell':[.87,.685,.54],'bell-rope':[1.0,1.618,.13],
  'field-log':[.502,1.031,.382],'archive-vault':[.701,.43,.48],'maintenance-cage':[.81,2.124,.888],'escape-hatch':[.8,.078,.8],
  'observation-grille':[.44,.22,.047],barricade:[.929,2.022,.1],'barricade-collapsed':[1.1,.505,.889],'archive-relay':[.26,.41,.1],
  'paper-sketch':[.21,.29,.07],'paper-roster':[.21,.29,.07],'paper-survey':[.21,.29,.07],
  'foundry-furnace':[.968,2.07,1.079],'foundry-lift':[1.05,2.07,.79],puddle:[.701,.004,.503],'inspection-mirror':[.102,.242,.061],
  'transfer-gate':[.93,2.07,.14],bootprints:[.294,.001,.554],'foundry-grating':[.997,.045,.997],
  worker:[.62,1.72,.46],
  'plant-column':[.3,2.07,.3],'plant-truss':[1.041,.38,.074],'plant-rail':[1.0,1.016,.031],'plant-pipe':[.997,.34,.313],'plant-riser':[.27,2.07,.531],
  'plant-vessel':[.406,.964,.479],'plant-tank':[.999,.888,.56],'plant-console':[.8,1.09,.47],'plant-generator':[.94,1.045,.69],'plant-reactor':[.94,2.07,.86],
  'plant-warhead':[.997,.55,.47],'plant-drum':[.594,.876,.594],'plant-hazard-sign':[.3,.3,.005],'plant-striplight':[1.0,.07,.13],'plant-pipe-bundle':[.46,2.07,.172],'plant-catwalk':[1.0,1.416,.801],'plant-cable-tray':[1.0,.17,.289],'plant-duct':[1.0,.25,.356],'plant-ceiling':[.997,.045,.997],'service-ceiling':[.997,.045,.997],'foundry-crank':[.57,1.04,.48],'foundry-ceiling':[.997,.045,.997],'foundry-wall':[.997,2.12,.075,Math.PI/2],'foundry-wall-b':[.997,2.12,.075,Math.PI/2],
  'plant-door':[.93,2.07,.181],'plant-wardrobe':[.882,1.96,.525],'plant-portal':[.95,2.07,.24],'plant-table':[.68,.805,.57],'plant-chair':[.434,.906,.456],
  'plant-box':[.529,.36,.432],'plant-key':[.105,.169,.034],'plant-lamp':[.15,.3,.149],'plant-wall-strip':[.62,.2,.1],'plant-helmet':[.268,.146,.33],'plant-flask':[.119,.274,.082],
  'plant-toolbox':[.42,.253,.2],'plant-extinguisher':[.178,.606,.202],'plant-geiger':[.2,.171,.13],
  'ladder-caged':[.46,1.0,.526],'hanging-metal':[.262,.66,.247],'belfry-arch':[.95,2.07,.2],'tower-wall':[.997,2.12,.075,Math.PI/2]
};
const fixedAt={'service-pipe':1.82,'service-pipe-elbow':1.7,'service-pipe-bracket':1.8,'service-sign':1.62,'service-camera':1.78,
  'service-terminal':.82,'service-shutter-box':1.1,'service-vent':1.55,'service-breaker':1.14,'gate-lever':.95,'shortcut-lever':.95,'route-plaque':1.35,'water-gauge':.6,'intake-grate':.3,'drain-outlet':.5,'hanging-metal':1.0,'observation-grille':1.4,'archive-relay':1.1,'plant-pipe':1.7,'plant-pipe-bundle':0,'plant-lamp':1.55,'plant-wall-strip':1.7,'plant-extinguisher':.9,'plant-vessel':.75,'plant-hazard-sign':1.35};   // wall fixtures and the height of their underside
// [fog, sky, ground, torch warmth, fog density] per play option and floor (js/render.js)
const lighting=[
  [[0x151718,0xa6adb7,0x4d3e35,0xffbd89,.145],[0x142222,0x8dbbb3,0x293b3a,0xffac70,.18]],
  [[0x131e20,0x83acae,0x263b32,0xf3bc83,.16],[0x161719,0x8b9fb7,0x393234,0xeec296,.17]],
  [[0x231915,0xaa968d,0x4a2d25,0xffac80,.159],[0x26191d,0xa591b4,0x43324a,0xff9c70,.19]],
  [[0x131820,0x8d9eba,0x352c3d,0xffc18b,.16],[0x1e2122,0xa8afae,0x434536,0xffc698,.19]],
  [[0x121b1c,0x83aaa4,0x533c31,0xe8c096,.13]],
  [[0x142726,0x85beb1,0x3f4b39,0xffd099,.095]]
];
const wallMounts=new Set(['under-ornament','crypt-torch']);
const burning=new Set(['crypt-torch']);   // models with an emissive map and a flame
const glowing=new Set(['potion-speed','potion-invisible','crypt-bonfire','hunter','lurker','keeper','service-lamp','service-terminal','service-shutter-box','lantern','archive-relay','foundry-furnace','plant-console','plant-striplight','plant-lamp','plant-wall-strip','plant-geiger']);   // models with a plain emissive map
const flickering={'plant-lamp':['bulb',0xffc98a],'plant-wall-strip':['tube',0xdfeaff],'plant-striplight':['tube',0xdfeaff]};   // lamps that light the scene and flicker (&steady stops it)
const isWallName=n=>['plant-wall','plant-wall-b','cave-wall-b','wall-b','wall-c','service-concrete-b','service-concrete-c','wall','crypt-wall','crypt-wall-b','crypt-wall-c','service-concrete','cave-wall','cistern-wall','cistern-wall-b','tower-wall','tower-wall-b','foundry-wall','foundry-wall-b'].includes(n);
const isFloorName=n=>['floor','crypt-floor','service-tile','crypt-ceiling','castle-ceiling','cave-floor','cave-ceiling','cistern-floor','foundry-grating','plant-floor','plant-ceiling','service-ceiling','foundry-ceiling'].includes(n);
const loader=new OBJLoader(), textures=new T.TextureLoader();
const bust='?t='+(q.get('t')??Date.now());  // always fetch freshly baked files

async function load(name){
  const dir=`../${name}/${name}`;
  const tex=map=>textures.loadAsync(`${dir}-${map}.png${bust}`);
  const [map,normalMap,roughnessMap]=await Promise.all([tex('color'),tex('normal'),tex('roughness')]);
  map.colorSpace=T.SRGBColorSpace;
  const material=new T.MeshStandardMaterial({map,normalMap,roughnessMap,roughness:.93,side:T.DoubleSide});
  const emissive=burning.has(name)||glowing.has(name)?await tex('emissive').catch(()=>null):null;
  if(emissive&&glowing.has(name)){ emissive.colorSpace=T.SRGBColorSpace; material.emissiveMap=emissive; material.emissive=new T.Color(1,1,1); material.emissiveIntensity=+(q.get('glow')??1); }
  const model=await loader.loadAsync(dir+'.obj'+bust);
  const isMonster=name==='hunter'||name==='lurker'||name==='keeper', isFloor=isFloorName(name), isWall=isWallName(name);
  const exact=isWall||isFloor||isMonster||name.endsWith('wardrobe')||name==='service-locker'||name==='skeleton';
  const parts=[], bounded=new T.Box3();
  const [w,h,d,heading=0]=placement[name]??[1,1,1];
  model.traverse(object=>{
    if(!object.isMesh) return;
    const {geometry}=object;
    if(heading) geometry.rotateY(heading);
    if(name==='skeleton') geometry.rotateX(-Math.PI/2);
    geometry.computeBoundingBox();
    bounded.union(geometry.boundingBox);
    parts.push(geometry);
  });
  const size=bounded.getSize(new T.Vector3()), center=bounded.getCenter(new T.Vector3());
  const ratio=Math.min(w/size.x,h/size.y,d/size.z);
  let triangles=0;
  for(const geometry of parts){
    triangles+=geometry.attributes.position.count/3;
    geometry.translate(-center.x,-center.y,-center.z);
    if(exact){
      geometry.scale(w/size.x,h/size.y,d/size.z);
      if(isFloor) geometry.translate(0,-.01,0);
      else if(!isWall) geometry.translate(0,h/2,0);
    } else {
      geometry.scale(ratio,ratio,ratio);
      if(name!=='key'&&name!=='service-key') geometry.translate(0,size.y*ratio/2,0);
    }
  }
  // how a point of the OBJ ends up in the scene (used to place the bones of a jointed model)
  const s=exact?[w/size.x,h/size.y,d/size.z]:[ratio,ratio,ratio], lift=exact?(isFloor?-.01:isWall?0:h/2):size.y*ratio/2;
  const fit={scale:s,point:([x,y,z])=>[(x-center.x)*s[0],(y-center.y)*s[1]+lift,(z-center.z)*s[2]]};
  return {parts,material,emissive,width:exact?w:size.x*ratio,depth:exact?d:size.z*ratio,height:exact?h:size.y*ratio,triangles,fit};
}
// A jointed model: <name>-parts.json lists bones (file, pivot, parent). Each bone's OBJ has its
// joint at the origin, so a bone is a group placed at its joint, relative to its parent's joint.
async function rigged(name,asset){
  const info=await fetch(`../${name}/${name}-parts.json${bust}`).then(r=>r.ok?r.json():null).catch(()=>null);
  if(!info) return null;
  const bones={}, root=new T.Group(), names=Object.keys(info).filter(k=>k==='body'||/-(upper|fore|hand|thigh|shin|foot)$/.test(k));
  if(names.length<2) return null;
  await Promise.all(names.map(async k=>{
    const model=await loader.loadAsync(`../${name}/${info[k].file}${bust}`), group=new T.Group();
    model.traverse(o=>{ if(o.isMesh){ o.geometry.scale(...asset.fit.scale); group.add(new T.Mesh(o.geometry,asset.material)); } });
    bones[k]=group;
  }));
  const at=k=>asset.fit.point(info[k].pivot);
  for(const k of names){
    const parent=info[k].parent&&bones[info[k].parent], a=at(k), b=parent?at(info[k].parent):[0,0,0];
    bones[k].position.set(a[0]-b[0],a[1]-b[1],a[2]-b[2]);
    (parent||root).add(bones[k]);
  }
  root.userData.bones=bones;
  return root;
}
// A walk cycle to test the joints: phase in radians. Front of the model is +z, so swinging a
// leg forward is a negative turn about x.
function walk(bones,phase){
  const s=Math.sin, bend=a=>.5+.5*s(a);
  for(const [side,ph] of [['l',phase],['r',phase+Math.PI]]){
    const b=k=>bones[`${k}-${side}`]||{rotation:{}};
    b('leg').rotation;   // (whole-limb parts are not part of the rig)
    const g=n=>bones[n]||{rotation:{}};
    g(`leg-${side}-thigh`).rotation.x=-.62*s(ph);
    g(`leg-${side}-shin`).rotation.x=.95*bend(ph+2.2);
    g(`leg-${side}-foot`).rotation.x=-.4*bend(ph+2.2)+.15*s(ph);
    g(`arm-${side}-upper`).rotation.x=.55*s(ph);
    g(`arm-${side}-fore`).rotation.x=-.8*bend(ph+.6);
    g(`arm-${side}-hand`).rotation.x=.3*s(ph*2);
  }
  if(bones.body) bones.body.parent.position.y=(bones.body.parent.userData.y0??(bones.body.parent.userData.y0=bones.body.parent.position.y))+.012*s(phase*2);
}
function instance(asset,x,y,z,yaw=0){
  const group=new T.Group();
  for(const geometry of asset.parts) group.add(new T.Mesh(geometry,asset.material));
  group.position.set(x,y,z); group.rotation.y=yaw;
  return group;
}

const canvas=document.getElementById('c');
const webgl=new T.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true});
webgl.toneMapping=T.ACESFilmicToneMapping;
webgl.setPixelRatio(1);
const scene=new T.Scene(), camera=new T.PerspectiveCamera(72,1,.035,32);
camera.rotation.order='YXZ';
const [fog,sky,ground,warmth,density]=lighting[+(q.get('theme')??1)][+(q.get('floor')??0)];
const brightness=+(q.get('bright')??1);
scene.background=new T.Color(fog);
scene.fog=new T.FogExp2(fog,density);
const ambient=new T.HemisphereLight(sky,ground,.67*brightness);
const torch=new T.PointLight(warmth,17*brightness,10,1.7);
torch.position.set(.22,-.15,-.10);
camera.add(torch); scene.add(camera,ambient);
const fill=new T.DirectionalLight(0x809ca5,.25);
fill.position.set(-3,7,4); scene.add(fill);

const cells=new Set(), key=(x,z)=>x+','+z;
for(let z=0;z<9;z++) cells.add(key(0,z));
cells.add(key(1,3));
const directions=[{dx:1,dz:0,yaw:-Math.PI/2},{dx:-1,dz:0,yaw:Math.PI/2},{dx:0,dz:1,yaw:Math.PI},{dx:0,dz:-1,yaw:0}];
const plain=color=>new T.MeshStandardMaterial({color,roughness:.93});
const filled=new Set(), focus=new T.Vector3(), stage={};

async function build(){
  // dark shell so the hairline gaps between panels show rock-dark, not the fog colour
  scene.add(new T.Mesh(new T.BoxGeometry(40,40,40),new T.MeshBasicMaterial({color:0x0b0a09,side:T.BackSide,fog:false})));
  const floats=new Set(['key','service-key','key-bronze','stone-throw','map-fragment','door-wedge','noise-decoy','oil-flask','paper-sketch','paper-roster','paper-survey','inspection-mirror','plant-key','plant-geiger','plant-flask','plant-helmet']);   // pickups: the game hangs them at y=1 in mid-cell and turns them
  const kind=isWallName(name)?'wall':isFloorName(name)?'floor':wallMounts.has(name)||name in fixedAt?'mount':floats.has(name)||name==='service-fuse'||name==='gate-chain'?'float':name==='service-lamp'||name==='gate-pulley'||name==='tower-bell'||name==='plant-truss'||name==='plant-striplight'||name==='plant-cable-tray'||name==='plant-duct'?'ceil':'prop';
  const attempt=async n=>{ try{ return await load(n); }catch(error){ console.warn('missing',n,error.message); return null; } };
  const subject=await load(name);
  const wall=kind==='wall'?subject:await attempt(q.get('wall')||'crypt-wall');
  const floor=kind==='floor'?subject:await attempt(q.get('floorm')||'crypt-floor');
  const walls=[wall]; for(const n of (q.get('mix')||'').split(',').filter(Boolean)) walls.push(await attempt(n));
  const lid=q.get('ceilm')?await attempt(q.get('ceilm')):null;   // &ceilm=<ceiling tile>: laid upside down overhead
  for(const cell of cells){
    const [x,z]=cell.split(',').map(Number);
    if(floor) scene.add(instance(floor,x+.5,0,z+.5));
    else { const m=new T.Mesh(new T.BoxGeometry(1.2,.05,1.2),plain(0x2b2723)); m.position.set(x+.5,-.025,z+.5); scene.add(m); }
    const top=new T.Mesh(new T.BoxGeometry(1.2,.1,1.2),plain(0x3b3733)); top.position.set(x+.5,2.17,z+.5); scene.add(top);
    if(lid){ const c=instance(lid,x+.5,2.115,z+.5); c.rotation.x=Math.PI; scene.add(c); }
    for(const {dx,dz,yaw} of directions){
      if(cells.has(key(x+dx,z+dz))) continue;
      const solid=key(x+dx,z+dz);
      if(!filled.has(solid)){  // stands in for the solid rock the panel is mounted on
        filled.add(solid);
        const block=new T.Mesh(new T.BoxGeometry(.84,2.12,.84),plain(0x2a2622));
        block.position.set(x+dx+.5,1.06,z+dz+.5); scene.add(block);
      }
      const pick=walls[((x*7+z*13+dx*3+dz*5)%walls.length+walls.length)%walls.length];   // &mix= : a different variant on each panel
      if(pick) scene.add(instance(pick,x+.5+dx*.54,1.06,z+.5+dz*.54,yaw));
    }
  }
  let target=new T.Vector3(.5,1.2,0), position=new T.Vector3(.5,1.48,7.3);
  const views={
    wall:{a:[[.5,1.48,7.6],[.5,1.25,0]],b:[[.92,1.48,4.5],[0,1.15,4.5]],c:[[.72,1.48,5.6],[0,1.0,4.4]],d:[[.6,1.48,6.5],[0,.3,5.4]]},
    floor:{a:[[.5,1.48,7.6],[.5,0,4.6]],b:[[.5,1.48,5],[.5,0,4.3]],c:[[.3,1.0,6],[.6,0,5]]}
  };
  if(kind==='prop'){  // against the dead-end wall, so it can be judged from walking distance
    const px=.5, pz=.5-(.48-subject.depth/2);
    const rig=q.has('walk')?await rigged(name,subject):null;      // &walk : bend the joints in a walk cycle; &walk=<radians> holds one phase
    if(rig){ rig.position.set(px,.012,pz); rig.rotation.y=+(q.get('yaw')??0); scene.add(rig); stage.rig=rig; }
    else scene.add(instance(subject,px,.012,pz,+(q.get('yaw')??0)));   // &yaw= turns the prop (radians)
    const c=[px,subject.height*.55,pz];
    views.prop={a:[[.5,1.48,3.3],c],b:[[.2,1.48,1.75],c],c:[[.66,.95,1.5],c],d:[[.5,1.48,1.05],c]};
    // small things: a is still the walking view, the others come down to them
    if(subject.height<.4) Object.assign(views.prop,{b:[[.3,1.0,pz+.8],c],c:[[.68,.3+subject.height,pz+.5],c],d:[[.36,.12+subject.height*.6,pz+.42],c]});
  }
  if(kind==='ceil'){   // hung under the ceiling
    const c=[.5,2.105-subject.height,2.5];
    stage.model=instance(subject,.5,2.105-subject.height,2.5,Math.PI/2); scene.add(stage.model);
    if(flickering[name]){ stage.lamp=new T.PointLight(flickering[name][1],0,7,1.7); stage.lamp.position.set(.5,2.105-subject.height-.12,2.5); scene.add(stage.lamp); }
    views.ceil={a:[[.5,1.48,5.2],c],b:[[.5,1.48,3.7],c],c:[[.75,1.3,3.1],c],d:[[.5,1.48,2.9],c]};
  }
  if(kind==='float'){
    const px=.5, pz=1.5, c=[px,1.0,pz];
    stage.model=instance(subject,px,1.0,pz,+(q.get('yaw')??.5)); scene.add(stage.model);
    views.float={a:[[.5,1.48,4.2],c],b:[[.4,1.48,2.7],c],c:[[.64,1.3,2.15],c],d:[[.4,1.1,1.93],c]};
  }
  if(kind==='mount'){
    const px=.5-(.48-subject.depth/2), pz=2.5;
    const my=+(q.get('y')??fixedAt[name]??1.17);
    stage.model=instance(subject,px,my,pz,Math.PI/2); stage.out=new T.Vector3(1,0,0);
    if(flickering[name]){ stage.lamp=new T.PointLight(flickering[name][1],0,7,1.7); stage.lamp.position.set(px+.22,my+subject.height*.5,pz); scene.add(stage.lamp); }
    if(view!=='h') scene.add(stage.model);
    const c=[px,my+subject.height*.6,pz];
    views.mount={a:[[.62,1.5,3.0],c],b:[[.9,1.45,2.5],c],c:[[.6,1.5,2.05],c],d:[[.75,1.48,4.6],c],h:[[.5,1.48,6],[.5,1.4,0]]};
    if(view==='h'){
      const hand=new T.Group(); hand.scale.setScalar(.87); hand.position.set(.26,-.27,-.48);
      const held=instance(subject,0,-.29,.015); held.rotation.z=-.15; hand.add(held); camera.add(hand);
      stage.model=held; stage.hand=hand;
    }
  }
  const chosen=(views[kind]??views.wall)[view]??Object.values(views[kind])[0];
  position.set(...(q.get('cam')?.split(',').map(Number)??chosen[0]));
  target.set(...(q.get('look')?.split(',').map(Number)??chosen[1]));
  camera.position.copy(position); camera.lookAt(target); focus.copy(target);
  return subject;
}
function frame(){
  const width=innerWidth,height=innerHeight;
  webgl.setSize(width,height,false); camera.aspect=width/height; camera.updateProjectionMatrix();
  webgl.render(scene,camera);
}
// Look around: drag to orbit the model, wheel to move closer, keys 1-4 for the preset views, H for the
// held torch. The light stays on the camera, as in the game.
function controls(target){
  const offset=camera.position.clone().sub(target), orbit=new T.Spherical().setFromVector3(offset);
  const apply=()=>{
    orbit.phi=Math.min(Math.max(orbit.phi,.15),Math.PI-.15); orbit.radius=Math.min(Math.max(orbit.radius,.25),8);
    camera.position.setFromSpherical(orbit).add(target); camera.lookAt(target); frame();
  };
  let held=null;
  canvas.addEventListener('pointerdown',event=>{ held=[event.clientX,event.clientY]; canvas.setPointerCapture(event.pointerId); });
  canvas.addEventListener('pointerup',()=>{ held=null; });
  canvas.addEventListener('pointermove',event=>{
    if(!held) return;
    orbit.theta-=(event.clientX-held[0])*.006; orbit.phi-=(event.clientY-held[1])*.006;
    held=[event.clientX,event.clientY]; apply();
  });
  canvas.addEventListener('wheel',event=>{ event.preventDefault(); orbit.radius*=event.deltaY>0?1.1:.9; apply(); },{passive:false});
  addEventListener('keydown',event=>{
    const next={1:'a',2:'b',3:'c',4:'d',h:'h'}[event.key.toLowerCase()];
    if(!next) return;
    q.set('v',next); q.delete('cam'); q.delete('look'); location.search=q.toString();
  });
}
// Lighting and putting out the torch. The flame, sparks, smoke and timing live in fire.js; this part
// adds the page's button and keys, the hand movement of the held torch, and the light it gives.
async function kindle(subject){
  const {createFire,emberMaterial}=await import('./fire.js'+bust);
  // flame sits in the burnt-out crown: centre of the topmost vertices
  let sx=0,sz=0,count=0;
  for(const geometry of subject.parts){
    const at=geometry.attributes.position;
    for(let i=0;i<at.count;i++) if(at.getY(i)>subject.height*.92){ sx+=at.getX(i); sz+=at.getZ(i); count++; }
  }
  const anchor=new T.Object3D();
  anchor.position.set(sx/count,subject.height*.935,sz/count);
  stage.model.add(anchor);
  const held=Boolean(stage.hand);
  camera.updateMatrixWorld(true);
  const out=held?new T.Vector3(-.8,0,-.25).transformDirection(camera.matrixWorld):stage.out;
  const fire=createFire(T,{anchor,scene,scale:held?.87:1,out,lead:held?.42:.05,strength:held?0:6.5,smokeSize:held?.7:1});
  const ember=subject.emissive?emberMaterial(T,subject.material,subject.emissive):null;
  let own=true, time=0;
  const button=document.getElementById('fire');
  const toggle=()=>{
    // the gust comes from the viewer's side, so the flame visibly bends across the picture
    const side=new T.Vector3(held?-1:.75,0,held?0:-.55).transformDirection(camera.matrixWorld);
    fire.toggle(side);
  };
  if(button){ button.hidden=q.has('clean'); button.addEventListener('click',toggle); }
  addEventListener('keydown',event=>{
    const pressed=event.key.toLowerCase();
    if(pressed==='l') toggle();
    if(pressed==='k'&&!held) own=!own;
  });
  if(q.get('lit')==='1') fire.setLit(true);
  const labels={out:'Light the torch (L)',lighting:'Lighting…',burning:'Put it out (L)',dying:'Putting out…'};
  const pulse=(t,at)=>t>at?Math.exp(-(t-at)*14):0;
  const ease=(a,b,x)=>{ const k=Math.min(1,Math.max(0,(x-a)/(b-a))); return k*k*(3-2*k); };
  const pose=()=>{
    const {hand,model}=stage, clock=fire.clock;
    let x=.26, y=-.27+Math.sin(time*2.8)*.004, turn=-.15, tip=0;
    if(fire.state==='lighting'){
      // the head is brought in toward the middle and steadied; each flint strike knocks it
      const t=clock-fire.lead, lift=ease(0,.38,clock)*(1-ease(fire.lead+1.4,fire.lead+2.2,clock));
      const knock=pulse(t,0)+pulse(t,.33)+pulse(t,.66);
      x-=.06*lift; y-=.03*lift+.012*knock; turn+=.5*lift-.07*knock; tip=-.28*lift;
    } else if(fire.state==='dying'){
      // two sharp shakes that whip the flame off
      const swing=clock<.14?ease(0,.14,clock):clock<.3?1-.3*ease(.14,.3,clock):clock<.46?.7+.3*ease(.3,.46,clock):1-ease(.46,.92,clock);
      y-=.05*swing; turn-=.7*swing; tip=.25*swing;
    }
    hand.position.set(x,y,-.48); model.rotation.set(tip,0,turn);
  };
  return dt=>{
    time+=dt;
    if(held) pose();
    fire.update(dt,camera,canvas.height);
    ember?.set(fire.ember,time);
    // held: the flame is the player's light, as in the game (17 x light). On the wall it has its own.
    torch.intensity=17*brightness*(held?fire.level:own?1:0);
    fire.exposure=held?Math.min(1,fire.level):own?1:0;
    if(button&&button.textContent!==labels[fire.state]){ button.textContent=labels[fire.state]; button.disabled=fire.state==='lighting'||fire.state==='dying'; }
    stage.fire=fire;
  };
}
build().then(async subject=>{
  const target=new T.Vector3(); camera.getWorldDirection(target);
  target.multiplyScalar(camera.position.distanceTo(focus)).add(camera.position);
  if(view!=='h') controls(target);
  const animate=burning.has(name)&&stage.model?await kindle(subject):null;
  const note=document.getElementById('note');
  if(note&&!q.has('clean')) note.textContent=`${name} · ${subject.triangles} triangles · view ${view} · drag to look around, wheel to zoom, keys 1-4 change view`+(stage.rig?' · walk test: joints animated':'')+(stage.lamp?' · this lamp lights the scene and flickers':'')
    +(wallMounts.has(name)?', H = held in hand':'')+(animate?', L = light / put out'+(view==='h'?'':', K = your own light on/off'):'');
  if(q.has('own')&&!stage.lamp){ torch.intensity=17*brightness*(+q.get('own')); frame(); }   // &own=<0..1> on anything else: how it looks with the player's light turned down
  if(stage.lamp){   // the lamp is the light here: the player's own light is turned down so its flicker shows (&own=1 keeps it)
    const [kind]=flickering[name], glow=+(q.get('glow')??1), steady=q.has('steady'), hold=q.get('flicker');
    torch.intensity=17*brightness*(+(q.get('own')??.12));
    const set=t=>{ const level=steady?1:flicker(t,3,kind); subject.material.emissiveIntensity=glow*(.15+1.6*level); stage.lamp.intensity=9*level; };
    if(hold!==null&&hold!==''&&!isNaN(+hold)) set(+hold);      // &flicker=<seconds> holds one moment (for screenshots)
    else { const t0=performance.now(); const beat=now=>{ set((now-t0)/1000); frame(); requestAnimationFrame(beat); }; requestAnimationFrame(beat); }
  }
  if(stage.rig){
    const bones=stage.rig.userData.bones, fixed=q.get('walk');
    if(fixed!==''&&fixed!==null&&!isNaN(+fixed)&&fixed!=='1'){ walk(bones,+fixed); }
    else { const t0=performance.now(); const step=now=>{ walk(bones,(now-t0)/1000*4.2); frame(); requestAnimationFrame(step); }; requestAnimationFrame(step); }
  }
  frame();
  if(animate){
    let last=performance.now();
    const tick=now=>{ animate(Math.min(.05,(now-last)/1000)); last=now; frame(); requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
    window.fire=()=>stage.fire;
  }
  requestAnimationFrame(()=>{ frame(); document.title=`ready ${name} ${subject.triangles} tris`; });
  addEventListener('resize',frame);
}).catch(error=>{ document.title='error '+error.message; console.error(error); });
