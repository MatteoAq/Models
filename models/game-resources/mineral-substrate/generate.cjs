/* One connected, mica-like mineral book. All laminae share projected boundaries.
   No image assets; deterministic vector shading and cleavage details. */
function generate(){
 const f=v=>String(Math.round(v*1000)/1000), p=xy=>xy.map(f).join(' '), path=pts=>'M'+pts.map(p).join('L')+'Z';
 const mix=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t), clamp=(v,l,h)=>Math.max(l,Math.min(h,v));
 let rng=324739;const rand=()=>((rng=(Math.imul(rng,1664525)+1013904223)>>>0)/4294967296);
 const color=(rgb)=>'#'+rgb.map(v=>Math.round(clamp(v,0,255)).toString(16).padStart(2,'0')).join('');
 const shape=(d,fill,attr='')=>`<path d="${d}" fill="${fill}"${attr?' '+attr:''}/>`;
 const poly=(pts,fill,attr='')=>shape(path(pts),fill,attr);
 const linear=(id,x1,y1,x2,y2,stops)=>`<linearGradient id="${id}" gradientUnits="userSpaceOnUse" x1="${f(x1)}" y1="${f(y1)}" x2="${f(x2)}" y2="${f(y2)}">${stops.map(([o,c,a=1])=>`<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join('')}</linearGradient>`;
 // Projected basal plane. Front chain is ordered left to right, the back
 // perimeter closes right to left. The index at 7 is the main front ridge.
 const edgeRaw=[[7.4,25.9],[10.5,30],[15.4,31.8],[18.1,34.9],[24.3,36.1],[28.1,38.5],[31.6,39.1],[35,40.4],[40.6,36.7],[45.5,34.9],[49.1,31.6],[53.4,29.8],[57,24.5]];
 const backRaw=[[55.7,19.5],[51.8,17.4],[47.6,13.4],[44.2,12.7],[40,9.3],[34.2,7.2],[30.4,9.8],[23.3,11.2],[20.6,14.4],[15.4,16.3],[11.3,20.2],[8.6,21.7]];
 const project=([x,y])=>[x,7.2+(y-7.2)*0.82];
 const edge=edgeRaw.map(project),back=backRaw.map(project);
 const top=edgeRaw.concat(backRaw), topD=path(top);
 const offsets=[0,4.3,6.4,7.5,11.9,14,15.2,19.5,21.4,22.3,23.5];
 const relief=[.25,-.5,.4,-.7,.3,.2,-.25,.4,-.3,.5,-.4,.15,.25];
 const layers=offsets.map((z,j)=>edge.map(([x,y],i)=>{
    const t=z/23.5, local=(j===0?0:(Math.sin(i*.65+z*.22)*.85+relief[i]*.53)*Math.sin(Math.PI*z/23.5));
    // Sidewall recession and local breakage, not detached translated plates.
    return [x+(31.5-x)*t*.16+(j===0?0:(Math.sin(z*.22+i*.72)-Math.sin(i*.72))*.85),y+z*(.81+.19*Math.sin(Math.PI*i/(edge.length-1)))+local];
 }));
 // The common side silhouette is formed by the exact profiles of the visible strata.
 const hull=[edge[0],...back.slice().reverse(),edge.at(-1),...layers.slice(1).map(a=>a.at(-1)),...layers.at(-1).slice(0,-1).reverse(),...layers.slice(1,-1).reverse().map(a=>a[0])];
 const sideHull=edge.concat(layers.slice(1).map(a=>a[a.length-1])).concat([...layers.at(-1)].reverse()).concat(layers.slice(1,-1).reverse().map(a=>a[0]));
 let defs=[linear('body',7,18,53,56,[[0,'#c7d0d4'],[.42,'#768795'],[1,'#34414e']]),linear('top',13,10,47,39,[[0,'#d7e1e4'],[.22,'#a5b7c1'],[.48,'#d4dfe2'],[.64,'#bac9d0'],[.85,'#889dab'],[1,'#a2b3bf']]),linear('upper',12,13,35,30,[[0,'#e3e9e9'],[.3,'#c7d6db'],[.67,'#a5b7c4'],[1,'#c1d0d5']]),linear('reflection',13,14,42,36,[[0,'#f8f6ea',0],[.22,'#f8f6ea',.44],[.49,'#f7f5e9',.04],[.71,'#ffffff',.26],[1,'#f5f7f2',0]]),`<clipPath id="topclip"><path d="${topD}"/></clipPath>`,`<clipPath id="sideclip"><path d="${path(sideHull)}"/></clipPath>`];
 defs.push(`<clipPath id="whole"><path d="${path(hull)}"/></clipPath>`);
 let parts=[poly(hull,'url(#body)'),'<g>'];
 // Continuous laminae. Two large faces meet at the front ridge; no tiny
 // separately shaded columns. The thickness of each band varies with the rock.
 const tones=[1.22,0.43,0.82,1.10,0.44,0.72,1.02,0.46,0.69,0.81];
 const strip=(a,b)=>a.concat(b.slice().reverse());
 for(let j=offsets.length-2;j>=0;j--){
   let a=layers[j],b=layers[j+1];
   for(let side=0;side<2;side++){
     let lo=side===0?0:7,hi=side===0?8:edge.length, A=a.slice(lo,hi),B=b.slice(lo,hi);
     let brightness=tones[j]*(1-.13*j/9)*(side===0?1:.74), base=[155,174,187].map(c=>c*brightness);
     let id='b'+j+'_'+side;defs.push(linear(id,A[0][0],A[0][1],A.at(-1)[0],A.at(-1)[1],[[0,color(base.map(v=>v*1.10))],[.47,color(base)],[1,color(base.map(v=>v*.87))]]));
     parts.push(poly(strip(A,B),`url(#${id})`));
     const band=(u)=>A.map((v,i)=>mix(v,B[i],u));
     // Dark recessed contact, then a narrow, mineral-specific reflective edge.
     parts.push(poly(strip(band(.83),B),'#1c2a38','opacity=".26"'));
     if(offsets[j+1]-offsets[j]>.9){
       let w=side===0?.18:.12;
       parts.push(poly(strip(A,band(w)),'#e1e9e9',`opacity="${f((j%3===0?.64:.29)*(side===0?1:.75))}"`));
     }
   }
   // Reflective cleavage edges taper locally and remain attached to the
   // corresponding layer boundary. No full-width decorative strokes.
   for(let k=0;k<4;k++){
     let i=Math.floor(rand()*(edge.length-2)), t0=.05+.22*rand(),t1=.70+.26*rand(),w=.18+.32*rand();
     if(j===0)w*=1.35;
     let aa=mix(a[i],a[i+1],t0),bb=mix(a[i],a[i+1],t1),mid=mix(aa,bb,.52),low=[mid[0],mid[1]+w];
     parts.push(poly([aa,mid,bb,low],j%3===0?'#edf0e7':'#bdcdd5',`opacity="${f(.32+rand()*.45)}"`));
   }
   // Sub-laminae are thin, irregular and never cross a neighboring band.
   if(offsets[j+1]-offsets[j]>1.8)for(let k=0;k<8;k++){
      let i=Math.floor(rand()*(edge.length-1)),u=.08+rand()*.48,v=Math.min(.99,u+.18+rand()*.46),h=.20+rand()*.61;
      let l=mix(a[i],b[i],h),r=mix(a[i+1],b[i+1],h),A=mix(l,r,u),B=mix(l,r,v),M=mix(A,B,.52);
      parts.push(poly([A,[M[0],M[1]+.09+rand()*.13],B,[M[0],M[1]-.06]],rand()<.52?'#d2dee0':'#303e4d',`opacity="${f(.24+rand()*.26)}"`));
   }
 }
 // Opaque top and one broad, slightly lifted cleavage terrace. Its contour
 // extends into the back/left perimeter; no isolated plates on top.
 parts.push('<g transform="translate(0 1.296000) scale(1 0.82)">',poly(top,'url(#top)'));
 const boundary=[[8,25.6],[13.2,24.8],[17.7,22.9],[21,23.1],[25.4,20.2],[30.9,19.5],[34.8,17.1],[39.1,16.5],[44.2,12.7]];
 const terrace=boundary.concat(backRaw.slice(4),[[7.4,25.9]]);
 let ledge=boundary.map(([x,y],i)=>[x+.2,y+.65+.47*Math.sin(i*1.7)**2]);
 parts.push('<g clip-path="url(#topclip)">',poly(boundary.concat([...ledge].reverse()),'#5b7080','opacity=".62"'),poly(terrace,'url(#upper)'));
 // Shared stepped edge is a tapering pearl highlight, following the actual
 // cleavage boundary. Thin upper sub-flakes lie inside the same surface.
 for(let i=0;i<boundary.length-1;i++){
    let A=boundary[i],B=boundary[i+1],M=mix(A,B,.54),w=.15+.20*Math.sin(i*.9)**2;
    parts.push(poly([A,M,B,[M[0],M[1]+w]],'#f5f6ec','opacity=".76"'));
 }
 // Broad low-frequency reflection plus sparse, anisotropic mica microfacets.
 parts.push(poly(top,'url(#reflection)'));
 for(let k=0;k<440;k++){
    let x=8+rand()*49,y=9+rand()*31, w=.14+rand()**2*1.3,len=.35+rand()**2*3.4, slope=-.30+rand()*.20;
    let A=[x,y],B=[x+len*.48,y+len*slope-w*.6],C=[x+len,y+len*slope],D=[x+len*.44,y+len*slope+w*.48];
    let a=(.025+rand()*.13)*(0.55+.45*Math.sin(x*.17+y*.23)**2);
    parts.push(poly([A,B,C,D],rand()>.42?'#f3f5ef':'#526b7a',`opacity="${f(a)}"`));
 }
 // Several fine, discontinuous cleavage traces; geometry follows the plane
 // rather than being white decorative linework. Use tapered polygons.
 for(let k=0;k<34;k++){
    let x=9+rand()*46,y=10+rand()*29,L=1+rand()*4.4, w=.035+rand()*.07;
    let A=[x,y],M=[x+L*.52,y-L*.16],B=[x+L,y-L*.32];
    parts.push(poly([A,[M[0],M[1]-w],B,[M[0],M[1]+w]],k%3?'#e4eceb':'#506a7c',`opacity="${f(.15+rand()*.29)}"`));
 }
 parts.push('</g>','</g>');
 // Rim at actual intersection of the upper plane and front surface.
 for(let i=0;i<edge.length-1;i++){
    let A=edge[i],B=edge[i+1],M=mix(A,B,.48),w=.3+.3*Math.sin(i*1.2)**2;
    parts.push(poly([A,B,[B[0],B[1]+w*.46],[M[0],M[1]+w],[A[0],A[1]+w*.32]],'#e3eaeb',`opacity="${f(.48+.35*Math.sin(i*.65)**2)}"`));
 }
 parts.push('</g>');
 return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">\n<title>Layered mineral substrate</title>\n<defs>\n${defs.join('\n')}\n</defs>\n${parts.join('\n')}\n</svg>\n`;
}
if(typeof module!=='undefined'){module.exports=generate;if(require.main===module)process.stdout.write(generate());}
