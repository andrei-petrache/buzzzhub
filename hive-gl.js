/* 🐝 The Hive's graphics engine: a small WebGL2 renderer written for BuzzzHub, no libraries.
   Instanced meshes, 12 point lights, soft shadows, HDR with bloom, a living sky and particles.
   hive.js describes the world every frame: G.begin() → G.draw(...) / G.spark(...) → G.end(view). */
window.HiveGL = function(canvas){
  const gl = canvas.getContext('webgl2', {antialias:false, alpha:false, powerPreference:'high-performance'});
  if (!gl) return null;
  const HDR = !!gl.getExtension('EXT_color_buffer_float');

  // ------------------------------------------------------------ matrices (column-major, pooled per frame)
  const pool = []; let used = 0;
  const M = () => pool[used] ? pool[used++] : (pool[used++] = new Float32Array(16));
  const ident = () => { const o = M(); o.fill(0); o[0] = o[5] = o[10] = o[15] = 1; return o; };
  const at = (m, x, y, z) => {
    const o = M(); o.set(m);
    for (let i = 0; i < 4; i++) o[12+i] = m[i]*x + m[4+i]*y + m[8+i]*z + m[12+i];
    return o;
  };
  const scale = (m, x, y = x, z = x) => {
    const o = M(); o.set(m);
    for (let i = 0; i < 4; i++){ o[i] *= x; o[4+i] *= y; o[8+i] *= z; }
    return o;
  };
  const turn = (a, b) => (m, ang) => {          // rotates columns a and b
    const o = M(); o.set(m); const c = Math.cos(ang), s = Math.sin(ang);
    for (let i = 0; i < 4; i++){ const p = m[a*4+i], q = m[b*4+i]; o[a*4+i] = p*c + q*s; o[b*4+i] = q*c - p*s; }
    return o;
  };
  const rx = turn(1, 2), ry = turn(2, 0), rz = turn(0, 1);
  const mul = (a, b, o = new Float32Array(16)) => {
    for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++)
      o[c*4+r] = a[r]*b[c*4] + a[4+r]*b[c*4+1] + a[8+r]*b[c*4+2] + a[12+r]*b[c*4+3];
    return o;
  };
  const norm = v => { const l = Math.hypot(...v) || 1; return v.map(x => x/l); };
  const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]];
  const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2];
  function look(eye, to, up = [0,1,0]){
    const z = norm([eye[0]-to[0], eye[1]-to[1], eye[2]-to[2]]), x = norm(cross(up, z)), y = cross(z, x);
    return {x, y, z, m: new Float32Array([x[0],y[0],z[0],0, x[1],y[1],z[1],0, x[2],y[2],z[2],0, -dot(x,eye),-dot(y,eye),-dot(z,eye),1])};
  }

  // ------------------------------------------------------------ programs
  function program(vs, fs){
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]){
      const s = gl.createShader(type);
      gl.shaderSource(s, '#version 300 es\nprecision highp float;precision highp int;precision highp sampler2DShadow;\n' + src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS) && !gl.isContextLost()) throw Error('Hive shader: ' + gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS) && !gl.isContextLost()) throw Error('Hive program: ' + gl.getProgramInfoLog(p));
    const u = {};
    for (let i = 0, n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i < n; i++){
      const name = gl.getActiveUniform(p, i).name; u[name.replace('[0]', '')] = gl.getUniformLocation(p, name);
    }
    return {p, u};
  }

  const NOISE = `
  float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
  float noise(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
  float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*noise(p);p=p*2.03+7.1;a*=.5;}return s;}`;
  const LIGHT = `
  uniform vec3 uEye,uSun,uSunC,uSkyC,uGroundC,uFog;uniform float uT;uniform vec4 uL[12];uniform vec3 uLC[12];
  uniform sampler2DShadow uShadow;uniform mat4 uShVP;
  float shadow(vec3 w,vec3 n){
    vec4 q=uShVP*vec4(w+n*.05,1.);vec3 p=q.xyz*.5+.5;
    if(p.x<.01||p.y<.01||p.x>.99||p.y>.99||p.z>1.)return 1.;
    float s=0.;vec2 t=vec2(1./2048.);
    for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)s+=texture(uShadow,vec3(p.xy+vec2(x,y)*t*1.4,p.z-.0012));
    return s/9.;}
  vec3 lights(vec3 w,vec3 n){vec3 s=vec3(0);
    for(int i=0;i<12;i++){vec3 d=uL[i].xyz-w;float l2=dot(d,d),r=uL[i].w;
      s+=uLC[i]*max(dot(n,d)/sqrt(l2+.01)*.75+.25,0.)/(1.+l2*r);}
    return s;}
  vec3 fog(vec3 c,vec3 w){float d=length(w-uEye);return mix(uFog,c,exp(-pow(max(d-22.,0.)*.014,1.6)));}`;

  const scene = program(`
  layout(location=0) in vec3 aP;layout(location=1) in vec3 aN;layout(location=2) in mat4 iM;
  layout(location=6) in vec4 iC;layout(location=7) in vec4 iP;
  uniform mat4 uVP;out vec3 vW,vN,vL;out vec4 vC;flat out vec4 vP;
  void main(){vec4 w=iM*vec4(aP,1.);mat3 m=mat3(iM);
    vN=m*(aN/max(vec3(dot(m[0],m[0]),dot(m[1],m[1]),dot(m[2],m[2])),1e-6));
    vW=w.xyz;vL=aP;vC=iC;vP=iP;gl_Position=uVP*w;}`,
  NOISE + LIGHT + `
  in vec3 vW,vN,vL;in vec4 vC;flat in vec4 vP;uniform int uPass;out vec4 o;
  float box(vec2 p,vec2 b,float r){vec2 q=abs(p)-b+r;return length(max(q,0.))+min(max(q.x,q.y),0.)-r;}
  float eyes(vec2 l,float mood,float seed){
    vec2 q=vec2(abs(l.x)-.42,l.y-.06);
    float b=fract(uT*.23+seed*7.3);float open=1.-smoothstep(.0,.02,b)*(1.-smoothstep(.02,.045,b));
    float d;
    if(mood<.5)d=length(vec2(q.x,max(abs(q.y)-.15*open,0.)))-mix(.05,.125,open);
    else if(mood<1.5)d=max(abs(length(q+vec2(0,.13))-.22)-.055,-(q.y+.02));
    else if(mood<2.5){vec2 k=vec2(q.x,q.y+q.x*.7);d=max(abs(k.y)-.06,abs(k.x)-.2);}
    else if(mood<3.5)d=max(abs(length(q-vec2(0,.12))-.2)-.04,q.y-.02);
    else{d=length(q)-.24;d=max(d,-(length(q-vec2(.05*sin(uT*2.),.03))-.1));}
    return smoothstep(.03,-.03,d);}
  float screen(vec2 u,float kind,float seed){
    float e=box(u,vec2(.97,.95),.12);if(e>0.)return 0.;
    float v=.10+.55*smoothstep(-.05,0.,e)+.05*sin(u.y*90.+uT*6.);
    if(kind<2.5){                                   // 0 terminal, 1 editor, 2 reading
      float rows=kind<.5?9.:11.,sp=kind<.5?1.7:kind<1.5?.35:.9;
      float y=(1.-u.y)*.5*rows+floor(uT*sp+seed*9.);float r=floor(y),f=fract(y);
      float ind=kind>.5&&kind<1.5?floor(hash(vec2(r,seed+2.))*3.)*.16:0.;
      float len=.25+1.35*hash(vec2(r,seed));float x=u.x+.84-ind;
      float word=step(.16,hash(vec2(floor(x*9.),r+seed)));
      float line=smoothstep(.2,.3,f)*smoothstep(.72,.62,f)*step(0.,x)*step(x,min(len,1.64-ind))*word;
      v+=line*(.7+.8*hash(vec2(r,seed+5.)));
      if(kind>1.5)v+=1.1*smoothstep(.09,0.,abs(u.y-sin(uT*1.3)*.8));
      else v+=1.6*step(.5,fract(uT*1.6))*step(abs(u.x+.5-seed),.035)*step(abs(u.y+.72),.07);
    }else if(kind<3.5){                             // 3 mail
      float d=min(abs(box(u,vec2(.6,.42),.05)),abs(u.y-.32+abs(abs(u.x)-.6)*-.62+.34)+step(.6,abs(u.x)));
      v+=1.6*smoothstep(.05,.01,d);
    }else{                                          // 4 thinking: a soft wave
      float w=sin(u.x*5.+uT*2.+seed)*.25*sin(uT*.7+u.x*2.);v+=1.3*smoothstep(.07,.0,abs(u.y-w))+.5*smoothstep(.05,0.,abs(u.y+w*.7));}
    return v;}
  void main(){
    vec3 n=normalize(vN),v=normalize(uEye-vW);
    float m=vP.x,fr=pow(1.-clamp(abs(dot(n,v)),0.,1.),3.);
    if(uPass==1){
      vec3 c=vC.rgb;float a=vC.a;
      if(m<10.5)c*=screen(vL.xy,vP.y,vP.w)*a;
      else if(m<11.5){vec2 q=vL.xy;q.x=(q.x-.1)/(.55+.35*q.y);float d=length(q);if(d>1.)discard;
        float vein=smoothstep(.05,.0,abs(fract(q.y*2.2+abs(q.x)*.8)-.5))*.5+smoothstep(.08,0.,abs(q.x));
        c=mix(c,vec3(.6,.9,1.),.5+.5*sin(q.y*4.+uT))*(.16+.5*smoothstep(.8,1.,d)+vein*.35)*a;}
      else if(m<12.5){float y=vL.y;c*=pow(clamp(1.-y,0.,1.),1.7)*pow(abs(dot(n,v)),1.6)*(.75+.25*sin(y*30.-uT*6.))*a;}
      else if(m<13.5){float la=asin(clamp(vL.y,-1.,1.)),lo=atan(vL.z,vL.x)+uT*.5;
        float g=max(smoothstep(.92,1.,cos(la*12.)),smoothstep(.9,1.,cos(lo*8.)));
        c*=(g*.8+fr*1.2+.35*step(.55,fbm(vec2(lo*1.4,la*2.6)+3.)))*a;}
      else if(m<14.5)c*=(fr*1.3+.05+.4*pow(max(dot(n,normalize(uSun+v)),0.),60.))*a;
      else{float d=length(vL.xy);float r=fract(vP.y);if(d>1.)discard;
        c*=smoothstep(.09,0.,abs(d-r))*(1.-r)*(1.-r)*a;}
      float d=length(vW-uEye);o=vec4(c*exp(-pow(max(d-22.,0.)*.014,1.6)),1.);return;}
    vec3 alb=vC.rgb,em=vC.rgb*vC.a;float gloss=30.,spec=.35;
    if(m>.5&&m<1.5){float s=smoothstep(-.25,.25,sin(vL.z*8.5+.9));alb=mix(vec3(.035,.03,.05),alb,s);em*=s;gloss=70.;spec=.6;}
    else if(m>1.5&&m<2.5){float e=vL.z>0.?eyes(vL.xy,vP.y,vP.w):0.;alb=vec3(.012,.013,.03);em=vC.rgb*e*vC.a;gloss=220.;spec=1.6;
      em+=vec3(.25,.32,.5)*smoothstep(.12,.0,abs(vL.y-.55-vL.x*.25))*step(0.,vL.z)*.16;}
    else if(m>3.5&&m<4.5){
      vec2 p=abs(vL.xz);float d=max(p.y,p.x*.8660254+p.y*.5)/.8660254;
      float top=smoothstep(-.09,-.05,vL.y),edge=smoothstep(.83,.88,d)*smoothstep(.985,.93,d)*top;
      float inner=smoothstep(.70,.72,d)*smoothstep(.75,.73,d)*top*.35;
      float pulse=.75+.25*sin(uT*2.2+vP.z);
      alb=mix(vec3(.052,.054,.085),vC.rgb*.22,.22+.2*top)*(.85+.3*hash(vec2(vP.w,3.)));
      float seam=(1.-top)*smoothstep(.0,-.95,vL.y)*0.+(1.-top)*smoothstep(-.35,-.1,vL.y)*.30;
      em=vC.rgb*vP.y*((edge*1.7+inner)*pulse+seam);gloss=24.;spec=.25;}
    else if(m>4.5&&m<5.5){float w=fbm(vL.xz*2.+vec2(uT*.12,vL.y*2.-uT*.2));
      alb=mix(vec3(.75,.33,.02),vec3(1.,.72,.18),w);em=alb*(.35+.55*w+fr*1.2)*vC.a;gloss=160.;spec=1.4;}
    else if(m>5.5&&m<6.5){float s=smoothstep(.72,.95,abs(fract(vL.y*3.+vP.w)*2.-1.));em=vC.rgb*(vC.a*s*2.+fr*.6);alb*=.22;gloss=90.;spec=.9;}
    float sh=shadow(vW,n),nl=max(dot(n,uSun),0.);
    vec3 h=normalize(uSun+v);
    vec3 c=alb*(uSunC*nl*sh+mix(uGroundC,uSkyC,n.y*.5+.5)+lights(vW,n));
    c+=spec*(uSunC*sh*pow(max(dot(n,h),0.),gloss)+uSkyC*fr*.9);
    c+=em;o=vec4(fog(c,vW),1.);}`);

  const depth = program(`layout(location=0) in vec3 aP;layout(location=2) in mat4 iM;uniform mat4 uVP;void main(){gl_Position=uVP*iM*vec4(aP,1.);}`,
    `out vec4 o;void main(){o=vec4(1);}`);

  const floor = program(`uniform mat4 uVP;uniform vec3 uC;uniform float uY;out vec3 vW;
    void main(){vec2 p=vec2(gl_VertexID&1,gl_VertexID>>1)*2.-1.;vW=vec3(uC.x+p.x*130.,uY,uC.z+p.y*130.);gl_Position=uVP*vec4(vW,1.);}`,
  NOISE + LIGHT + `in vec3 vW;uniform vec4 uW[6];uniform vec3 uTint;out vec4 o;
    vec3 hexa(vec2 p){vec2 s=vec2(1.7320508,1.);vec4 c=floor(vec4(p,p-vec2(.8660254,.5))/s.xyxy)+.5;
      vec4 h=vec4(p-c.xy*s,p-(c.zw+.5)*s);vec4 r=dot(h.xy,h.xy)<dot(h.zw,h.zw)?vec4(h.xy,c.xy):vec4(h.zw,c.zw+7.3);
      vec2 a=abs(r.xy);return vec3(.5-max(a.y,dot(a,vec2(.8660254,.5))),r.zw);}
    void main(){
      vec2 p=vW.xz;vec3 h=hexa(p*.62);float d=length(vW-uEye);
      float aa=.012+d*.0011;float line=smoothstep(aa*2.2,0.,h.x)*exp(-length(p)*.055);
      float cell=hash(h.yz),tw=pow(max(sin(uT*.5+cell*40.),0.),18.)*step(.8,cell);
      vec3 L=lights(vW,vec3(0,1,0));float sh=shadow(vW,vec3(0,1,0));
      vec3 c=vec3(.006,.007,.018)*(.5+cell)+vec3(.010,.011,.024)*uSunC*sh*max(uSun.y,0.)*2.;
      float waves=0.;vec3 wc=vec3(0);
      for(int i=0;i<6;i++){float r=length(p-uW[i].xy),k=uW[i].z;float w=smoothstep(1.4,0.,abs(r-k*22.))*(1.-k)*uW[i].w;waves+=w;}
      c+=uTint*(line*(.085+waves*2.6)+tw*.10+waves*.05);
      c+=L*(.03+line*.20+tw*.08);
      float m=noise(p*.09+uT*.02);c*=.72+.56*m;
      o=vec4(fog(c,vW),1.);}`);

  const TRI = `out vec2 vU;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);vU=p;gl_Position=vec4(p*2.-1.,1.,1.);}`;
  const sky = program(TRI, NOISE + `in vec2 vU;uniform vec3 uX,uY,uZ,uTop,uHor,uGlow,uSun;uniform vec4 uLens;uniform float uT,uStars;out vec4 o;
    void main(){vec2 q=(vU*2.-1.+uLens.zw)*uLens.xy;vec3 d=normalize(uX*q.x+uY*q.y-uZ);
      float h=d.y;vec3 c=mix(uHor,uTop,smoothstep(-.02,.62,h));
      c+=uGlow*exp(-abs(h)*7.)*.55;
      vec2 s=vec2(atan(d.x,d.z),h);
      float a=fbm(vec2(s.x*2.2+uT*.02,h*1.6-uT*.01)),b=fbm(vec2(s.x*7.+a*3.,uT*.05));
      float cur=smoothstep(.36,.75,a)*smoothstep(.02,.22,h)*smoothstep(.85,.3,h);
      c+=mix(vec3(.05,.5,.42),vec3(.42,.2,.75),smoothstep(.1,.55,h))*cur*(.25+.75*b)*.55*uStars;
      vec2 g=vec2(s.x*42.,h*62.);vec2 id=floor(g);float r=hash(id);vec2 f=fract(g)-.5-(vec2(hash(id+3.),hash(id+9.))-.5)*.6;
      c+=step(.90,r)*smoothstep(.13,0.,length(f))*(.35+.65*sin(uT*(1.+r*3.)+r*90.))*uStars*smoothstep(0.,.2,h)*1.4;
      float m=dot(d,uSun);c+=uGlow*(pow(max(m,0.),260.)*2.+pow(max(m,0.),14.)*.16);
      o=vec4(c,1.);}`);

  const dust = program(`layout(location=0) in vec4 aP;layout(location=1) in vec4 aC;uniform mat4 uVP;uniform float uH;out vec4 vC;
    void main(){gl_Position=uVP*vec4(aP.xyz,1.);gl_PointSize=clamp(aP.w*uH/max(gl_Position.w,.1),1.,90.);vC=aC;}`,
    `in vec4 vC;out vec4 o;void main(){float d=length(gl_PointCoord-.5)*2.;float a=max(1.-d,0.);o=vec4(vC.rgb*(a*a*.8+pow(a,8.)*2.)*vC.a,1.);}`);

  const down = program(TRI, `in vec2 vU;uniform sampler2D uTex;uniform vec2 uPx;out vec4 o;
    void main(){vec3 c=texture(uTex,vU).rgb*4.;c+=texture(uTex,vU+uPx).rgb+texture(uTex,vU-uPx).rgb
      +texture(uTex,vU+vec2(uPx.x,-uPx.y)).rgb+texture(uTex,vU-vec2(uPx.x,-uPx.y)).rgb;o=vec4(min(c/8.,vec3(24.)),1.);}`);
  const up = program(TRI, `in vec2 vU;uniform sampler2D uTex;uniform vec2 uPx;out vec4 o;
    void main(){vec3 c=vec3(0);c+=texture(uTex,vU+vec2(-uPx.x*2.,0)).rgb+texture(uTex,vU+vec2(uPx.x*2.,0)).rgb+texture(uTex,vU+vec2(0,uPx.y*2.)).rgb+texture(uTex,vU-vec2(0,uPx.y*2.)).rgb;
      c+=(texture(uTex,vU+uPx).rgb+texture(uTex,vU-uPx).rgb+texture(uTex,vU+vec2(uPx.x,-uPx.y)).rgb+texture(uTex,vU-vec2(uPx.x,-uPx.y)).rgb)*2.;o=vec4(c/12.,1.);}`);
  const final = program(TRI, NOISE + `in vec2 vU;uniform sampler2D uTex,uSoft,uBloom;uniform float uT,uTilt,uFade;uniform vec2 uRes;out vec4 o;
    vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
    void main(){vec2 q=vU-.5;float r=dot(q,q);
      vec3 c=texture(uTex,vU).rgb;vec2 ab=q*r*.006;c.r=mix(c.r,texture(uTex,vU+ab).r,.8);c.b=mix(c.b,texture(uTex,vU-ab).b,.8);
      c=mix(c,texture(uSoft,vU).rgb,smoothstep(.22,.52,abs(q.y+.03))*uTilt);
      c+=texture(uBloom,vU).rgb*.042;
      c=max(c-.006,0.)*(1.-r*.85);c=aces(c*.74);float g=dot(c,vec3(.3,.6,.1));c=max(mix(vec3(g),c,1.14),0.);c=pow(c,vec3(1./2.2));
      c+=(hash(vU*uRes+fract(uT)*61.)-.5)*.018;o=vec4(c*uFade,1.);}`);

  // ------------------------------------------------------------ meshes: [px,py,pz,nx,ny,nz]
  function ball(e, U = 26, V = 16){               // e = 1 a sphere, smaller = a rounded box
    const v = [], ix = [], p = (x, k) => Math.sign(x) * Math.pow(Math.abs(x), k);
    for (let j = 0; j <= V; j++) for (let i = 0; i <= U; i++){
      const a = i/U*Math.PI*2, b = j/V*Math.PI - Math.PI/2, ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b);
      const nx = p(cb, 2-e)*p(ca, 2-e), ny = p(sb, 2-e), nz = p(cb, 2-e)*p(sa, 2-e), l = Math.hypot(nx, ny, nz) || 1;
      v.push(p(cb, e)*p(ca, e), p(sb, e), p(cb, e)*p(sa, e), nx/l, ny/l, nz/l);
    }
    for (let j = 0; j < V; j++) for (let i = 0; i < U; i++){ const a = j*(U+1)+i, b = a+U+1; ix.push(a, b, a+1, b, b+1, a+1); }
    return [v, ix];
  }
  function lathe(rings, N, flat){                 // rings: [radius, y]
    const v = [], ix = [];
    for (let k = 0; k < rings.length-1; k++) for (let i = 0; i < N; i++){
      const [r0, y0] = rings[k], [r1, y1] = rings[k+1], a0 = i/N*Math.PI*2, a1 = (i+1)/N*Math.PI*2, mid = (a0+a1)/2, b = v.length/6;
      const ny = r0-r1, nr = y1-y0, l = Math.hypot(ny, nr) || 1, w = flat ? Math.cos(Math.PI/N) : 1;
      for (const [r, y, a] of [[r0,y0,a0],[r0,y0,a1],[r1,y1,a1],[r1,y1,a0]]){
        const na = flat ? mid : a; v.push(r*Math.cos(a), y, r*Math.sin(a), nr/l*Math.cos(na), ny*w/l, nr/l*Math.sin(na));
      }
      ix.push(b, b+2, b+1, b, b+3, b+2);
    }
    return [v, ix];
  }
  function ring(t, U = 40, V = 10){
    const v = [], ix = [];
    for (let i = 0; i <= U; i++) for (let j = 0; j <= V; j++){
      const a = i/U*Math.PI*2, b = j/V*Math.PI*2, c = Math.cos(b), s = Math.sin(b);
      v.push((1+t*c)*Math.cos(a), t*s, (1+t*c)*Math.sin(a), c*Math.cos(a), s, c*Math.sin(a));
    }
    for (let i = 0; i < U; i++) for (let j = 0; j < V; j++){ const a = i*(V+1)+j, b = a+V+1; ix.push(a, a+1, b, b, a+1, b+1); }
    return [v, ix];
  }
  const shapes = {
    ball: ball(1), box: ball(.28, 28, 18), hex: lathe([[0,-1],[.72,-1],[1,-.5],[1,-.07],[.93,0],[0,0]], 6, true),
    tube: lathe([[0,0],[1,0],[1,1],[0,1]], 18), cone: lathe([[0,0],[1,0],[0,1]], 14), open: lathe([[1,0],[1,1]], 28),
    gem: lathe([[0,-1],[.62,.25],[.42,.8],[0,1]], 6, true), ring: ring(.045), thin: ring(.017, 64, 6), fat: ring(.16, 26, 10),
    quad: [[-1,-1,0,0,0,1, 1,-1,0,0,0,1, 1,1,0,0,0,1, -1,1,0,0,0,1], [0,1,2,0,2,3]],
  };
  const STRIDE = 24, mesh = {};
  for (const [name, [v, ix]] of Object.entries(shapes)) mesh[name] = [0, 1].map(() => {
    const o = {n: ix.length, data: new Float32Array(STRIDE*64), count: 0, vao: gl.createVertexArray(), buf: gl.createBuffer(), cap: 0};
    gl.bindVertexArray(o.vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(v), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 24, 0);
    gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 24, 12);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(ix), gl.STATIC_DRAW);
    gl.bindBuffer(gl.ARRAY_BUFFER, o.buf);
    for (let k = 0; k < 6; k++){ gl.enableVertexAttribArray(2+k); gl.vertexAttribPointer(2+k, 4, gl.FLOAT, false, STRIDE*4, k*16); gl.vertexAttribDivisor(2+k, 1); }
    return o;
  });
  gl.bindVertexArray(null);

  /** One piece of the world. mat 0-9 is solid (0 plain, 1 stripes, 2 face, 4 tile, 5 honey, 6 core), 10+ is light. */
  function draw(name, m, c, glow = 0, mat = 0, p1 = 0, p2 = 0, seed = 0){
    const o = mesh[name][mat >= 10 ? 1 : 0], k = o.count++*STRIDE;
    if (k + STRIDE > o.data.length){ const d = new Float32Array(o.data.length*2); d.set(o.data); o.data = d; }
    const d = o.data; d.set(m, k);
    d[k+16] = c[0]; d[k+17] = c[1]; d[k+18] = c[2]; d[k+19] = glow; d[k+20] = mat; d[k+21] = p1; d[k+22] = p2; d[k+23] = seed;
  }
  function send(){
    for (const pair of Object.values(mesh)) for (const o of pair) if (o.count){
      gl.bindBuffer(gl.ARRAY_BUFFER, o.buf);
      if (o.cap < o.data.length){ o.cap = o.data.length; gl.bufferData(gl.ARRAY_BUFFER, o.data, gl.DYNAMIC_DRAW); }
      else gl.bufferSubData(gl.ARRAY_BUFFER, 0, o.data, 0, o.count*STRIDE);
    }
  }
  function batch(which){
    for (const pair of Object.values(mesh)){ const o = pair[which]; if (o.count){ gl.bindVertexArray(o.vao); gl.drawElementsInstanced(gl.TRIANGLES, o.n, gl.UNSIGNED_SHORT, 0, o.count); } }
  }
  const SPARKS = 9000, sd = new Float32Array(SPARKS*8), svao = gl.createVertexArray(), sbuf = gl.createBuffer(); let sn = 0;
  gl.bindVertexArray(svao); gl.bindBuffer(gl.ARRAY_BUFFER, sbuf); gl.bufferData(gl.ARRAY_BUFFER, sd.byteLength, gl.DYNAMIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 32, 0);
  gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 4, gl.FLOAT, false, 32, 16);
  const blank = gl.createVertexArray();
  function spark(x, y, z, size, c, a = 1){
    if (sn >= SPARKS) return; const k = sn++*8;
    sd[k] = x; sd[k+1] = y; sd[k+2] = z; sd[k+3] = size; sd[k+4] = c[0]; sd[k+5] = c[1]; sd[k+6] = c[2]; sd[k+7] = a;
  }

  // ------------------------------------------------------------ targets
  const SH = 2048, shTex = gl.createTexture(), shFb = gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D, shTex); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SH, SH);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE],
    [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, shFb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, shTex, 0);

  const FMT = HDR ? gl.RGBA16F : gl.RGBA8, LEVELS = 6;
  let W = 0, H = 0, msFb, msC, msD, res, chain = [];
  function target(w, h){
    const t = gl.createTexture(), f = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texStorage2D(gl.TEXTURE_2D, 1, FMT, w, h);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    return {t, f, w, h};
  }
  function size(w, h){
    w = Math.max(16, w|0); h = Math.max(16, h|0); if (w === W && h === H) return;
    W = canvas.width = w; H = canvas.height = h;
    if (res){ for (const x of [res, ...chain.flat()]){ gl.deleteTexture(x.t); gl.deleteFramebuffer(x.f); } gl.deleteRenderbuffer(msC); gl.deleteRenderbuffer(msD); gl.deleteFramebuffer(msFb); }
    const s = Math.min(4, (gl.getInternalformatParameter(gl.RENDERBUFFER, FMT, gl.SAMPLES) || [0])[0] || 0);
    msFb = gl.createFramebuffer(); gl.bindFramebuffer(gl.FRAMEBUFFER, msFb);
    msC = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, msC); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, s, FMT, w, h);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, msC);
    msD = gl.createRenderbuffer(); gl.bindRenderbuffer(gl.RENDERBUFFER, msD); gl.renderbufferStorageMultisample(gl.RENDERBUFFER, s, gl.DEPTH_COMPONENT24, w, h);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, msD);
    res = target(w, h); chain = [];
    for (let i = 1; i <= LEVELS; i++){ const a = Math.max(2, w >> i), b = Math.max(2, h >> i); chain.push([target(a, b), target(a, b)]); }
  }

  // ------------------------------------------------------------ a frame
  function begin(){ used = 0; sn = 0; for (const p of Object.values(mesh)) p[0].count = p[1].count = 0; }
  const f3 = (l, v) => l && gl.uniform3fv(l, v);
  let last = null;
  function end(v){       // {eye,to,fov,lens:[x,y],t,sun,colors:{sun,sky,ground,fog,top,hor,glow,tint},stars,lights,waves,tilt,fade,range,floorY}
    const cam = look(v.eye, v.to), as = W/H, f = 1/Math.tan(v.fov/2), near = .2, far = 220, C = v.colors;
    const P = new Float32Array([f/as,0,0,0, 0,f,0,0, -v.lens[0],-v.lens[1],(far+near)/(near-far),-1, 0,0,2*far*near/(near-far),0]);
    const VP = mul(P, cam.m), R = v.range, sun = norm(v.sun);
    const sv = look([v.to[0]+sun[0]*50, v.to[1]+sun[1]*50, v.to[2]+sun[2]*50], v.to, [0,0,1]);
    const SP = mul(new Float32Array([1/R,0,0,0, 0,1/R,0,0, 0,0,-2/100,0, 0,0,-1,1]), sv.m);
    last = {VP, w: canvas.clientWidth, h: canvas.clientHeight};
    send();
    gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND); gl.disable(gl.CULL_FACE);
    gl.bindFramebuffer(gl.FRAMEBUFFER, shFb); gl.viewport(0, 0, SH, SH); gl.clear(gl.DEPTH_BUFFER_BIT);
    gl.useProgram(depth.p); gl.uniformMatrix4fv(depth.u.uVP, false, SP); batch(0);

    gl.bindFramebuffer(gl.FRAMEBUFFER, msFb); gl.viewport(0, 0, W, H); gl.clearColor(0,0,0,1); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.depthMask(false); gl.disable(gl.DEPTH_TEST); gl.bindVertexArray(blank); gl.useProgram(sky.p);
    f3(sky.u.uX, cam.x); f3(sky.u.uY, cam.y); f3(sky.u.uZ, cam.z); f3(sky.u.uTop, C.top); f3(sky.u.uHor, C.hor); f3(sky.u.uGlow, C.glow); f3(sky.u.uSun, sun);
    gl.uniform4f(sky.u.uLens, as/f, 1/f, v.lens[0], v.lens[1]); gl.uniform1f(sky.u.uT, v.t); gl.uniform1f(sky.u.uStars, v.stars);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, shTex);
    const lp = new Float32Array(48), lc = new Float32Array(36);
    for (let i = 0; i < 12; i++){ const l = v.lights[i]; if (l){ lp.set([l[0], l[1], l[2], l[6] || 1], i*4); lc.set([l[3], l[4], l[5]], i*3); } else lp.set([0,-99,0,1], i*4); }
    const common = g => {
      gl.useProgram(g.p); gl.uniformMatrix4fv(g.u.uVP, false, VP); gl.uniformMatrix4fv(g.u.uShVP, false, SP); gl.uniform1i(g.u.uShadow, 0); gl.uniform1f(g.u.uT, v.t);
      f3(g.u.uEye, v.eye); f3(g.u.uSun, sun); f3(g.u.uSunC, C.sun); f3(g.u.uSkyC, C.sky); f3(g.u.uGroundC, C.ground); f3(g.u.uFog, C.fog);
      gl.uniform4fv(g.u.uL, lp); gl.uniform3fv(g.u.uLC, lc);
    };
    common(floor); f3(floor.u.uC, v.to); gl.uniform1f(floor.u.uY, v.floorY); f3(floor.u.uTint, C.tint);
    const wv = new Float32Array(24); v.waves.slice(-6).forEach((w, i) => wv.set(w, i*4)); gl.uniform4fv(floor.u.uW, wv);
    gl.bindVertexArray(blank); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    common(scene); gl.uniform1i(scene.u.uPass, 0); batch(0);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.depthMask(false);
    gl.uniform1i(scene.u.uPass, 1); batch(1);
    if (sn){
      gl.useProgram(dust.p); gl.uniformMatrix4fv(dust.u.uVP, false, VP); gl.uniform1f(dust.u.uH, H*f*.5);
      gl.bindVertexArray(svao); gl.bindBuffer(gl.ARRAY_BUFFER, sbuf); gl.bufferSubData(gl.ARRAY_BUFFER, 0, sd, 0, sn*8); gl.drawArrays(gl.POINTS, 0, sn);
    }
    gl.disable(gl.BLEND); gl.disable(gl.DEPTH_TEST); gl.bindVertexArray(blank);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, msFb); gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, res.f);
    gl.blitFramebuffer(0, 0, W, H, 0, 0, W, H, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    const pass = (g, from, to) => {
      gl.bindFramebuffer(gl.FRAMEBUFFER, to.f); gl.viewport(0, 0, to.w, to.h); gl.bindTexture(gl.TEXTURE_2D, from.t);
      gl.uniform1i(g.u.uTex, 0); gl.uniform2f(g.u.uPx, 1/from.w, 1/from.h); gl.drawArrays(gl.TRIANGLES, 0, 3);
    };
    gl.useProgram(down.p); chain.forEach((c, i) => pass(down, i ? chain[i-1][0] : res, c[0]));
    gl.useProgram(up.p); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
    for (let i = LEVELS-1; i > 0; i--) pass(up, chain[i][0], chain[i-1][0]);
    gl.disable(gl.BLEND);
    gl.useProgram(down.p); pass(down, res, chain[0][1]);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, H); gl.useProgram(final.p);
    [[res, final.u.uTex], [chain[0][1], final.u.uSoft], [chain[0][0], final.u.uBloom]].forEach(([x, u], i) => { gl.activeTexture(gl.TEXTURE0+i); gl.bindTexture(gl.TEXTURE_2D, x.t); gl.uniform1i(u, i); });
    gl.uniform1f(final.u.uT, v.t); gl.uniform1f(final.u.uTilt, v.tilt); gl.uniform1f(final.u.uFade, v.fade); gl.uniform2f(final.u.uRes, W, H);
    gl.drawArrays(gl.TRIANGLES, 0, 3); gl.activeTexture(gl.TEXTURE0); gl.bindVertexArray(null);
  }
  /** World point → page pixels: [x, y, distance], or null behind the camera. */
  function project(x, y, z){
    if (!last) return null; const m = last.VP, w = m[3]*x + m[7]*y + m[11]*z + m[15]; if (w < .3) return null;
    return [((m[0]*x+m[4]*y+m[8]*z+m[12])/w*.5+.5)*last.w, (.5-(m[1]*x+m[5]*y+m[9]*z+m[13])/w*.5)*last.h, w];
  }
  const info = gl.getExtension('WEBGL_debug_renderer_info'), name = String(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : '');
  return {begin, end, draw, spark, project, size, ident, at, scale, rx, ry, rz, soft: /swiftshader|llvmpipe|basic render/i.test(name), name};
};
