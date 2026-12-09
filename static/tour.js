/* Объёмная сцена участка на WebGL без внешних зависимостей. */
(function (global) {
  'use strict';

  function м4() { return new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]); }
  function умн(a, b) {
    var o = new Float32Array(16);
    for (var i = 0; i < 4; i++) for (var j = 0; j < 4; j++) {
      var s = 0;
      for (var k = 0; k < 4; k++) s += a[k*4+j] * b[i*4+k];
      o[i*4+j] = s;
    }
    return o;
  }
  function перен(x,y,z){ var m=м4(); m[12]=x; m[13]=y; m[14]=z; return m; }
  function повY(a){ var m=м4(),c=Math.cos(a),s=Math.sin(a); m[0]=c;m[2]=-s;m[8]=s;m[10]=c; return m; }
  function повX(a){ var m=м4(),c=Math.cos(a),s=Math.sin(a); m[5]=c;m[6]=s;m[9]=-s;m[10]=c; return m; }
  function персп(ф,a,б,д){
    var t=1/Math.tan(ф/2), m=new Float32Array(16);
    m[0]=t/a; m[5]=t; m[10]=(д+б)/(б-д); m[11]=-1; m[14]=2*д*б/(б-д);
    return m;
  }
  function взгляд(е,ц){
    var z=[е[0]-ц[0],е[1]-ц[1],е[2]-ц[2]], l=Math.hypot(z[0],z[1],z[2])||1;
    z=[z[0]/l,z[1]/l,z[2]/l];
    var x=[z[2],0,-z[0]]; l=Math.hypot(x[0],x[1],x[2])||1; x=[x[0]/l,x[1]/l,x[2]/l];
    var y=[z[1]*x[2]-z[2]*x[1], z[2]*x[0]-z[0]*x[2], z[0]*x[1]-z[1]*x[0]];
    return new Float32Array([x[0],y[0],z[0],0, x[1],y[1],z[1],0, x[2],y[2],z[2],0,
      -(x[0]*е[0]+x[1]*е[1]+x[2]*е[2]),
      -(y[0]*е[0]+y[1]*е[1]+y[2]*е[2]),
      -(z[0]*е[0]+z[1]*е[1]+z[2]*е[2]), 1]);
  }
  function лин(h){
    var r=((h>>16)&255)/255, g=((h>>8)&255)/255, b=(h&255)/255;
    return [Math.pow(r,2.2),Math.pow(g,2.2),Math.pow(b,2.2)];
  }

  var VS = 'attribute vec3 aP;attribute vec3 aN;uniform mat4 uPV,uM;uniform mat3 uN;' +
           'varying vec3 vN,vW;void main(){vec4 w=uM*vec4(aP,1.0);vW=w.xyz;vN=uN*aN;gl_Position=uPV*w;}';
  var FS = 'precision mediump float;varying vec3 vN,vW;uniform vec3 uC,uE,uEye;' +
           'void main(){vec3 n=normalize(vN);vec3 v=normalize(uEye-vW);' +
           'vec3 L=normalize(vec3(0.48,0.84,0.36));' +
           'float h=n.y*0.5+0.5;vec3 amb=mix(vec3(0.14,0.15,0.19),vec3(0.42,0.45,0.53),h);' +
           'float d=max(dot(n,L),0.0);vec3 key=vec3(1.0,0.93,0.74)*d*1.05;' +
           'float f=max(dot(n,normalize(vec3(-0.6,0.28,-0.72))),0.0)*0.28;' +
           'float rim=pow(1.0-max(dot(n,v),0.0),2.6)*0.32;' +
           'vec3 hh=normalize(L+v);float sp=pow(max(dot(n,hh),0.0),46.0)*0.24;' +
           'vec3 c=uC*(amb+key+vec3(f)*vec3(0.5,0.7,1.0))+uC*rim*vec3(1.0,0.86,0.42)+vec3(sp)+uE;' +
           'float dist=length(uEye-vW);c=mix(c,vec3(0.032,0.036,0.048),smoothstep(36.0,110.0,dist)*0.9);' +
           'gl_FragColor=vec4(pow(c,vec3(0.4545)),1.0);}';

  function Тур(полотно, метки, адрес) {
    if (!полотно) return null;
    var gl = полотно.getContext('webgl', { antialias: true, alpha: false })
          || полотно.getContext('experimental-webgl', { antialias: true });
    if (!gl) { полотно.parentNode.classList.add('сцена-нет'); return null; }

    function ш(т, и) {
      var s = gl.createShader(т);
      gl.shaderSource(s, и); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      return s;
    }
    var пр;
    try {
      пр = gl.createProgram();
      gl.attachShader(пр, ш(gl.VERTEX_SHADER, VS));
      gl.attachShader(пр, ш(gl.FRAGMENT_SHADER, FS));
      gl.linkProgram(пр);
      if (!gl.getProgramParameter(пр, gl.LINK_STATUS)) throw new Error('link');
    } catch (e) {
      полотно.parentNode.classList.add('сцена-нет');
      return null;
    }

    var А = {
      aP: gl.getAttribLocation(пр,'aP'), aN: gl.getAttribLocation(пр,'aN'),
      uPV: gl.getUniformLocation(пр,'uPV'), uM: gl.getUniformLocation(пр,'uM'),
      uN: gl.getUniformLocation(пр,'uN'), uC: gl.getUniformLocation(пр,'uC'),
      uE: gl.getUniformLocation(пр,'uE'), uEye: gl.getUniformLocation(пр,'uEye')
    };

    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE);
    gl.clearColor(0.031, 0.035, 0.047, 1);

    var кэш = {};
    function гео(к, строй) {
      if (кэш[к]) return кэш[к];
      var d = строй();
      var o = { в: gl.createBuffer(), н: gl.createBuffer(), и: gl.createBuffer(), к: d.i.length };
      gl.bindBuffer(gl.ARRAY_BUFFER, o.в); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(d.v), gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, o.н); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(d.n), gl.STATIC_DRAW);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, o.и); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(d.i), gl.STATIC_DRAW);
      кэш[к] = o; return o;
    }
    function куб(ш,в,г) {
      return гео('к'+ш+'_'+в+'_'+г, function(){
        var x=ш/2,y=в/2,z=г/2,v=[],n=[],i=[];
        var f=[[[x,-y,-z],[x,y,-z],[x,y,z],[x,-y,z],[1,0,0]],
               [[-x,-y,z],[-x,y,z],[-x,y,-z],[-x,-y,-z],[-1,0,0]],
               [[-x,y,-z],[-x,y,z],[x,y,z],[x,y,-z],[0,1,0]],
               [[-x,-y,z],[-x,-y,-z],[x,-y,-z],[x,-y,z],[0,-1,0]],
               [[-x,-y,z],[x,-y,z],[x,y,z],[-x,y,z],[0,0,1]],
               [[x,-y,-z],[-x,-y,-z],[-x,y,-z],[x,y,-z],[0,0,-1]]];
        f.forEach(function(q,j){
          for(var a=0;a<4;a++){ v.push(q[a][0],q[a][1],q[a][2]); n.push(q[4][0],q[4][1],q[4][2]); }
          var b=j*4; i.push(b,b+1,b+2,b,b+2,b+3);
        });
        return {v:v,n:n,i:i};
      });
    }
    function цил(р,в,сг) {
      сг = сг || 16;
      return гео('ц'+р+'_'+в+'_'+сг, function(){
        var v=[],n=[],i=[],j,a,c,s;
        for(j=0;j<=сг;j++){ a=j/сг*6.2832; c=Math.cos(a); s=Math.sin(a);
          v.push(c*р,-в/2,s*р); n.push(c,0,s); v.push(c*р,в/2,s*р); n.push(c,0,s); }
        for(j=0;j<сг;j++){ var b=j*2; i.push(b,b+1,b+3,b,b+3,b+2); }
        var t=v.length/3; v.push(0,в/2,0); n.push(0,1,0);
        for(j=0;j<=сг;j++){ a=j/сг*6.2832; v.push(Math.cos(a)*р,в/2,Math.sin(a)*р); n.push(0,1,0); }
        for(j=0;j<сг;j++) i.push(t,t+1+j,t+2+j);
        var u=v.length/3; v.push(0,-в/2,0); n.push(0,-1,0);
        for(j=0;j<=сг;j++){ a=j/сг*6.2832; v.push(Math.cos(a)*р,-в/2,Math.sin(a)*р); n.push(0,-1,0); }
        for(j=0;j<сг;j++) i.push(u,u+2+j,u+1+j);
        return {v:v,n:n,i:i};
      });
    }
    function сфера(р) {
      return гео('с'+р, function(){
        var v=[],n=[],i=[],la,lo,LA=9,LO=14;
        for(la=0;la<=LA;la++){ var т=la/LA*Math.PI, st=Math.sin(т), ct=Math.cos(т);
          for(lo=0;lo<=LO;lo++){ var ф=lo/LO*6.2832, x=st*Math.cos(ф), y=ct, z=st*Math.sin(ф);
            v.push(x*р,y*р,z*р); n.push(x,y,z); } }
        for(la=0;la<LA;la++) for(lo=0;lo<LO;lo++){
          var a=la*(LO+1)+lo, b=a+LO+1; i.push(a,b,a+1,b,b+1,a+1); }
        return {v:v,n:n,i:i};
      });
    }

    var Ц = {
      бел: лин(0xEDEFF3), кост: лин(0xC9CDD4), сер: лин(0x8A9099),
      тём: лин(0x22262E), чёрн: лин(0x0E1014), жёл: лин(0xFFDB3D),
      ян: лин(0xFF9500), беж: лин(0xB0AA9A), кож: лин(0xD8C9B4),
      экр: лин(0xB8D4C8), пол: лин(0x14171D), крас: лин(0xFC4242)
    };

    function Узел(x,y,z){ this.п=[x||0,y||0,z||0]; this.в=[0,0,0]; this.дети=[]; this.тело=null; this.виден=true; }
    Узел.prototype.доб = function(у){ this.дети.push(у); return у; };
    var корень = new Узел(0,0,0);
    function К(р,ш,в,г,ц,x,y,z,э){ var у=р.доб(new Узел(x,y,z)); у.тело={г:куб(ш,в,г),ц:ц,э:э||[0,0,0]}; return у; }
    function Ц2(р,ра,в,ц,x,y,z,вр,э){ var у=р.доб(new Узел(x,y,z)); у.тело={г:цил(ра,в),ц:ц,э:э||[0,0,0]}; if(вр) у.в=вр; return у; }
    function С(р,ра,ц,x,y,z){ var у=р.доб(new Узел(x,y,z)); у.тело={г:сфера(ра),ц:ц,э:[0,0,0]}; return у; }

    К(корень,150,.2,150,Ц.пол,0,-.74,0);
    К(корень,38,.6,15,Ц.кост,0,-.3,0);
    К(корень,38.4,.16,15.4,Ц.тём,0,-.58,0);
    var i;
    for(i=-17;i<=17;i+=2.6){ К(корень,1.3,.03,.16,Ц.жёл,i,.02,6.4); К(корень,1.3,.03,.16,Ц.жёл,i,.02,-6.4); }
    [[-18,-6.6],[-18,6.6],[18,-6.6],[18,6.6]].forEach(function(p){
      Ц2(корень,.17,.28,Ц.тём,p[0],.14,p[1]); Ц2(корень,.12,.9,Ц.жёл,p[0],.6,p[1]);
      Ц2(корень,.13,.15,Ц.тём,p[0],.78,p[1]); Ц2(корень,.13,.15,Ц.тём,p[0],1.02,p[1]);
    });
    К(корень,33,.22,.2,Ц.тём,0,1.02,3.9);
    К(корень,33,.22,.2,Ц.тём,0,1.02,2.6);
    К(корень,33,.12,1.4,Ц.чёрн,0,.9,3.25);
    for(i=-16;i<=16;i+=1.05){ var рл=Ц2(корень,.12,1.22,Ц.сер,i,1.06,3.25); рл.в=[Math.PI/2,0,0]; }
    for(i=-15;i<=15;i+=5){ К(корень,.2,1,.2,Ц.сер,i,.5,2.7); К(корень,.2,1,.2,Ц.сер,i,.5,3.8); К(корень,.9,.12,.12,Ц.жёл,i,.62,3.95); }

    var склад = корень.доб(new Узел(-13.5,0,-2.3));
    [[-2.9,-1.05],[2.9,-1.05],[-2.9,1.05],[2.9,1.05]].forEach(function(p){ К(склад,.22,4.2,.22,Ц.тём,p[0],2.1,p[1]); });
    [1,2.3,3.6].forEach(function(y){
      К(склад,6,.1,2.3,Ц.сер,0,y,0);
      К(склад,6.1,.2,.16,Ц.жёл,0,y+.1,1.1);
      К(склад,6.1,.2,.16,Ц.жёл,0,y+.1,-1.1);
    });
    for(i=0;i<4;i++){ К(склад,1.2,.9,1.6,Ц.беж,-2.2+i*1.45,1.55,0); К(склад,1.2,.9,1.6,Ц.беж,-2.2+i*1.45,2.85,0); }
    for(i=0;i<5;i++){ var бр=Ц2(склад,.24,2.1,Ц.сер,-2.4+i*1.05,3.95,0); бр.в=[Math.PI/2,0,0]; }
    К(склад,6.2,.16,2.4,Ц.кост,0,4.25,0);

    var станки = [];
    [-4.6,3.4,11.4].forEach(function(x,ind){
      var g = корень.доб(new Узел(x,0,-2.4));
      К(g,6.2,.5,4.4,Ц.тём,0,.25,0);
      К(g,5.9,3.2,4,Ц.бел,0,2.1,0);
      К(g,6.2,.3,4.3,Ц.кост,0,3.85,0);
      К(g,1.6,2.4,.14,Ц.жёл,1.9,2.25,2.05);
      К(g,1.2,1.5,.26,Ц.тём,1.9,2.4,2.2);
      К(g,.9,.48,.05,Ц.экр,1.9,2.85,2.36,[.10,.13,.11]);
      К(g,3.3,1.95,.12,Ц.тём,-.7,2.3,2.02);
      К(g,3,1.7,.1,Ц.сер,-.7,2.3,2.1);
      Ц2(g,.26,1.2,Ц.сер,-.7,2.1,1);
      Ц2(g,.4,.28,Ц.тём,-.7,1.55,1);
      for(var b=0;b<5;b++) К(g,.1,1.2,.06,Ц.тём,-2.95,2.5,-1.3+b*.4);
      К(g,1.6,.25,1.2,Ц.сер,-1.3,4.1,0);
      for(b=0;b<9;b++) К(g,.5,.2,.08,b%2?Ц.чёрн:Ц.жёл,-2.6+b*.6,.6,2.05);
      Ц2(g,.09,.45,Ц.тём,2.4,4.2,0);
      g.маяк = Ц2(g,.09,.4,Ц.жёл,2.4,4.6,0,[.24,.20,.02]);
      g.виден = ind===0;
      станки.push(g);
    });

    var отк = корень.доб(new Узел(15.2,0,-2.2));
    К(отк,3.3,1.25,1.9,Ц.тём,0,.72,0);
    К(отк,3.6,.2,2.2,Ц.бел,0,1.45,0);
    [[-1.5,-.85],[1.5,-.85],[-1.5,.85],[1.5,.85]].forEach(function(p){ К(отк,.15,1.35,.15,Ц.сер,p[0],.68,p[1]); });
    Ц2(отк,.08,.7,Ц.тём,.85,1.9,-.4);
    К(отк,1.6,1,.09,Ц.тём,.85,2.55,-.4);
    К(отк,1.45,.85,.03,Ц.экр,.85,2.55,-.34,[.11,.14,.12]);
    К(отк,1,.06,.4,Ц.тём,.65,1.58,.5);
    К(отк,.34,2.2,.34,Ц.сер,-1.2,2.65,-.2);
    К(отк,.75,.32,.75,Ц.бел,-1.2,3.6,-.2);
    Ц2(отк,.05,.65,Ц.тём,-1.2,3.1,.1);
    Ц2(отк,.28,.15,Ц.бел,-1.2,1.6,.3);

    var детали = [];
    for(i=0;i<9;i++){
      var pg = корень.доб(new Узел(-16+i*3.7,1.35,3.25));
      Ц2(pg,.31,.4,Ц.бел,0,0,0); Ц2(pg,.13,.44,Ц.тём,0,.02,0);
      детали.push({у:pg, x:-16+i*3.7});
    }

    var люди = [];
    function чел(жил,кас,x,z,роль){
      var g = корень.доб(new Узел(x,0,z));
      Ц2(g,.075,.76,Ц.тём,-.13,.38,0); Ц2(g,.075,.76,Ц.тём,.13,.38,0);
      К(g,.5,.62,.32,жил,0,1.08,0); К(g,.52,.07,.34,Ц.кост,0,1.16,0);
      var л=Ц2(g,.06,.54,жил,-.32,1.06,0), п=Ц2(g,.06,.54,жил,.32,1.06,0);
      С(g,.145,Ц.кож,0,1.54,0); С(g,.17,кас,0,1.62,0); Ц2(g,.2,.05,кас,0,1.56,0);
      люди.push({у:g, л:л, п:п, роль:роль, база:x, ф:Math.random()*6});
    }
    чел(Ц.жёл,Ц.бел,-2.8,.6,'СТ'); чел(Ц.жёл,Ц.бел,5.2,.6,'СТ'); чел(Ц.жёл,Ц.бел,13.2,.6,'СТ');
    чел(Ц.тём,Ц.жёл,-7.4,-.4,'НЛ'); чел(Ц.бел,Ц.бел,17.2,.4,'ОТ'); чел(Ц.ян,Ц.жёл,-12.2,1.2,'КЛ');

    var кольцо = корень.доб(new Узел(0,.06,-2.4));
    var кг = Ц2(кольцо,4.4,.05,Ц.жёл,0,0,0,null,[.26,.22,.02]);

    var кам = { т:-.62, ф:.92, р:38, тт:-.62, тф:.92, тр:38 };
    var цель = [0,1.4,0];
    var比例 = 1.7;
    var тян = false, пх = 0, пф = 0;
    var данные = { станки:1, операторы:1, узкие:[], выпуск:10 };
    var виден = true, посл = 0;

    function размер() {
      var п = Math.min(global.devicePixelRatio || 1, 2);
      var ш = полотно.clientWidth || 900, в = полотно.clientHeight || 450;
      полотно.width = Math.round(ш*п); полотно.height = Math.round(в*п);
      gl.viewport(0,0,полотно.width,полотно.height);
      比例 = ш/в;
    }
    размер();
    global.addEventListener('resize', размер);
    if ('ResizeObserver' in global) new ResizeObserver(размер).observe(полотно);
    if ('IntersectionObserver' in global) {
      new IntersectionObserver(function(з){ виден = з[0].isIntersecting; }, {threshold:.01}).observe(полотно);
    }

    полотно.addEventListener('pointerdown', function(e){
      тян = true; пх = e.clientX; пф = e.clientY;
      полотно.classList.add('тян');
      try { полотно.setPointerCapture(e.pointerId); } catch(_){}
    });
    полотно.addEventListener('pointermove', function(e){
      if (!тян) return;
      кам.тт -= (e.clientX-пх)*.006;
      кам.тф = Math.max(.22, Math.min(1.4, кам.тф - (e.clientY-пф)*.005));
      пх = e.clientX; пф = e.clientY;
    });
    function отп(e){ тян=false; полотно.classList.remove('тян'); try{полотно.releasePointerCapture(e.pointerId);}catch(_){} }
    полотно.addEventListener('pointerup', отп);
    полотно.addEventListener('pointercancel', отп);
    полотно.addEventListener('wheel', function(e){
      e.preventDefault();
      кам.тр = Math.max(14, Math.min(70, кам.тр + e.deltaY*.035));
    }, {passive:false});

    var точки = [
      {к:'склад', наз:'Склад заготовок', п:[-13.5,5,-2.3]},
      {к:'станок', наз:'Станок ЧПУ', п:[-4.6,5.3,-2.4]},
      {к:'отк', наз:'Пост контроля', п:[15.2,4.4,-2.2]}
    ];
    var элементы = {};
    if (метки) {
      точки.forEach(function(т){
        var э = document.createElement('button');
        э.className = 'тур-метка'; э.type = 'button';
        э.innerHTML = '<i></i>' + т.наз;
        э.addEventListener('click', function(){
          кам.тт = т.к==='склад' ? -1.0 : т.к==='отк' ? -.15 : -.5;
          кам.тр = 24;
          цель = [т.п[0], 1.8, т.п[2]];
        });
        метки.appendChild(э);
        элементы[т.к] = э;
      });
    }

    function применить() {
      var к = Math.max(0, Math.min(3, данные.станки|0));
      var поз = к===1 ? [-4.6] : к===2 ? [-6.4,3.4] : [-7.6,1.4,10.4];
      станки.forEach(function(g,i){ g.виден = i<к; if(i<к) g.п[0]=поз[i]; });
      var оп = Math.max(0, Math.min(3, данные.операторы|0)), сч = 0;
      люди.forEach(function(ч){
        if (ч.роль === 'СТ') {
          var нужен = сч < оп && сч < к;
          ч.у.виден = нужен;
          if (нужен && поз[сч] != null) { ч.база = поз[сч]+1.8; ч.у.п[0]=ч.база; }
          сч++;
        }
      });
      var уз = (данные.узкие && данные.узкие[0]) || '';
      var зона = уз==='ОТ' ? 'отк' : уз==='КЛ' ? 'склад' : 'станок';
      кольцо.п[0] = зона==='отк' ? 15.2 : зона==='склад' ? -13.5 : (к>0 ? поз[0] : -4.6);
      кольцо.п[2] = зона==='отк' ? -2.2 : зона==='склад' ? -2.3 : -2.4;
      кг.тело.ц = данные.выпуск > 0 ? Ц.жёл : Ц.крас;
      точки.forEach(function(т){
        var э = элементы[т.к];
        if (э) э.classList.toggle('уз', т.к===зона && данные.выпуск>0);
      });
      if (к>0) точки[1].п[0] = поз[0];
    }

    function обновить() {
      if (!адрес) return;
      fetch(адрес, { credentials:'same-origin' })
        .then(function(r){ return r.json(); })
        .then(function(д){ данные = д; применить(); })
        .catch(function(){});
    }
    применить();
    обновить();
    setInterval(обновить, 2500);

    var НМ = new Float32Array(9);
    function обход(у, род, список) {
      if (!у.виден) return;
      var m = умн(перен(у.п[0],у.п[1],у.п[2]), умн(повY(у.в[1]), повX(у.в[0])));
      var мир = умн(род, m);
      if (у.тело) список.push({у:у, м:мир});
      for (var i=0;i<у.дети.length;i++) обход(у.дети[i], мир, список);
    }

    function кадр(теперь) {
      requestAnimationFrame(кадр);
      var dt = Math.min(.05, (теперь-посл)/1000); посл = теперь;
      if (!виден) return;
      var k = 1 - Math.pow(.0018, dt), t = теперь/1000;
      кам.т += (кам.тт-кам.т)*k; кам.ф += (кам.тф-кам.ф)*k; кам.р += (кам.тр-кам.р)*k;
      var sp = Math.sin(кам.ф), cp = Math.cos(кам.ф);
      var око = [цель[0]+кам.р*sp*Math.sin(кам.т), цель[1]+кам.р*cp, цель[2]+кам.р*sp*Math.cos(кам.т)];
      var pv = умн(персп(32*Math.PI/180, 比例, .5, 260), взгляд(око, цель));

      if (данные.выпуск > 0) {
        var v = 3.1 * (данные.выпуск/10);
        детали.forEach(function(д){
          д.x += v*dt;
          if (д.x > 16.5) д.x = -16.5;
          д.у.п[0] = д.x; д.у.в[1] += dt*.7;
        });
      }
      люди.forEach(function(ч){
        if (!ч.у.виден) return;
        ч.у.п[1] = Math.sin(t*2.1+ч.ф)*.026;
        var amp = ч.роль==='СТ' ? .5 : .28;
        ч.л.в[0] = Math.sin(t*2.6+ч.ф)*amp;
        ч.п.в[0] = -Math.sin(t*2.6+ч.ф)*amp*.8;
        if (ч.роль==='КЛ') {
          var w = Math.sin(t*.42+ч.ф);
          ч.у.п[0] = ч.база + w*3.2;
          ч.у.в[1] = w>0 ? Math.PI/2 : -Math.PI/2;
        }
      });
      станки.forEach(function(g){
        if (g.виден && g.маяк) {
          var м = 0.55 + 0.45*Math.sin(t*2.2);
          g.маяк.тело.э = [.24*м, .20*м, .02*м];
        }
      });

      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(пр);
      gl.uniformMatrix4fv(А.uPV, false, pv);
      gl.uniform3fv(А.uEye, oko);
      gl.enableVertexAttribArray(А.aP);
      gl.enableVertexAttribArray(А.aN);

      var список = [];
      обход(корень, м4(), список);
      for (var i=0;i<список.length;i++) {
        var з = список[i], w = з.м, тело = з.у.тело;
        НМ[0]=w[0]; НМ[1]=w[1]; НМ[2]=w[2];
        НМ[3]=w[4]; НМ[4]=w[5]; НМ[5]=w[6];
        НМ[6]=w[8]; НМ[7]=w[9]; НМ[8]=w[10];
        gl.uniformMatrix4fv(А.uM, false, w);
        gl.uniformMatrix3fv(А.uN, false, НМ);
        gl.uniform3fv(А.uC, тело.ц);
        gl.uniform3fv(А.uE, тело.э);
        gl.bindBuffer(gl.ARRAY_BUFFER, тело.г.в); gl.vertexAttribPointer(А.aP,3,gl.FLOAT,false,0,0);
        gl.bindBuffer(gl.ARRAY_BUFFER, тело.г.н); gl.vertexAttribPointer(А.aN,3,gl.FLOAT,false,0,0);
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, тело.г.и);
        gl.drawElements(gl.TRIANGLES, тело.г.к, gl.UNSIGNED_SHORT, 0);
      }

      if (метки) {
        var прям = полотно.getBoundingClientRect();
        точки.forEach(function(т){
          var э = элементы[т.к]; if (!э) return;
          var x=т.п[0], y=т.п[1], z=т.п[2];
          var cx = pv[0]*x+pv[4]*y+pv[8]*z+pv[12];
          var cy = pv[1]*x+pv[5]*y+pv[9]*z+pv[13];
          var cw = pv[3]*x+pv[7]*y+pv[11]*z+pv[15];
          if (cw <= 0) { э.style.display='none'; return; }
          э.style.display='';
          э.style.left = ((cx/cw*.5+.5)*прям.width)+'px';
          э.style.top  = ((-cy/cw*.5+.5)*прям.height)+'px';
        });
      }
    }
    requestAnimationFrame(кадр);
    return { обновить: обновить };
  }

  global.Тур = Тур;
})(window);