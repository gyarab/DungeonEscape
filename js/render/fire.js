// Torch fire for ClaudeTextures models: flame, sparks, smoke, light and the two animations
// (lighting with flint strikes, putting out with a gust). Everything is procedural - no textures.
// It takes the three.js module as an argument, so it can be moved into the game unchanged.
//
//   const fire=createFire(T,{anchor,scene,scale,out,lead,ceiling});
//   fire.ignite(); fire.extinguish(direction); fire.update(dt,camera,pixelHeight);
//   fire.level   0..1 light output (drive the player's light with it when the torch is held)
//   fire.ember   0..1.3 glow of the charred head (feed the model's emissive map)
//   fire.state   'out' | 'lighting' | 'burning' | 'dying'

const noiseGLSL=`
float hash(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
float noise(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+vec2(1.,1.)),f.x),f.y); }
float fbm(vec2 p){ float a=.5,s=0.; for(int i=0;i<4;i++){ s+=a*noise(p); p=p*2.03+17.1; a*=.5; } return s; }`;

// Billboard locked to the world's up axis: the flame always rises, whatever the torch's tilt.
const flameVertex=`
uniform float uWidth,uHeight,uPush; uniform vec3 uLean;
varying vec2 vUv;
void main(){
  vUv=uv;
  vec4 base=modelViewMatrix*vec4(0.,0.,0.,1.);
  vec3 up=normalize((viewMatrix*vec4(0.,1.,0.,0.)).xyz);
  vec3 right=normalize(cross(up,vec3(0.,0.,1.)));
  float s=length(modelMatrix[1].xyz);
  vec3 lean=(viewMatrix*vec4(uLean,0.)).xyz;
  vec3 p=base.xyz+right*((uv.x-.5)*uWidth*s)+up*(uv.y*uHeight*s)+lean*(uv.y*uv.y)*s;
  p+=normalize(-base.xyz)*uPush*s;   // toward the eye, so it stays centred on the head at the screen edge
  gl_Position=projectionMatrix*vec4(p,1.);
}`;
const flameFragment=`
precision highp float;
uniform float uTime,uPower,uSeed,uGust,uAlpha;
varying vec2 vUv;
${noiseGLSL}
void main(){
  float x=(vUv.x-.5)*2., y=vUv.y, t=uTime;
  float reach=mix(.16,.9,min(uPower,1.))*(.86+.2*noise(vec2(t*3.3,uSeed)))*(1.+.12*max(uPower-1.,0.)*4.);
  float yy=y/reach;
  // the body sways more the higher it gets; a gust shreds it
  x+=(fbm(vec2(y*2.6-t*2.2,uSeed*7.+t*.4))-.47)*(1.0+1.6*uGust)*yy;
  float w=(.5+.3*yy)*pow(max(1.-yy,0.),1.05)*mix(.6,1.,min(uPower,1.));
  float d=1.-abs(x)/max(w,.001);
  float n1=fbm(vec2(x*2.4+uSeed,y*3.6-t*3.0));
  float n2=fbm(vec2(x*5.5-uSeed,y*8.0-t*4.8));
  float e=d-(n1*.95+n2*.5-.38)*(.34+1.45*yy+.5*uGust);
  e*=smoothstep(0.,.11,y);
  float a=smoothstep(0.,.42,e)*smoothstep(0.,.1,uPower);
  if(a<.004) discard;
  float heat=clamp(e*(1.45-.75*yy)*(.8+.45*n2),0.,1.);
  vec3 col=mix(vec3(.62,.07,.01),vec3(1.,.36,.035),smoothstep(0.,.22,heat));
  col=mix(col,vec3(1.,.66,.16),smoothstep(.18,.5,heat));
  col=mix(col,vec3(1.,.93,.62),smoothstep(.5,.9,heat));
  // thin and see-through at the edges and the tip, dense in the body
  float body=a*(.55+.45*smoothstep(.1,.6,heat));
  gl_FragColor=vec4(col*body*uAlpha,body*.6*uAlpha);
}`;
const haloFragment=`
precision highp float;
uniform float uPower; varying vec2 vUv;
void main(){
  vec2 p=(vUv-vec2(.5,.38))*2.;
  float a=exp(-dot(p,p)*5.5)*uPower;
  gl_FragColor=vec4(vec3(1.,.52,.16)*a*.2,1.);
}`;
const sparkVertex=`
attribute float aT,aSize; uniform float uPx; varying float vT;
void main(){
  vT=aT;
  vec4 mv=modelViewMatrix*vec4(position,1.);
  gl_Position=projectionMatrix*mv;
  gl_PointSize=aT>=1.?0.:max(2.2,aSize*uPx/-mv.z);
}`;
const sparkFragment=`
precision highp float; varying float vT;
void main(){
  float r=length(gl_PointCoord-.5)*2.;
  float a=smoothstep(1.,.15,r)*(1.-vT*vT);
  vec3 col=mix(vec3(1.,.92,.66),vec3(1.,.33,.04),smoothstep(.05,.7,vT));
  gl_FragColor=vec4(col*1.5,a);
}`;
const smokeVertex=`
attribute float aT,aSize,aSeed,aAlpha; uniform float uPx,uMax; varying float vT,vSeed,vAlpha;
void main(){
  vT=aT; vSeed=aSeed; vAlpha=aAlpha;
  vec4 mv=modelViewMatrix*vec4(position,1.);
  gl_Position=projectionMatrix*mv;
  gl_PointSize=aT>=1.?0.:min(uMax,aSize*uPx/-mv.z);
}`;
const smokeFragment=`
precision highp float; uniform vec3 uColor,uWarm; varying float vT,vSeed,vAlpha;
${noiseGLSL}
void main(){
  vec2 p=gl_PointCoord-.5;
  float turn=vSeed*6.283+vT*(vSeed-.5)*3.;
  p=mat2(cos(turn),-sin(turn),sin(turn),cos(turn))*p;
  float r=length(p)*2.;
  float n=fbm(p*3.2+vSeed*31.);
  float a=smoothstep(0.,.75,(1.-r)+(n-.5)*1.0)*smoothstep(1.,.6,r)*smoothstep(0.,.1,vT)*pow(1.-vT,1.2)*vAlpha;
  if(a<.004) discard;
  // young smoke just above the head is lit from below by the flame or the embers
  gl_FragColor=vec4((uColor+uWarm*(1.-smoothstep(0.,.32,vT)))*(.75+.5*n),a);
}`;

