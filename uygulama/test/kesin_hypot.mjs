// Python math.hypot ile son basamağa kadar aynı (kesin tam sayı hesabı). node --import ./kesin_hypot.mjs karsilastir.mjs VAKA.json
// Tarayıcının hypot'ı son basamakta farklı yuvarlar; eşit iki hızda "hızlanıyor mu" sorusu bu yüzden bazen öbür yana düşer.
const F=new Float64Array(1),U=new BigUint64Array(F.buffer);
const isq=n=>{if(n<2n)return n;let x=BigInt(Math.floor(Math.sqrt(Number(n))));for(let i=0;i<4;i++)x=(x+n/x)>>1n;while(x*x>n)x--;while((x+1n)*(x+1n)<=n)x++;return x};
const parca=v=>{F[0]=Math.abs(v);const e=Number(U[0]>>52n),m=(U[0]&((1n<<52n)-1n));return e?[m|(1n<<52n),e-1075]:[m,-1074]};
const eski=Math.hypot;
Math.hypot=(a,b)=>{ if(b===undefined||!Number.isFinite(a)||!Number.isFinite(b)||Math.min(Math.abs(a),Math.abs(b))<1e-60)return eski(a,b??0);
 const [m,e]=parca(a),[n,f]=parca(b),g=Math.min(e,f); if(Math.abs(e-f)>200)return eski(a,b);
 const s=(m<<BigInt(e-g))**2n+(n<<BigInt(f-g))**2n, k=isq(s<<120n); return Number(k)*2**(g-60); };
