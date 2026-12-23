// Sztos: serwer zamówień i kodów (Cloudflare Worker + baza D1).
// Ten plik jest publiczny. Klucze są tylko w ustawieniach Workera (Settings > Variables and Secrets):
//   DB (powiązanie D1), ADMIN, TPAY_ID, TPAY_SEKRET, TPAY_TRYB ("test" albo "prod"), BREVO_KLUCZ, MAIL_OD, SPRZEDAZ ("tak" włącza zamówienia)
const STRONA = 'https://cebulaczek02.github.io/sztos/', ORIGIN = 'https://cebulaczek02.github.io';
const CENY = {1: 20, 3: 50, 30: 149}, DZIEN = 864e5, PRZENOSINY = 2;
const TABELE = [
  `CREATE TABLE IF NOT EXISTS zam (id TEXT PRIMARY KEY, token TEXT NOT NULL, utw INTEGER NOT NULL, dni INTEGER NOT NULL, start TEXT NOT NULL,
   kwota INTEGER NOT NULL, imie TEXT, email TEXT, zgody TEXT, tr TEXT, stan TEXT NOT NULL, spr INTEGER NOT NULL DEFAULT 0, opl INTEGER,
   kod TEXT UNIQUE, od INTEGER, do INTEGER, mail TEXT NOT NULL DEFAULT 'nie', urz TEXT, zmiany INTEGER NOT NULL DEFAULT 0)`,
  'CREATE TABLE IF NOT EXISTS proby (k TEXT PRIMARY KEY, n INTEGER NOT NULL, t INTEGER NOT NULL)',
  'CREATE TABLE IF NOT EXISTS dane (wersja TEXT NOT NULL, nr INTEGER NOT NULL, tresc TEXT NOT NULL, PRIMARY KEY (wersja, nr))',
  'CREATE TABLE IF NOT EXISTS ust (k TEXT PRIMARY KEY, v TEXT NOT NULL)'];

