#!/usr/bin/env python3
"""La piece Radthal dans les pages : le logo, l'icone de l'onglet et, sur la page Noeud, la piece qui tourne.

Les images viennent de tools/piece-3d (rendu Blender) et sont placees dans la page elle-meme (data:), la video est
demandee a la page ("piece.mp4") : rien n'est pris sur un autre site.

  apply(html, tourne)   remplace __FAVICON__, __LOGO__ et __PIECE__ ; tourne=True pour la piece animee
  video()               le contenu de piece.mp4, ou None s'il manque
"""
import base64
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def _read(name):
    try:
        with open(os.path.join(HERE, name), "rb") as f:
            return f.read()
    except OSError:
        return None


def _data(name, mime):
    raw = _read(name)
    return "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii")) if raw else "data:,"


FAVICON = _data("piece64.png", "image/png")
LOGO = _data("piece144.webp", "image/webp")

CSS = """
/* la piece (ui_piece.py) */
.brand .piece{position:relative;width:60px;height:60px;flex:none;display:block}
.brand .piece img,.brand .piece canvas{position:absolute;inset:0;width:100%;height:100%;display:block;pointer-events:none}
.brand .piece canvas{opacity:0}
.brand .piece.live canvas{opacity:1}
.brand .piece.live img{opacity:0}
.brand .piece.tourne{width:104px;height:104px;cursor:grab;touch-action:pan-y;user-select:none;-webkit-user-select:none}
.brand .piece.tourne:active{cursor:grabbing}
.brand .piece.tourne:focus-visible{outline:2px solid #2dd4bf;border-radius:50%}
@media(max-width:640px){.brand .piece.tourne{width:84px;height:84px}}
"""