// piecewise-linear timeline: line(t,[[time,value],...])
const line=(t,points)=>{
  if(t<=points[0][0]) return points[0][1];
  for(let i=1;i<points.length;i++){
    const [t1,v1]=points[i];
    if(t<t1){ const [t0,v0]=points[i-1]; return v0+(v1-v0)*(t-t0)/(t1-t0); }
  }
  return points[points.length-1][1];
};

export function createFire(T,{anchor,scene,scale=1,out=new T.Vector3(0,0,1),lead=.05,ceiling=2.07,strength=6.5,smokeSize=1}){
  const random=(a=1,b)=>b===undefined?(Math.random()*2-1)*a:a+Math.random()*(b-a);
  const shared={uTime:{value:0},uPower:{value:0},uGust:{value:0},uLean:{value:new T.Vector3()}};
  const flameLayer=({width,height,push,seed,alpha,order})=>{
    const material=new T.ShaderMaterial({
      uniforms:{...shared,uWidth:{value:width},uHeight:{value:height},uPush:{value:push},uSeed:{value:seed},uAlpha:{value:alpha}},
      vertexShader:flameVertex,fragmentShader:flameFragment,transparent:true,depthWrite:false,
      blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneMinusSrcAlphaFactor,side:T.DoubleSide
    });
    const mesh=new T.Mesh(new T.PlaneGeometry(1,1,1,14),material);
    mesh.geometry.translate(0,.5,0);
    mesh.frustumCulled=false; mesh.renderOrder=order;
    return mesh;
  };
  // the main body rises out of the burnt crown; a second, shorter layer licks round the outside of it
  const body=flameLayer({width:.3,height:.37,push:0,seed:3.7,alpha:1,order:11});
  const licks=flameLayer({width:.24,height:.21,push:.05,seed:8.1,alpha:.75,order:12});
  licks.position.y=-.045;
  const halo=new T.Mesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({
    uniforms:{...shared,uWidth:{value:1.1},uHeight:{value:1.1},uPush:{value:0}},
    vertexShader:flameVertex,fragmentShader:haloFragment,transparent:true,depthWrite:false,depthTest:false,
    blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneFactor
  }));
  halo.geometry.translate(0,.5,0); halo.position.y=-.3; halo.frustumCulled=false; halo.renderOrder=10;
  anchor.add(body,licks,halo);
  const light=new T.PointLight(0xff9a48,0,7.5,1.7);
  scene.add(light);

  const pool=(count,extra)=>{
    const geometry=new T.BufferGeometry(), data={position:new Float32Array(count*3)};
    geometry.setAttribute('position',new T.BufferAttribute(data.position,3));
    for(const name of ['aT','aSize',...extra]){
      data[name]=new Float32Array(count); if(name==='aT') data[name].fill(1);
      geometry.setAttribute(name,new T.BufferAttribute(data[name],1));
    }
    return {count,geometry,data,velocity:new Float32Array(count*3),age:new Float32Array(count),life:new Float32Array(count),
      pull:new Float32Array(count),grow:new Float32Array(count),next:0};
  };
  const sparks=pool(220,[]), smoke=pool(160,['aSeed','aAlpha']);
  const sparkPoints=new T.Points(sparks.geometry,new T.ShaderMaterial({uniforms:{uPx:{value:600}},vertexShader:sparkVertex,
    fragmentShader:sparkFragment,transparent:true,depthWrite:false,blending:T.AdditiveBlending}));
  const smokePoints=new T.Points(smoke.geometry,new T.ShaderMaterial({uniforms:{uPx:{value:600},uMax:{value:900},uColor:{value:new T.Color(.2,.2,.2)},uWarm:{value:new T.Color(0,0,0)}},
    vertexShader:smokeVertex,fragmentShader:smokeFragment,transparent:true,depthWrite:false}));
  for(const points of [sparkPoints,smokePoints]){ points.frustumCulled=false; scene.add(points); }
  smokePoints.renderOrder=9; sparkPoints.renderOrder=13;

  const head=new T.Vector3(), before=new T.Vector3(), motion=new T.Vector3(), wind=new T.Vector3(), lean=new T.Vector3();
  let primed=false;
  const emit=(p,x,y,z,vx,vy,vz,life,size,pull,more={})=>{
    const i=p.next; p.next=(i+1)%p.count;
    p.data.position.set([x,y,z],i*3); p.velocity.set([vx,vy,vz],i*3);
    p.age[i]=0; p.life[i]=life; p.pull[i]=pull; p.data.aSize[i]=size; p.data.aT[i]=0; p.grow[i]=more.grow??0;
    if(p.data.aSeed){ p.data.aSeed[i]=Math.random(); p.data.aAlpha[i]=more.alpha??.25; }
  };
  const spark=(spread,vx,vy,vz,speed,life,size,pull,rise=0)=>emit(sparks,
    head.x+random(spread),head.y+rise+random(spread),head.z+random(spread),
    vx+random(speed),vy+random(speed),vz+random(speed),life,size*scale,pull);
  const puff=(alpha,size,growth,life)=>emit(smoke,
    head.x+random(.018)*scale,head.y+random(.01,.05)*scale,head.z+random(.018)*scale,
    random(.05)+wind.x*shared.uGust.value*.35+out.x*.04,random(.32,.58),random(.05)+wind.z*shared.uGust.value*.35+out.z*.04,
    life,size*scale*smokeSize,0,{alpha,grow:growth*scale*smokeSize});

  let state='out', clock=0, time=0, flash=0, power=0, ember=0, cooling=99, smokeDebt=0, fired=0;
  // three flint strikes beside the head; the third one catches
  const strike=index=>{
    flash=index===2?1:.7;
    const sx=out.x*.05*scale, sz=out.z*.05*scale;
    for(let n=0;n<16+index*7;n++){
      const i=sparks.next;
      spark(.006,-out.x*.5,.55,-out.z*.5,1.5,random(.16,.5),random(.005,.009),7);
      sparks.data.position[i*3]+=sx; sparks.data.position[i*3+2]+=sz;
    }
  };
  const api={
    light,
    get state(){ return state; },
    get clock(){ return clock; },
    get lead(){ return lead; },
    get level(){ return api._level; },
    get ember(){ return ember; },
    _level:0,
    exposure:1,   // how much other light (the player's own) falls on the smoke, 0..1
    ignite(){ if(state==='out'){ state='lighting'; clock=0; fired=0; } },
    extinguish(direction){
      if(state!=='burning') return;
      state='dying'; clock=0; fired=0;
      wind.copy(direction??out).setY(0);
      if(wind.lengthSq()<1e-6) wind.set(1,0,0);
      wind.normalize();
    },
    toggle(direction){ if(state==='out') api.ignite(); else if(state==='burning') api.extinguish(direction); },
    setLit(lit){ state=lit?'burning':'out'; clock=0; cooling=99; ember=lit?1:0; },
    update(dt,camera,pixelHeight){
      time+=dt; clock+=dt;
      anchor.getWorldPosition(head);
      if(primed) motion.copy(head).sub(before).divideScalar(Math.max(dt,1e-4)); else primed=true;
      before.copy(head);
      let gust=0, smokeRate=0, heavy=false;
      if(state==='lighting'){
        const t=clock-lead;
        while(fired<3&&t>=fired*.33) strike(fired++);
        power=line(t,[[.68,0],[.76,.1],[1.0,.16],[1.35,.3],[1.75,1.16],[2.05,.95],[2.3,1]]);
        if(t>.68&&t<1.4) power*=1+.22*Math.sin(t*37)*Math.sin(t*11);
        ember=line(t,[[.64,0],[.8,.4],[1.6,1]]);
        if(t>.7&&t<1.5) smokeRate=7;
        if(t>=2.3){ state='burning'; clock=0; }
      } else if(state==='burning'){
        power=1+.05*Math.sin(time*2.3)+.03*Math.sin(time*5.1+1);
        ember=1; smokeRate=4;
        if(Math.random()<dt*1.7) spark(.02,0,.75,0,.22,random(.6,1.4),random(.004,.006),-.6,random(.06,.2)*scale);
      } else if(state==='dying'){
        const t=clock;
        gust=line(t,[[0,0],[.1,1],[.5,1],[1.0,0]]);
        power=line(t,[[0,1],[.18,.6],[.42,.2],[.58,.42],[.75,.12],[.92,0]]);
        ember=1+.3*gust;
        for(const [at,count] of [[.08,14],[.3,9]]) if(fired<(at<.2?1:2)&&t>=at){
          fired++;
          for(let n=0;n<count;n++) spark(.02,wind.x*2.2,.5,wind.z*2.2,.7,random(.4,1.0),random(.004,.007),3.5,.03*scale);
        }
        if(t>.3){ smokeRate=34; heavy=true; }
        if(t>=.92){ state='out'; clock=0; cooling=0; power=0; }
      } else {
        power=0; cooling+=dt;
        ember=cooling>30?0:Math.exp(-cooling/2.7)*(.93+.07*Math.sin(time*3.1));
        if(ember<.012) ember=0;
        smokeRate=cooling<9?34*Math.exp(-cooling/1.5)+(ember>.1?5:0):0; heavy=true;
      }
      smokeDebt+=smokeRate*dt;
      while(smokeDebt>=1){
        smokeDebt-=1;
        if(heavy) puff(random(.3,.46),.085,random(.12,.19),random(2.6,4.4));
        else puff(random(.08,.13),.06,random(.09,.13),random(1.3,2.2));
      }
      flash=Math.max(0,flash-dt*8);
      const flicker=1+.06*Math.sin(time*13)+.035*Math.sin(time*27)+.03*Math.sin(time*41.3+2);
      api._level=Math.min(1.25,Math.pow(Math.max(power,0),1.35)*flicker+flash*.3+Math.min(ember,1)*.012);
      shared.uTime.value=time; shared.uPower.value=power; shared.uGust.value=gust;
      // the flame trails behind a moving torch and bends with the gust
      lean.copy(motion).multiplyScalar(-.07).clampLength(0,.22).addScaledVector(wind,gust*.24*(1+.25*Math.sin(time*31)));
      lean.y=Math.min(lean.y,0)-gust*.05;
      shared.uLean.value.lerp(lean,Math.min(1,dt*14));
      body.visible=licks.visible=halo.visible=power>.01;
      light.intensity=strength*api._level;
      light.position.copy(head).addScaledVector(out,.04*scale); light.position.y+=.11*scale*Math.min(1,power+.3);

      for(const p of [sparks,smoke]){
        const {position,aT,aSize}=p.data, isSmoke=p===smoke;
        for(let i=0;i<p.count;i++){
          if(aT[i]>=1) continue;
          p.age[i]+=dt;
          const k=i*3;
          if(p.age[i]>=p.life[i]){ aT[i]=1; continue; }
          aT[i]=p.age[i]/p.life[i];
          if(isSmoke){
            const seed=p.data.aSeed[i];
            p.velocity[k]+=Math.sin(seed*40+time*1.3)*.07*dt; p.velocity[k+2]+=Math.cos(seed*29+time*1.1)*.07*dt;
            p.velocity[k+1]+=(.2-p.velocity[k+1])*dt*.9;
            const room=(ceiling-.04-position[k+1])/.4;   // slows and spreads under the ceiling
            const rise=p.velocity[k+1]*Math.min(1,Math.max(.03,room));
            if(room<1){ p.velocity[k]*=1+dt*.5; p.velocity[k+2]*=1+dt*.5; }
            position[k]+=p.velocity[k]*dt; position[k+1]+=rise*dt; position[k+2]+=p.velocity[k+2]*dt;
            aSize[i]+=p.grow[i]*dt;
          } else {
            const drag=1-Math.min(1,dt*2.2);
            p.velocity[k]*=drag; p.velocity[k+2]*=drag; p.velocity[k+1]=p.velocity[k+1]*drag-p.pull[i]*dt;
            position[k]+=p.velocity[k]*dt; position[k+1]+=p.velocity[k+1]*dt; position[k+2]+=p.velocity[k+2]*dt;
          }
        }
        for(const attribute of Object.values(p.geometry.attributes)) attribute.needsUpdate=true;
      }
      const px=pixelHeight/(2*Math.tan(camera.fov*Math.PI/360));
      sparkPoints.material.uniforms.uPx.value=px; smokePoints.material.uniforms.uPx.value=px;
      const glow=.035+.26*api.exposure+.22*Math.min(1,power);   // grey, as bright as the light that reaches it
      smokePoints.material.uniforms.uColor.value.setRGB(glow*1.04,glow,glow*.97);
      const warm=.3*Math.min(1,power)+.2*Math.min(1,ember);
      smokePoints.material.uniforms.uWarm.value.setRGB(warm,warm*.42,warm*.12);
      smokePoints.material.uniforms.uMax.value=pixelHeight*.75;
    }
  };
  return api;
}