const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
const los = n => hex(crypto.getRandomValues(new Uint8Array(n)));
const sha = async s => hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)));
const rowne = async (a, b) => { const [x, y] = await Promise.all([sha(String(a)), sha(String(b))]); let r = 0; for (let i = 0; i < x.length; i++) r |= x.charCodeAt(i) ^ y.charCodeAt(i); return r === 0; };
const json = (o, s = 200) => new Response(JSON.stringify(o), {status: s, headers: {'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store'}});
const blad = (kod, tekst, s = 400, x = {}) => json({blad: kod, tekst, ...x}, s);
const esc = s => String(s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');

// Czas polski
const czesci = t => Object.fromEntries(new Intl.DateTimeFormat('en-CA', {timeZone: 'Europe/Warsaw', hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', second: '2-digit'}).formatToParts(new Date(t)).map(x => [x.type, x.value]));
const dzien = t => { const c = czesci(t); return `${c.year}-${c.month}-${c.day}`; };
const plus = (d, n) => new Date(Date.parse(d + 'T00:00:00Z') + n * DZIEN).toISOString().slice(0, 10);
const polnoc = d => { const g = Date.parse(d + 'T00:00:00Z'), c = czesci(g); return g - (Date.UTC(+c.year, c.month - 1, +c.day, +c.hour, +c.minute, +c.second) - g); };
const MIES = 'stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia'.split(' ');
function dniTekst(kw) {
  const [a, b] = [dzien(kw[0]), dzien(kw[1] - 1)].map(d => d.split('-').map(Number)), B = b[2] + ' ' + MIES[b[1] - 1];
  if (a.join() === b.join()) return B;
  const ile = (Date.UTC(b[0], b[1] - 1, b[2]) - Date.UTC(a[0], a[1] - 1, a[2])) / DZIEN;
  return a[2] + (a[1] === b[1] ? '' : ' ' + MIES[a[1] - 1]) + (ile === 1 ? ' i ' : '–') + B;
}
const pakiet = n => n === 1 ? '1 dzień' : n + ' dni';

// Okno pakietu. Dzień wybrany: pełne dni od północy. Od razu albo gdy wpłata przyszła po starcie: od chwili wpłaty.
function okno(z, teraz) {
  if (z.start !== 'od razu') { const od = polnoc(z.start); if (teraz <= od) return [od, polnoc(plus(z.start, z.dni))]; }
  return [teraz, teraz + z.dni * DZIEN];
}

// Składa aplikację klienta z danych wysłanych przez serwer.py. Te same zasady co strip_window w make_client.py.
export function zloz(szablon, m, kw) {
  const inn = t => t >= kw[0] && t < kw[1], full = k => inn(m.first[k] ?? 0), good = i => inn(i.t) || full(i.sp + i.d);
  const dni = new Set(), dzis = dzien(kw[0]), cut = [];
  for (const L of [m.M, m.BK]) for (const i of L) if (i.d) { if (good(i)) dni.add(i.d); else if (i.t < kw[0]) cut.push([i.d, i.g]); }
  for (const k in m.first) if (full(k)) dni.add(k.slice(1));
  const kd0 = [...dni].sort()[0] || dzis, lista = L => L.filter(i => !i.d || good(i) || (i.d < kd0 && i.d < dzis)).map(i => i.x).join(',');
  const w = {M: lista(m.M), BK: lista(m.BK), KW: JSON.stringify(kw), CUT: JSON.stringify(cut), DNI: dniTekst(kw),
    TX: '[' + m.TX.filter(i => inn(i.t) || dni.has(i.d)).map(i => i.x) + ']',
    TASH: '[' + m.TASH.filter(i => i.t.every(inn)).map(i => i.x) + ']',
    BETS: '[' + m.BETS.filter(i => full(i.sp + i.d) || i.d < kd0).map(i => i.x) + ']'};
  return szablon.map((s, i) => i % 2 ? w[s] : s).join('');
}
let dane = null;
async function wczytaj(db) {
  const v = (await db.prepare("SELECT v FROM ust WHERE k='wersja'").first())?.v;
  if (!v) return null;
  if (dane?.v !== v) {
    const {results} = await db.prepare('SELECT tresc FROM dane WHERE wersja=? ORDER BY nr').bind(v).all();
    const [m, ...cz] = results.map(r => r.tresc), {szablon, ...reszta} = JSON.parse(m);
    dane = {v, m: reszta, szablon: szablon.map(s => typeof s === 'string' ? s : s.map(n => cz[n]).join(''))};
  }
  return dane;
}

// Limit prób z jednego adresu na godzinę. Adres IP zapisujemy tylko jako skrót.
async function limit(env, req, co, max, dodaj = true) {
  let ip = req.headers.get('CF-Connecting-IP') || '?';
  if (ip.includes(':')) ip = ip.split(':').slice(0, 4).join(':');
  const t = Math.floor(Date.now() / 36e5), k = co + (await sha(env.ADMIN + ip)).slice(0, 24);
  if (!dodaj) { const r = await env.DB.prepare('SELECT n FROM proby WHERE k=? AND t=?').bind(k, t).first(); return !r || r.n < max; }
  const r = await env.DB.prepare('INSERT INTO proby (k,n,t) VALUES (?1,1,?2) ON CONFLICT(k) DO UPDATE SET n=CASE WHEN t=?2 THEN n+1 ELSE 1 END, t=?2 RETURNING n').bind(k, t).first();
  if (Math.random() < .02) await env.DB.prepare('DELETE FROM proby WHERE t<?').bind(t - 24).run();
  return r.n <= max;
}

// Tpay
let zeton = null;
async function tpay(env, metoda, sciezka, tresc) {
  const api = env.TPAY_TRYB === 'prod' ? 'https://api.tpay.com' : 'https://openapi.sandbox.tpay.com';
  const wyslij = async (m, s, b, h = {}) => {
    const r = await fetch(api + s, {method: m, headers: {'Content-Type': 'application/json', Accept: 'application/json', ...h}, body: b && JSON.stringify(b)});
    const o = await r.json().catch(() => ({}));
    if (!r.ok || o.result === 'failed') throw Error('Tpay ' + s.split('/')[1] + ' ' + r.status + ' ' + JSON.stringify(o.errors || o.error || '').slice(0, 300));
    return o;
  };
  if (!zeton || zeton.api !== api || zeton.id !== env.TPAY_ID || zeton.do < Date.now() + 6e4) {
    const o = await wyslij('POST', '/oauth/auth', {client_id: env.TPAY_ID, client_secret: env.TPAY_SEKRET});
    zeton = {api, id: env.TPAY_ID, v: o.access_token, do: Date.now() + (o.expires_in || 600) * 1e3};
  }
  return wyslij(metoda, sciezka, tresc, {Authorization: 'Bearer ' + zeton.v});
}

async function zamow(req, env) {
  if (env.SPRZEDAZ !== 'tak') return blad('wylaczone', 'Sprzedaż jeszcze nie ruszyła.', 503);
  const b = await req.json().catch(() => null), teraz = Date.now(), dzis = dzien(teraz);
  if (!b || !Object.hasOwn(CENY, b.dni) || typeof b.dni !== 'number') return blad('pakiet', 'Nie ma takiego pakietu.');
  if (b.start !== 'od razu' && ![1, 2, 3].some(n => plus(dzis, n) === b.start)) return blad('start', 'Wybierz start w ciągu 3 dni.');
  const email = String(b.email || '').trim(), imie = String(b.imie || '').trim().replace(/\s+/g, ' ');
  if (email.length > 120 || !/^[^\s@<>"]+@[^\s@<>"]+\.[^\s@<>".]{2,}$/.test(email)) return blad('email', 'Wpisz poprawny e-mail.');
  if (imie.length < 3 || imie.length > 80 || /[<>"]/.test(imie)) return blad('imie', 'Wpisz imię i nazwisko.');
  if (b.wiek18 !== true || b.regulamin !== true || b.kodPrzed14Dniami !== true) return blad('zgody', 'Zaznacz obie zgody.');
  if (!await limit(env, req, 'z', 10)) return blad('limit', 'Za dużo prób. Spróbuj za godzinę.', 429);
  const z = {id: los(8), token: los(16)}, adres = STRONA + 'oferta.html?z=' + z.id + '.' + z.token;
  const t = await tpay(env, 'POST', '/transactions', {amount: CENY[b.dni], description: 'Sztos, dostęp na ' + pakiet(b.dni), hiddenDescription: z.id, lang: 'pl',
    payer: {email, name: imie}, callbacks: {payerUrls: {success: adres, error: adres + '&blad=1'}, notification: {url: new URL('/tpay', req.url).href}}});
  if (!t.transactionId || !t.transactionPaymentUrl) throw Error('Tpay: brak adresu płatności');
  await env.DB.prepare('INSERT INTO zam (id,token,utw,dni,start,kwota,imie,email,zgody,tr,stan) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
    .bind(z.id, await sha(z.token), teraz, b.dni, b.start, CENY[b.dni], imie, email, 'wiek18,regulamin,kodPrzed14Dniami ' + new Date(teraz).toISOString(), t.transactionId, 'czeka').run();
  return json({url: t.transactionPaymentUrl});
}

const losKod = () => { const b = new Uint32Array(1); do crypto.getRandomValues(b); while (b[0] >= 4e9); return String(1e7 + b[0] % 9e7); };

// Pyta Tpay o wpłatę i nadaje kod dokładnie raz, nawet gdy powiadomienie przyjdzie kilka razy naraz
async function sprawdz(env, z) {
  if (!['czeka', 'oplacone'].includes(z.stan) || !z.tr) return z;
  const teraz = Date.now(), t = await tpay(env, 'GET', '/transactions/' + encodeURIComponent(z.tr));
  if (z.stan === 'oplacone') { // pieniądze cofnięte: kod przestaje działać
    if (['refund', 'chargeback'].includes(t.status)) { await env.DB.prepare("UPDATE zam SET stan='zwrot' WHERE id=?").bind(z.id).run(); return {...z, stan: 'zwrot'}; }
    return z;
  }
  const zl = x => Math.round(Number(x) * 100) === z.kwota * 100, wpl = t.payments?.amountPaid;
  if (t.status !== 'correct') return z;
  if (t.hiddenDescription !== z.id || !zl(t.amount) || (wpl != null && !zl(wpl)) || (t.currency && t.currency !== 'PLN')) { console.log('Wpłata nie pasuje do zamówienia', z.id, t.amount, wpl, t.currency); return z; }
  const kw = okno(z, teraz);
  for (let i = 0; i < 5; i++) try {
    await env.DB.prepare("UPDATE zam SET stan='oplacone',opl=?,kod=?,od=?,do=? WHERE id=? AND stan='czeka'").bind(teraz, losKod(), kw[0], kw[1], z.id).run();
    break;
  } catch (e) { if (i === 4 || !/UNIQUE/i.test(String(e))) throw e; }
  return env.DB.prepare('SELECT * FROM zam WHERE id=?').bind(z.id).first();
}

async function wyslijKod(env, z) {
  if (z.stan !== 'oplacone' || !z.email || !env.BREVO_KLUCZ || !env.MAIL_OD) return;
  const r = await env.DB.prepare("UPDATE zam SET mail='w toku' WHERE id=? AND mail IN ('nie','blad')").bind(z.id).run();
  if (!r.meta.changes) return;
  let ok = false;
  try {
    const link = STRONA + '#k=' + z.kod, mecze = z.start === 'od razu' ? 'przez ' + pakiet(z.dni) + ' od zakupu' : dniTekst([z.od, z.do]);
    const w = [['Zamówienie', z.id], ['Pakiet', pakiet(z.dni) + ', ' + z.kwota + ' zł'], ['Mecze', mecze]];
    const zg = 'Potwierdzamy Twoje oświadczenia: masz ukończone 18 lat, akceptujesz regulamin i politykę prywatności, chcesz dostać kod przed upływem 14 dni i wiesz, że po jego otrzymaniu tracisz prawo do odstąpienia od umowy.';
    const st = 'Typy to szacunki, a nie gwarancja wygranej. Hazard może uzależniać. Telefon zaufania: 801 889 880.', urz = 'Kod działa na jednym urządzeniu naraz. Możesz go przenieść najwyżej ' + PRZENOSINY + ' razy.';
    const reg = await fetch(STRONA + 'regulamin.html').then(x => x.ok ? x.arrayBuffer() : null).catch(() => null);
    const m = await fetch('https://api.brevo.com/v3/smtp/email', {method: 'POST', headers: {'api-key': env.BREVO_KLUCZ, 'Content-Type': 'application/json', Accept: 'application/json'}, body: JSON.stringify({
      sender: {name: 'Sztos', email: env.MAIL_OD}, to: [{email: z.email}], subject: 'Twój kod do Sztosa: ' + z.kod,
      textContent: `Twój kod: ${z.kod}\nOtwórz aplikację: ${link}\n\n${w.map(x => x.join(': ')).join('\n')}\n\n${urz}\n\n${zg}\n\n${st}`,
      htmlContent: `<div style="font:16px/1.5 Arial,sans-serif;max-width:480px;margin:auto;color:#1a1d29"><h1 style="font-size:22px">Twój kod do Sztosa</h1><p style="font-size:34px;font-weight:bold;letter-spacing:4px;margin:16px 0">${z.kod}</p><p><a href="${link}" style="display:inline-block;background:#7c3aed;color:#fff;padding:14px 24px;border-radius:12px;text-decoration:none;font-weight:bold">Otwórz aplikację</a></p><p>${w.map(x => x[0] + ': <b>' + esc(x[1]) + '</b>').join('<br>')}</p><p>${urz}</p><p style="font-size:13px;color:#555">${zg}</p><p style="font-size:13px;color:#555">${st}</p></div>`,
      ...(reg && {attachment: [{name: 'regulamin.html', content: btoa(Array.from(new Uint8Array(reg), c => String.fromCharCode(c)).join(''))}]})})});
    ok = m.ok;
    if (!ok) console.log('E-mail nie wyszedł', m.status, (await m.text()).slice(0, 200));
  } catch (e) { console.log('E-mail nie wyszedł', String(e).slice(0, 200)); }
  await env.DB.prepare('UPDATE zam SET mail=? WHERE id=?').bind(ok ? 'tak' : 'blad', z.id).run();
}

// Powiadomienie to tylko sygnał: o wpłacie decyduje odpowiedź z Tpay, więc podrobione powiadomienie nic nie da
async function powiadomienie(req, env, ctx) {
  const f = new URLSearchParams(await req.text()), id = f.get('tr_crc') || '', z = /^[0-9a-f]{16}$/.test(id) && await env.DB.prepare('SELECT * FROM zam WHERE id=?').bind(id).first();
  if (!z) return new Response('FALSE', {status: 404});
  const n = z.stan === 'oplacone' && f.get('tr_status') === 'TRUE' ? z : await sprawdz(env, z);
  ctx.waitUntil(wyslijKod(env, n));
  return new Response(n.stan === 'czeka' && f.get('tr_status') === 'TRUE' ? 'FALSE' : 'TRUE');
}

async function stan(req, env, ctx) {
  const [id, token] = String((await req.json().catch(() => ({})))?.z || '').split('.');
  let z = id && token && await env.DB.prepare('SELECT * FROM zam WHERE id=?').bind(id).first();
  if (!z || !await rowne(await sha(token), z.token)) return blad('brak', 'Nie ma takiego zamówienia.', 404);
  if (z.stan === 'czeka') { // najwyżej jedno pytanie do Tpay na 4 sekundy
    const t = Date.now(), r = await env.DB.prepare('UPDATE zam SET spr=? WHERE id=? AND spr<?').bind(t, id, t - 4e3).run();
    if (r.meta.changes) z = await sprawdz(env, z);
  }
  ctx.waitUntil(wyslijKod(env, z));
  return json(z.stan === 'oplacone' ? {stan: 'oplacone', kod: z.kod, email: z.email} : {stan: z.stan});
}

async function otworz(req, env) {
  const b = await req.json().catch(() => ({})), kod = String(b?.kod || ''), urz = String(b?.urz || '');
  if (!/^\d{8}$/.test(kod) || !/^[0-9a-f]{32}$/.test(urz)) return blad('kod', 'Zły kod, spróbuj jeszcze raz.', 404);
  if (!await limit(env, req, 'k', 10, false)) return blad('limit', 'Za dużo złych kodów. Spróbuj za godzinę.', 429);
  const z = await env.DB.prepare("SELECT * FROM zam WHERE kod=? AND stan='oplacone'").bind(kod).first();
  if (!z) { await limit(env, req, 'k', 10); return blad('kod', 'Zły kod, spróbuj jeszcze raz.', 404); }
  const u = await sha(urz);
  if (z.urz !== u) {
    if (z.urz && z.zmiany >= PRZENOSINY) return blad('inne', 'Ten kod działa już na innym urządzeniu. Napisz do nas, jeśli to pomyłka.', 403, {zostalo: 0});
    if (z.urz && b.przenies !== true) return blad('inne', 'Ten kod działa już na innym urządzeniu.', 403, {zostalo: PRZENOSINY - z.zmiany});
    const r = await env.DB.prepare('UPDATE zam SET urz=?, zmiany=zmiany+? WHERE id=? AND urz IS ?').bind(u, z.urz ? 1 : 0, z.id, z.urz).run();
    if (!r.meta.changes) return blad('inne', 'Ten kod właśnie otwarto na innym urządzeniu.', 403, {zostalo: PRZENOSINY - z.zmiany});
  }
  const d = await wczytaj(env.DB);
  if (!d) return blad('dane', 'Aplikacja jeszcze się przygotowuje. Spróbuj później.', 503);
  return new Response(zloz(d.szablon, d.m, [z.od, z.do]), {headers: {'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store'}});
}

// Obsługa przez właściciela (serwer.py, klucz ADMIN)
async function admin(req, env, co) {
  if (!env.ADMIN || env.ADMIN.length < 32 || !await rowne(req.headers.get('Authorization') || '', 'Bearer ' + env.ADMIN)) return blad('klucz', 'Zły klucz.', 401);
  const b = await req.json(), db = env.DB;
  if (co === 'dane') { await db.prepare('INSERT OR REPLACE INTO dane (wersja,nr,tresc) VALUES (?,?,?)').bind(b.wersja, b.nr, b.tresc).run(); return json({ok: 1}); }
  if (co === 'wersja') {
    const r = await db.prepare('SELECT COUNT(*) n FROM dane WHERE wersja=?').bind(b.wersja).first();
    if (r.n !== b.ile) return blad('dane', 'Wersja niekompletna.', 409);
    await db.batch([db.prepare("INSERT OR REPLACE INTO ust (k,v) VALUES ('wersja',?)").bind(b.wersja), db.prepare('DELETE FROM dane WHERE wersja<>?').bind(b.wersja)]);
    return json({ok: 1});
  }
  if (co === 'kod') { // kod nadany ręcznie, bez płatności
    if (!(b.dni >= 1 && b.dni <= 30) || !(b.start === 'od razu' || /^\d{4}-\d\d-\d\d$/.test(b.start))) return blad('kod', 'Złe dane.');
    const teraz = Date.now(), kw = okno(b, teraz), id = los(8), kod = losKod();
    await db.prepare("INSERT INTO zam (id,token,utw,dni,start,kwota,stan,opl,kod,od,do) VALUES (?,?,?,?,?,0,'oplacone',?,?,?,?)").bind(id, los(32), teraz, b.dni, b.start, teraz, kod, kw[0], kw[1]).run();
    return json({kod, mecze: dniTekst(kw)});
  }
  if (co === 'lista') return json((await db.prepare('SELECT id,utw,dni,start,kwota,email,stan,kod,od,do,mail,zmiany,urz IS NOT NULL AS uzyty FROM zam ORDER BY utw DESC LIMIT 200').all()).results);
  if (co === 'odblokuj') return json({zmienione: (await db.prepare('UPDATE zam SET urz=NULL, zmiany=0 WHERE kod=?').bind(b.kod).run()).meta.changes});
  if (co === 'wylacz') return json({zmienione: (await db.prepare("UPDATE zam SET stan='wylaczone' WHERE kod=?").bind(b.kod).run()).meta.changes});
  return blad('brak', 'Nie ma takiej strony.', 404);
}

let gotowe = false;
export default {
  async fetch(req, env, ctx) {
    const s = new URL(req.url).pathname, cors = req.headers.get('Origin') === ORIGIN;
    let r;
    try {
      if (req.method === 'OPTIONS') r = new Response(null, {status: 204, headers: {'Access-Control-Allow-Methods': 'POST', 'Access-Control-Allow-Headers': 'Content-Type', 'Access-Control-Max-Age': '86400'}});
      else if (req.method !== 'POST') r = s === '/' ? new Response('Sztos: serwer działa.') : blad('brak', 'Nie ma takiej strony.', 404);
      else {
        if (!gotowe) { await env.DB.batch(TABELE.map(t => env.DB.prepare(t))); gotowe = true; }
        if (s === '/tpay') r = await powiadomienie(req, env, ctx);
        else if (s.startsWith('/admin/')) r = await admin(req, env, s.slice(7));
        else if (!cors) r = blad('skad', 'Niedozwolona strona.', 403);
        else if (s === '/zamow') r = await zamow(req, env);
        else if (s === '/stan') r = await stan(req, env, ctx);
        else if (s === '/kod') r = await otworz(req, env);
        else r = blad('brak', 'Nie ma takiej strony.', 404);
      }
    } catch (e) { console.log('Błąd', s, String(e?.message || e).slice(0, 400)); r = s === '/tpay' ? new Response('FALSE', {status: 500}) : blad('serwer', 'Coś nie zadziałało. Spróbuj za chwilę.', 502); }
    r.headers.set('Vary', 'Origin');
    r.headers.set('X-Content-Type-Options', 'nosniff');
    if (cors) r.headers.set('Access-Control-Allow-Origin', ORIGIN);
    return r;
  }
};