PLAYER = r"""
/* la piece qui tourne : un demi-tour rendu avec Blender, dans une video a 120 images par seconde (la piece est identique
   des deux cotes, donc la video tourne en boucle). Moitie gauche : la couleur ; moitie droite : la transparence.
   Sans 3D ou sans video, l'image fixe reste affichee. */
  (function(){
    var boite=document.getElementById('piece');
    if(!boite||(navigator.connection&&navigator.connection.saveData))return;
    var cvs=boite.querySelector('canvas'),gl=cvs.getContext('webgl',{premultipliedAlpha:true,antialias:false});
    var v=document.createElement('video');
    if(!gl||!v.canPlayType('video/mp4; codecs="avc1.64002a"'))return;
    v.muted=true;v.loop=true;v.playsInline=true;v.preload='auto';v.setAttribute('muted','');v.setAttribute('playsinline','');

    function ombrage(type,src){var s=gl.createShader(type);gl.shaderSource(s,src);gl.compileShader(s);return s}
    var tex;
    function preparer(){
      var prog=gl.createProgram();
      gl.attachShader(prog,ombrage(gl.VERTEX_SHADER,'attribute vec2 p;varying vec2 uv;void main(){uv=vec2(p.x*.5+.5,.5-p.y*.5);gl_Position=vec4(p,0.,1.);}'));
      gl.attachShader(prog,ombrage(gl.FRAGMENT_SHADER,'precision mediump float;varying vec2 uv;uniform sampler2D t;'
        +'void main(){float u=clamp(uv.x,.001,.999)*.5;vec3 c=texture2D(t,vec2(u,uv.y)).rgb;'
        +'float a=clamp((texture2D(t,vec2(u+.5,uv.y)).g-.02)/.96,0.,1.);gl_FragColor=vec4(min(c,vec3(a)),a);}'));
      gl.linkProgram(prog);gl.useProgram(prog);
      gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,1,-1,-1,1,1,1]),gl.STATIC_DRAW);
      var l=gl.getAttribLocation(prog,'p');gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,2,gl.FLOAT,false,0,0);
      tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);
      [[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]]
        .forEach(function(r){gl.texParameteri(gl.TEXTURE_2D,r[0],r[1])});
    }
    preparer();

    var reduit=!!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches);
    var vis=true,drag=false,lastX=0,vel=0,pos=0,lancee=false,run=false,lastT=0,montre=-1,sale=true;
    function dessine(){
      if(v.readyState<2)return;
      try{gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB,gl.RGB,gl.UNSIGNED_BYTE,v)}catch(e){return}
      gl.viewport(0,0,cvs.width,cvs.height);gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
      montre=v.currentTime;sale=false;boite.classList.add('live');boite.dataset.t=montre.toFixed(3);
    }
    function taille(){
      var w=Math.min(512,Math.round(boite.clientWidth*Math.min(window.devicePixelRatio||1,3)));
      if(w>4&&w!==cvs.width){cvs.width=cvs.height=w;sale=true;go()}
    }
    /* la video joue seule quand la piece est visible, qu'on ne la tient pas et qu'elle n'est pas lancee a la main */
    function lecture(){
      var doit=vis&&!document.hidden&&!drag&&!vel&&!reduit;
      if(doit&&v.paused){var p=v.play();if(p&&p.catch)p.catch(function(){})}
      else if(!doit&&!v.paused)v.pause();
    }
    function aller(dt){
      /* on tient la piece : on se deplace dans la video (une seconde de video = 45 degres) */
      var d=v.duration;if(!d)return;
      pos=(((pos+dt)%d)+d)%d;
      if(!v.seeking)v.currentTime=pos;
    }
    function image(t){
      var dt=Math.max(0,Math.min((t-lastT)/1000||0,.05));lastT=t;
      /* d'abord montrer l'image prete, ensuite seulement demander la suivante : l'inverse figeait la piece */
      if(sale||v.currentTime!==montre)dessine();
      if(vel&&!drag){aller(vel*dt);vel*=Math.exp(-2.6*dt);if(Math.abs(vel)<.05){vel=0;lecture()}}
      if(vis&&!document.hidden&&(drag||vel||sale||!v.paused||v.seeking))requestAnimationFrame(image);else run=false;
    }
    function go(){if(!run&&vis&&!document.hidden){run=true;lastT=performance.now();requestAnimationFrame(image)}}
    function reprendre(){lecture();go()}

    ['loadeddata','playing'].forEach(function(n){v.addEventListener(n,function(){sale=true;go()})});
    /* image trouvee : on la dessine tout de suite, puis on rejoint la position du doigt s'il a avance entre-temps */
    v.addEventListener('seeked',function(){
      sale=true;dessine();
      if(drag&&Math.abs(v.currentTime-pos)>.008)v.currentTime=pos;
      go();
    });
    function charger(){
      if(lancee)return;lancee=true;
      fetch('piece.mp4').then(function(r){if(!r.ok)throw 0;return r.blob()})
        .then(function(b){v.src=URL.createObjectURL(b);v.load();lecture()}).catch(function(){});
      if('ResizeObserver' in window)new ResizeObserver(taille).observe(boite);else window.addEventListener('resize',taille);
      if('IntersectionObserver' in window)new IntersectionObserver(function(e){vis=e[0].isIntersecting;reprendre()}).observe(boite);
      document.addEventListener('visibilitychange',reprendre);
      taille();
    }
    /* on charge la video apres le reste de la page */
    if(document.readyState==='complete')setTimeout(charger,200);else window.addEventListener('load',function(){setTimeout(charger,200)});
    cvs.addEventListener('webglcontextlost',function(e){e.preventDefault();boite.classList.remove('live')});
    cvs.addEventListener('webglcontextrestored',function(){preparer();sale=true;go()});

    var secParPx=function(){return 4/(boite.clientWidth*1.3)};
    boite.addEventListener('pointerdown',function(e){
      if(e.button>0)return;charger();drag=true;lastX=e.clientX;vel=0;pos=v.currentTime||0;
      try{boite.setPointerCapture(e.pointerId)}catch(x){}reprendre();
    });
    boite.addEventListener('pointermove',function(e){
      if(!drag)return;var dx=e.clientX-lastX;lastX=e.clientX;
      aller(dx*secParPx());vel=Math.max(-16,Math.min(16,dx*secParPx()*60*.5+vel*.5));go();
    });
    var fin=function(){if(!drag)return;drag=false;if(Math.abs(vel)<.3)vel=0;reprendre()};
    boite.addEventListener('pointerup',fin);boite.addEventListener('pointercancel',fin);
    boite.addEventListener('keydown',function(e){
      if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();charger();if(!vel)pos=v.currentTime||0;vel+=e.key==='ArrowRight'?2.6:-2.6;reprendre()}
    });
  })();
"""


def video():
    return _read("piece.mp4")


def apply(html, tourne=False):
    """Met la piece dans une page complete."""
    if tourne:
        piece = ('<span class="piece tourne" id="piece" tabindex="0" role="img" aria-label="Pièce Radthal qui tourne. '
                 'Glissez pour la faire tourner."><img src="%s" alt=""><canvas width="208" height="208" aria-hidden="true">'
                 '</canvas></span>' % LOGO)
    else:
        piece = '<span class="piece"><img src="%s" alt=""></span>' % LOGO
    html = html.replace("__PIECE__", piece, 1).replace("__FAVICON__", FAVICON).replace("__LOGO__", LOGO)
    html = html.replace("</style></head>", CSS + "</style></head>", 1)
    if tourne:
        html = html.replace("</script></body></html>", "</script><script>" + PLAYER + "</script></body></html>", 1)
    return html