// Makes a model's emissive map behave like cooling embers: the hottest cracks stay lit longest,
// and the glow shimmers. `level` is fire.ember.
export function emberMaterial(T,material,emissiveMap){
  emissiveMap.colorSpace=T.SRGBColorSpace;
  material.emissiveMap=emissiveMap; material.emissive=new T.Color(1,1,1);
  const uniforms={uEmber:{value:0},uEmberTime:{value:0}};
  material.onBeforeCompile=shader=>{
    Object.assign(shader.uniforms,uniforms);
    shader.fragmentShader=shader.fragmentShader
      .replace('#include <common>','#include <common>\nuniform float uEmber,uEmberTime;')
      .replace('#include <emissivemap_fragment>',`
        vec3 emberTexel=texture2D(emissiveMap,vEmissiveMapUv).rgb;
        float emberHeat=max(emberTexel.r,emberTexel.g*3.);
        float emberCut=(1.-min(uEmber,1.))*.8;
        float emberPulse=.8+.2*sin(uEmberTime*5.3+vEmissiveMapUv.x*90.+vEmissiveMapUv.y*70.)*sin(uEmberTime*1.7+vEmissiveMapUv.y*40.);
        totalEmissiveRadiance=emberTexel*smoothstep(emberCut,emberCut+.3,emberHeat)*uEmber*emberPulse*7.;`);
  };
  material.needsUpdate=true;
  return {set(level,time){ uniforms.uEmber.value=level; uniforms.uEmberTime.value=time; }};
}
