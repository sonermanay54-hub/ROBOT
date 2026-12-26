// Uygulama aynı kararı "tekrar" sayısıyla tek satıra topluyor; rapor.py bunu boşluk sanıyor.   node uygulama_kaydi.cjs CIKTI.jsonl
const fs = require('fs'), path = require('path'), R = require(path.join(__dirname, '../../uygulama/kaynak/karar.js'));
const k = { karar: 'gecir', kural: [], neden: 'Sınır yok', vx: .4, vy: 0, wz: 0 }, L = [];
for (const [t, n] of [[0, 0], [6, 119], [13, 139], [19, 119]]) L.push(R.satirYap(L[L.length - 1], t, { vx: .4, vy: 0, wz: 0 }, k, [1 + .4 * t, 4], n, {}));
fs.writeFileSync(process.argv[2], L.map(s => JSON.stringify(s)).join('\n') + '\n');
console.log('zincir', R.zincirBak(L), '| son iki satır silinince', R.zincirBak(L.slice(0, 2)), '(-1 = sağlam)');
