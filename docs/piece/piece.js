/* La pièce Radthal dessinée en 3D dans le navigateur (WebGL 2), à la cadence de l'écran.
   Mêmes cotes que le modèle Blender (tools/piece-3d). Le R vient de piece/r.js.
   Sans WebGL, l'image fixe piece/poster.webp reste affichée. */
(function(){
  var boite=document.getElementById('piece');
  if(!boite||!window.RD_R)return;
  var cvs=boite.querySelector('canvas');
  var gl=cvs.getContext('webgl2',{alpha:true,antialias:true,premultipliedAlpha:true,preserveDrawingBuffer:false});
  if(!gl)return;

  var ZF=0.072,ZT=0.100,PI=Math.PI;
  var V=[];  /* x y z nx ny nz matiere */
  function som(p,n,m){V.push(p[0],p[1],p[2],n[0],n[1],n[2],m)}
  function norme(v){var l=Math.hypot(v[0],v[1],v[2])||1;return [v[0]/l,v[1]/l,v[2]/l]}

  /* surface de revolution autour de Z : profil [r,z] de l'axe vers l'exterieur */
  function tour(profil,N,mats,lisses,cx,cy){
    var sn=[],i,j;
    for(i=0;i<profil.length-1;i++){
      var dr=profil[i+1][0]-profil[i][0],dz=profil[i+1][1]-profil[i][1];
      sn.push(norme([-dz,0,dr]));
    }
    function nv(i,bout){  /* normale au point de depart (0) ou d'arrivee (1) du segment i */
      var k=bout?i+1:i-1;
      if(!lisses[i]||k<0||k>=sn.length||!lisses[k])return sn[i];
      return norme([sn[i][0]+sn[k][0],0,sn[i][2]+sn[k][2]]);
    }
    function pt(r,z,a){return [cx+r*Math.cos(a),cy+r*Math.sin(a),z]}
    function rot(n,a){return [n[0]*Math.cos(a),n[0]*Math.sin(a),n[2]]}
    for(i=0;i<profil.length-1;i++){
      var A=profil[i],B=profil[i+1],na=nv(i,0),nb=nv(i,1);
      for(j=0;j<N;j++){
        var a=2*PI*j/N,b=2*PI*(j+1)/N;
        var q=[[A,na,a],[B,nb,a],[B,nb,b],[A,na,a],[B,nb,b],[A,na,b]];
        for(var k=0;k<6;k++)som(pt(q[k][0][0],q[k][0][1],q[k][2]),rot(q[k][1],q[k][2]),mats[i]);
      }
    }
  }

  /* une face : fond, rebord, perles, cibles, R. s=1 devant ; s=-1 derriere (retournee de 180 deg autour de Y) */
  function face(s){
    var debut=V.length/7;
    tour([[1.24,0],[1.24,.086],[1.238,.094],[1.232,ZT],[1.06,.0985],[1.055,.095],[1.048,.082],[1.04,ZF],[0,ZF]].reverse(),
         360,[1,0,0,0,0,0,0,0],[false,true,true,true,false,true,true,true],0,0);
    var i,j;
    for(i=0;i<48;i++){
      var a=2*PI*i/48,x=.94*Math.cos(a),y=.94*Math.sin(a);
      if(i%8){ boule(x,y,ZF+.004,.037,.55,3); }
      else{
        tour([[0,ZF+.009],[.076,ZF+.009],[.076,ZF-.001]],48,[5,5],[false,false],x,y);
        var t=[];for(j=0;j<=14;j++){var u=PI*2*j/14;t.push([.074+.016*Math.cos(u),ZF+.010+.0088*Math.sin(u)])}
        tour(t,48,t.map(function(){return 4}),t.map(function(){return true}),x,y);
        boule(x,y,ZF+.009,.024,.6,4);
      }
    }
    var bin=atob(window.RD_R),o=new Uint8Array(bin.length);
    for(i=0;i<bin.length;i++)o[i]=bin.charCodeAt(i);
    var d=new Int16Array(o.buffer);
    for(i=0;i<d.length;i+=6)som([d[i]/20000,d[i+1]/20000,d[i+2]/20000+ZF],[d[i+3]/32000,d[i+4]/32000,d[i+5]/32000],6);
    if(s<0)for(i=debut*7;i<V.length;i+=7){V[i]=-V[i];V[i+2]=-V[i+2];V[i+3]=-V[i+3];V[i+5]=-V[i+5]}
  }
  function boule(x,y,z,r,plat,m){
    var p=[],j,n=12;
    for(j=0;j<=n;j++){var u=-PI/2+PI*j/n;p.push([r*Math.cos(u),z+r*plat*Math.sin(u)])}
    /* profil du haut vers l'axe : parcours de l'axe (haut) vers le bord puis retour */
    p.reverse();
    var L=p.length-1,N=24,i,k;
    for(i=0;i<L;i++){
      for(j=0;j<N;j++){
        var a=2*PI*j/N,b=2*PI*(j+1)/N;
        var q=[[p[i],a],[p[i+1],a],[p[i+1],b],[p[i],a],[p[i+1],b],[p[i],b]];
        for(k=0;k<6;k++){
          var pr=q[k][0],an=q[k][1],c=Math.cos(an),sn=Math.sin(an);
          som([x+pr[0]*c,y+pr[0]*sn,pr[1]],norme([pr[0]*c,pr[0]*sn,(pr[1]-z)/(plat*plat)]),m);
        }
      }
    }
  }
  face(1);face(-1);

  var VS='#version 300 es\n'
  +'in vec3 p;in vec3 n;in float m;uniform mat3 rot;uniform mat4 proj;uniform vec3 cam,fwd,droite,haut;\n'
  +'out vec3 vp,vn,vl;flat out int mat;\n'
  +'void main(){vec3 w=rot*p;vp=w;vn=rot*n;vl=p;mat=int(m+.5);vec3 d=w-cam;'
  +'gl_Position=proj*vec4(dot(d,droite),dot(d,haut),-dot(d,fwd),1.);}';

  var FS='#version 300 es\nprecision highp float;\n'
  +'in vec3 vp,vn,vl;flat in int mat;uniform vec3 cam;out vec4 sortie;\n'
  +'const float PI=3.14159265;\n'
  +'vec3 lin(float r,float g,float b){return pow(vec3(r,g,b)/255.,vec3(2.2));}\n'
  /* un panneau lumineux rectangulaire vu dans un reflet */
  +'float boite(vec3 d,vec3 L,vec2 t,float f){L=normalize(L);vec3 u=normalize(cross(L,vec3(0,0,1)));vec3 v=cross(u,L);'
  +'float k=dot(d,L);if(k<=0.)return 0.;vec2 q=vec2(dot(d,u),dot(d,v))/k;'
  +'vec2 e=smoothstep(t+f,t-f,abs(q));return e.x*e.y;}\n'
  +'vec3 ciel(vec3 d,float f){f=.04+f*.9;'
  +'vec3 c=mix(vec3(.004,.008,.02),vec3(.05,.09,.17),smoothstep(-.6,.9,d.z));'
  +'c+=vec3(1.,.95,.88)*1.5*boite(d,vec3(-3.8,-6.2,3.1),vec2(.30,.22),f);'
  +'c+=vec3(.75,.85,1.)*.35*boite(d,vec3(.6,-7.6,.9),vec2(.22,.22),f+.1);'
  +'c+=vec3(1.)*1.8*boite(d,vec3(5.6,-3.2,.9),vec2(.035,.38),f);'
  +'c+=vec3(1.,.93,.82)*2.2*boite(d,vec3(-1.4,-3.2,4.7),vec2(.34,.05),f);'
  +'c+=vec3(.7,.82,1.)*2.0*boite(d,vec3(-5.6,-1.,.3),vec2(.03,.42),f);'
  +'c+=lin(45.,212.,191.)*1.5*boite(d,vec3(4.2,2.8,1.3),vec2(.07,.55),f*.6);'
  +'c+=lin(61.,109.,255.)*1.6*boite(d,vec3(4.8,-3.6,-.4),vec2(.24,.24),f+.1);'
  +'c+=vec3(.8,.88,1.)*1.2*boite(d,vec3(0,3,3.9),vec2(.3,.3),f+.1);return c;}\n'
  +'float lum(vec3 N,vec3 L){return max(dot(N,normalize(L)),0.);}\n'
  /* trait anti-crenele : d = distance au centre du trait, w = demi-largeur */
  +'float trait(float d,float w,float pas){float a=fwidth(d)+1e-5;float t=clamp((w-d)/a+.5,0.,1.)*min(1.,2.*w/a+.35);'
  +'return mix(t,min(1.,2.*w/pas),smoothstep(.14,.42,a/pas));}\n'
  +'void main(){\n'
  +' vec3 N=normalize(vn),Ve=normalize(cam-vp);if(dot(N,Ve)<0.)N=normalize(N+Ve*(.02-dot(N,Ve)));\n'
  +' vec3 base;float metal,rug,vernis;\n'
  +' float r=length(vl.xy),a=atan(vl.y,vl.x);\n'
  +' if(mat==0){base=lin(0.,85.,164.);metal=.25;rug=.28;vernis=1.;\n'
  +'  float pas=PI/60.,da=abs(mod(a+pas*.5,pas)-pas*.5)*r;\n'
  +'  float g=trait(da,.0055,pas*r)*step(1.085,r)*step(r,1.215)*step(.098,abs(vl.z));\n'
  +'  base=mix(base,lin(190.,202.,222.),g);metal=mix(metal,1.,g);}\n'
  +' else if(mat==1){base=lin(6.,14.,30.);metal=0.;rug=.16;vernis=1.;\n'
  +'  float p=PI/30.,d1=abs(mod(a+p*.5,p)-p*.5)*r,d2=abs(mod(a,p)-p*.5)*r;\n'
  +'  float g=max(trait(d1,.0026,p*r)*step(.15,r)*step(r,1.04),trait(d2,.0026,p*r)*step(.38,r)*step(r,1.04));\n'
  +'  base=mix(base,lin(178.,188.,202.),g);metal=g;rug=mix(rug,.34,g);}\n'
  +' else if(mat==2){base=lin(170.,178.,189.);metal=1.;rug=.3;vernis=0.;}\n'
  +' else if(mat==3){base=lin(196.,200.,208.);metal=.6;rug=.28;vernis=.6;}\n'
  +' else if(mat==4){base=lin(239.,65.,53.);metal=.1;rug=.2;vernis=1.;}\n'
  +' else if(mat==5){base=lin(2.,18.,42.);metal=0.;rug=.12;vernis=1.;}\n'
  +' else{base=lin(8.,100.,186.);metal=.2;rug=.24;vernis=1.;}\n'
  +' vec3 amb=mix(vec3(.10,.13,.2),vec3(.3,.34,.42),N.z*.5+.5);\n'
  +' vec3 dif=amb+vec3(1.,.96,.9)*1.0*lum(N,vec3(-3.8,-6.2,3.1))+vec3(.8,.9,1.)*.35*lum(N,vec3(.6,-7.6,.9))\n'
  +'  +lin(45.,212.,191.)*.9*lum(N,vec3(4.2,2.8,1.3))+lin(61.,109.,255.)*.7*lum(N,vec3(4.8,-3.6,-.4));\n'
  +' vec3 R=reflect(-Ve,N);float nv=max(dot(N,Ve),0.),f5=pow(1.-nv,5.);\n'
  +' vec3 F0=mix(vec3(.04),base,metal),F=F0+(max(vec3(1.-rug),F0)-F0)*f5;\n'
  +' vec3 c=base*(1.-metal)*dif+F*(ciel(R,rug)+amb*metal*.9);\n'
  +' c+=vernis*(.028+.45*f5)*ciel(R,.02);\n'
  +' c=clamp(c*(2.51*c+.03)/(c*(2.43*c+.59)+.14),0.,1.);\n'
  +' sortie=vec4(pow(c,vec3(1./2.2)),1.);}';

  function compile(t,src){var s=gl.createShader(t);gl.shaderSource(s,src);gl.compileShader(s);return s}
  var prog,buf,U={},pret=false;
  function init(){
    prog=gl.createProgram();
    gl.attachShader(prog,compile(gl.VERTEX_SHADER,VS));gl.attachShader(prog,compile(gl.FRAGMENT_SHADER,FS));
    gl.linkProgram(prog);
    if(!gl.getProgramParameter(prog,gl.LINK_STATUS))return false;
    gl.useProgram(prog);
    buf=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buf);
    gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(V),gl.STATIC_DRAW);
    [['p',3,0],['n',3,12],['m',1,24]].forEach(function(at){
      var l=gl.getAttribLocation(prog,at[0]);gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,at[1],gl.FLOAT,false,28,at[2]);
    });
    ['rot','proj','cam','fwd','droite','haut'].forEach(function(k){U[k]=gl.getUniformLocation(prog,k)});
    /* camera du modele Blender : devant (-Y), un peu au-dessus, focale longue */
    var cam=[0,-7.7,.8],f=norme([-cam[0],-cam[1],-cam[2]]),d=norme([f[1],-f[0],0]);
    var h=[d[1]*f[2]-d[2]*f[1],d[2]*f[0]-d[0]*f[2],d[0]*f[1]-d[1]*f[0]];
    var t=.1662,n=4,fa=12;
    gl.uniform3fv(U.cam,cam);gl.uniform3fv(U.fwd,f);gl.uniform3fv(U.droite,d);gl.uniform3fv(U.haut,h);
    gl.uniformMatrix4fv(U.proj,false,[1/t,0,0,0, 0,1/t,0,0, 0,0,-(fa+n)/(fa-n),-1, 0,0,-2*fa*n/(fa-n),0]);
    gl.enable(gl.DEPTH_TEST);gl.clearColor(0,0,0,0);
    return true;
  }
  if(!init())return;

  var reduit=!!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches);
  var DEPART=-38,ang=DEPART,vel=0,auto=reduit?0:45,drag=false,lastX=0,lastT=0,run=false,vis=true,images=0;
  function dessine(){
    var y=ang*PI/180,c=Math.cos(y),s=Math.sin(y);
    /* lacet autour de la verticale, apres avoir mis la piece debout ; colonnes de la matrice */
    gl.uniformMatrix3fv(U.rot,false,[c,s,0, 0,0,1, s,-c,0]);
    gl.viewport(0,0,cvs.width,cvs.height);
    gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
    gl.drawArrays(gl.TRIANGLES,0,V.length/7);
    boite.dataset.images=++images;boite.dataset.angle=ang.toFixed(2);
  }
  function taille(){
    var w=Math.round(boite.clientWidth*Math.min(window.devicePixelRatio||1,3));
    if(w>4&&w!==cvs.width){cvs.width=cvs.height=Math.min(w,1200);dessine()}
  }
  function image(t){
    if(!run)return;
    var dt=Math.max(0,Math.min((t-lastT)/1000||0,.05));lastT=t;
    if(!drag){ang+=(vel+auto)*dt;vel*=Math.exp(-2.6*dt);if(Math.abs(vel)<.5)vel=0}
    dessine();
    if(vis&&!document.hidden&&(drag||vel||auto))requestAnimationFrame(image);else run=false;
  }
  function go(){if(pret&&!run&&vis&&!document.hidden){run=true;lastT=performance.now();requestAnimationFrame(image)}}

  pret=true;taille();dessine();boite.classList.add('live');
  if('ResizeObserver' in window)new ResizeObserver(taille).observe(boite);else window.addEventListener('resize',taille);
  if('IntersectionObserver' in window)new IntersectionObserver(function(e){vis=e[0].isIntersecting;go()}).observe(boite);
  document.addEventListener('visibilitychange',go);
  cvs.addEventListener('webglcontextlost',function(e){e.preventDefault();pret=false;run=false;boite.classList.remove('live')});
  cvs.addEventListener('webglcontextrestored',function(){if(init()){pret=true;dessine();boite.classList.add('live');go()}});
  go();

  var parPx=function(){return 180/(boite.clientWidth*1.3)};
  boite.addEventListener('pointerdown',function(e){
    if(e.button>0)return;drag=true;lastX=e.clientX;vel=0;try{boite.setPointerCapture(e.pointerId)}catch(x){}go();
  });
  boite.addEventListener('pointermove',function(e){
    if(!drag)return;var dx=e.clientX-lastX;lastX=e.clientX;
    ang+=dx*parPx();vel=Math.max(-720,Math.min(720,dx*parPx()*60*.5+vel*.5));
  });
  var fin=function(){drag=false;go()};
  boite.addEventListener('pointerup',fin);boite.addEventListener('pointercancel',fin);
  boite.addEventListener('keydown',function(e){
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();vel+=e.key==='ArrowRight'?120:-120;go()}
  });
})();
