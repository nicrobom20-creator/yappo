import {
  AdditiveBlending, BoxGeometry, BufferGeometry, Color, Float32BufferAttribute, Group,
  IcosahedronGeometry, InstancedMesh, Matrix4, Mesh, MeshBasicMaterial, Object3D, OrthographicCamera,
  PlaneGeometry, Scene, ShaderMaterial, TextureLoader, TorusKnotGeometry, WebGLRenderer,
} from "three";

// A softly bevelled strip catches the studio lights along both edges.
function band(segments: number) {
  const shape = [[-.045,-.019],[-.038,-.025],[.036,-.025],[.046,-.016],[.046,.016],[.036,.025],[-.038,.025],[-.045,.019]];
  const vertices: number[] = [], indices: number[] = [];
  const stride=shape.length, count=segments*stride;
  for (let i=0; i<segments; ++i) {
    const t=i*2*Math.PI/segments;
    shape.forEach(([r,z], j) => {
      vertices.push((1+r)*Math.cos(t), (1+r)*Math.sin(t), z);
      const a=i*stride+j, c=i*stride+(j+1)%stride;
      indices.push(a,(a+stride)%count,c,c,(a+stride)%count,(c+stride)%count);
    });
  }
  const geo=new BufferGeometry();
  geo.setAttribute("position",new Float32BufferAttribute(vertices,3));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

const vertexShader = `
varying vec3 vNormal, pos;
void main(){
  vec4 p=vec4(position,1.);
  vec3 n=normal;
  #ifdef USE_INSTANCING
    p=instanceMatrix*p;
    n=mat3(instanceMatrix)*n;
  #endif
  vNormal=normalize(normalMatrix*n);
  pos=(modelViewMatrix*p).xyz;
  gl_Position=projectionMatrix*vec4(pos,1.);
}`;

// A procedural strip-light environment. No HDR texture, postprocessing or
// framebuffer readback on mobile. Colors are composed in display space.
const fragmentShader = `
varying vec3 vNormal, pos;
uniform float time, heat, crystal, ready;
uniform sampler2D glass;
float soft(float v, float w) {return exp(-abs(v)/w);}
void main(){
  vec3 n=normalize(vNormal);
  vec3 r=reflect(vec3(0.,0.,-1.),n);
  float swing=.24*sin(time*.45)+.3*pos.y;
  float u=sin(5.*r.x+2.6*r.z+pos.x+swing)+.35*sin(8.*r.y+pos.x);
  float v=sin(4.5*r.y-2.5*r.z+pos.x*2.+time*.27);
  float l=soft(u,.08)+.6*soft(v,.06)+.16*soft(u-.45,.21);
  float f=pow(1.-abs(n.z),2.);
  vec3 violet=mix(vec3(.26,.17,1.),vec3(.95,.11,.44),heat);
  vec3 rose=vec3(1.,.26,.49);
  vec3 side=mix(violet,rose,smoothstep(-.9,.95,pos.x-.6*pos.y));
  vec3 col=.011+.026*side+mix(.09*side,.31*side,.5+.5*r.y)*pow(abs(v),4.);
  col+=l*(vec3(.63,.58,.77)+.35*side)+f*(vec3(.3)+side*.4);
  col+=vec3(.8,.71,.83)*(soft(v+.5,.022)+soft(u+.72,.033));
  col+=vec3(.52,.63,1.)*pow(max(0.,dot(r,normalize(vec3(-.2,.95,.1)))),25.);
  col+=side*.35*soft(r.x-.2,.09);
  if(crystal>0.){
    vec3 iridescence=.5+.5*cos(vec3(2.4,.4,0.)+r.y*5.+r.x*4.+pos.x*3.+time*.62);
    col=mix(col,iridescence*iridescence*.69+vec3(.02,.07,.17)+l*1.12+f*.23,.68);
    col+=mix(vec3(.08,.39,.2),vec3(.55,.04,.06),heat)*pow(max(0.,n.z),4.);
  }
  if (crystal>1.5 && ready>0.) {
    // Blender-baked glass projected over the faceted rotating centre.
    vec3 glassLight = texture2D(glass, .5+pos.xy*.84+n.xy*.032).rgb;
    col=col*.48+glassLight*glassLight*vec3(.39+heat*.36,.74-heat*.47,.65);
  }
  gl_FragColor=vec4(col,1.);
}`;

function halo(color: string, size: number) {
  const plane=new Mesh(new PlaneGeometry(size,size),new ShaderMaterial({
    uniforms:{ tint:{value:new Color(color)} },
    vertexShader:`varying vec2 p; void main(){p=uv-.5;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:`varying vec2 p;uniform vec3 tint;void main(){float d=length(p)*2.;
      gl_FragColor=vec4(tint,pow(max(0.,1.-d),3.));}`,
    transparent:true,blending:AdditiveBlending,depthWrite:false,depthTest:false,
  }));
  return plane;
}

export function sphere(canvas: HTMLCanvasElement) {
  const renderer=new WebGLRenderer({canvas,alpha:true,antialias:true,powerPreference:"low-power"});
  const camera=new OrthographicCamera(-1.68,1.68,1.39,-1.39,.1,20);
  camera.position.z=6;
  const scene=new Scene(), shell=new Group(), core=new Group(), rig=new Group();
  scene.add(rig);
  rig.add(shell,core);
  const time={value:0}, heat={value:0};
  const ready={value:0};
  const glass = new TextureLoader().load("/partners-art/core.webp", () => { ready.value=1; });
  const finish=(crystal:number)=>new ShaderMaterial({
    vertexShader,fragmentShader,uniforms:{time,heat,ready,glass:{value:glass},crystal:{value:crystal}},
  });
  const metal=finish(0), pearl=finish(1);
  // These meshes are closed. Cull their back faces and keep sub-pixel bevels
  // without drawing the desktop mesh in the small balance widget.
  const compact=canvas.clientWidth<540;
  const strips=new InstancedMesh(band(compact ? 48 : 72),metal,14);
  shell.add(strips);
  const gem=new IcosahedronGeometry(.379,compact ? 6 : 9);
  const points=gem.getAttribute("position");
  for(let i=0;i<points.count;i++){
    const x=points.getX(i), y=points.getY(i), z=points.getZ(i);
    const k=1+.088*Math.sin(24*x+16*y)*Math.sin(z*30-9*x)+.062*Math.sin(y*31+z*13);
    points.setXYZ(i,k*x,k*y,k*z);
  }
  gem.computeVertexNormals();
  core.add(new Mesh(gem,finish(2)));
  const strands=new Mesh(new TorusKnotGeometry(.329,.036,compact ? 160 : 224,6,5,7),pearl);
  core.add(strands);
  const cage=new Mesh(new TorusKnotGeometry(.373,.012,compact ? 176 : 240,5,8,11),metal);
  core.add(cage);
  const ticks=new InstancedMesh(new BoxGeometry(1,1,1),new MeshBasicMaterial(),168);
  ticks.frustumCulled=strips.frustumCulled=false;
  scene.add(ticks);
  const light=halo("#9b72ff",2.4),heart=halo("#aeffe5",.92);
  scene.add(light,heart);
  const shines=[halo("#ffeeff",.45),halo("#ab83ff",.7),halo("#ff519d",.83)];
  shell.add(...shines);
  const item=new Object3D(),tmp=new Matrix4(), orbit=new Matrix4(), color=new Color();
  function draw(t:number,phase:number,turn:number,tilt:number) {
    const open=Math.min(phase,1), spread=Math.max(0,phase-1);
    time.value=t;
    heat.value=spread;
    light.material.uniforms.tint.value.setRGB(.13+spread*.44,.065,.46-spread*.31);
    heart.material.uniforms.tint.value.setRGB(.04+spread*.38,.41-spread*.31,.24);
    rig.rotation.set(.16+tilt*.23,.14+turn*.46,0);
    shell.rotation.set(.25+Math.sin(t*.41)*.08,-.24+.4*open,-.95+.87*open+.12*spread);
    core.rotation.set(.33*t+tilt,t*.24+turn,.19*t);
    strands.rotation.z=t*.22;
    cage.rotation.y=-t*.3;
    for(let i=0;i<strips.count;i++) {
      const k=(i+.5)/strips.count, u=2*k-1;
      const radius=1.015-open*(.19*u*u+.1)-spread*(.1+.44*u*u);
      item.scale.set(radius,radius,1-.42*open);
      item.position.set(u*open*(1.09+spread*.39),0,0);
      item.rotation.set(0,(k*Math.PI+.48*Math.sin(t*.25))*(1-open)+open*(1.26+.23*spread+.07*Math.sin(t+i*.58)),0);
      item.updateMatrix();
      strips.setMatrixAt(i,item.matrix);
    }
    strips.instanceMatrix.needsUpdate=true;
    shines.forEach((star,i)=>{
      const a=[1.43,3.54,.02][i]+.1*Math.sin(t+i);
      star.position.set(Math.cos(a),Math.sin(a),.21);
      star.scale.setScalar(.85+.21*Math.sin(t*1.6+i));
    });
    const azimuth= -.18+.55*open + .057*Math.cos(t*.32);
    const inclination=.34+.07*Math.sin(t*.4)+open*.47;
    orbit.makeRotationZ(azimuth).multiply(tmp.makeRotationX(inclination));
    for(let i=0;i<ticks.count;i++){
      const k=i/ticks.count, a=k*2*Math.PI;
      const amp=.04+.22*Math.pow(.5+.5*Math.sin(7*a+t*1.27)*Math.cos(2*a-t*.53),2);
      const h=amp+spread*(.145+.15*Math.sin(5*a-t*1.4));
      item.position.set(1.34*Math.cos(a),0,1.34*Math.sin(a));
      item.rotation.set(0,-a,0);
      item.scale.set(.022-spread*.011,h,.021);
      item.updateMatrix();
      item.matrix.premultiply(orbit);
      if(spread>0){
        const e=item.matrix.elements;
        item.matrix.setPosition(e[12]*(1-spread)+(k-.5)*3.29*spread,e[13]*(1-spread)+(-1.16+h*.5)*spread,e[14]*(1-spread));
      }
      ticks.setMatrixAt(i,item.matrix);
      color.setRGB(.54+.43*Math.cos(a*2.15+t*.6)+spread*.19,.125+amp*1.4,.51-.29*Math.cos(a*3.1));
      ticks.setColorAt(i,color);
    }
    ticks.instanceMatrix.needsUpdate=true;
    if(ticks.instanceColor) ticks.instanceColor.needsUpdate=true;
    renderer.render(scene,camera);
  }
  return {
    draw,
    resize(w:number,h:number,level:number) {
      const dpr=Math.min(devicePixelRatio,[1.65,1.3,1][level],[1152,768,512][level]/w);
      const width=Math.round(w*dpr), height=Math.round(h*dpr);
      // setSize also discards the existing drawing buffer on a no-op resize.
      if (canvas.width!==width || canvas.height!==height) renderer.setSize(width,height,false);
    },
    dispose(){
      scene.traverse(obj=>{
        if(obj instanceof Mesh) {
          obj.geometry.dispose();
          obj.material.dispose();
          if(obj instanceof InstancedMesh) obj.dispose();
        }
      });
      glass.dispose();
      renderer.dispose();
    }
  };
}
