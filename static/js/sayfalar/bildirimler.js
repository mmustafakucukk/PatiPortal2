// =============================================================================
// sayfalar/bildirimler.js – Bildirim listesi
//   GET /api/notifications?sayfa=&limit=      PUT /api/notifications/<id>/okundu
//   PUT /api/notifications/hepsi-okundu
// Bildirime tıklayınca okundu işaretlenir ve ilgili sayfaya gidilir.
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiGet, apiPut } from '../api.js';
import { girisGerekli } from '../auth.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir, okunmamisSayilariniYenile } from '../layout.js';
import { yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, toast, sunucuZamaniYerel, butonBekle } from '../ui.js';

const LIMIT = 20;
const liste = document.getElementById('bildirim-listesi');
const ozet = document.getElementById('ozet');
const hepsiDugmesi = document.getElementById('hepsi-okundu');
const dahaDugmesi = document.getElementById('daha-fazla');

let sayfa = 1;
let ogeler = [];
let okunmamis = 0;

ustMenuyuYerlestir();
altBilgiyiYerlestir();
baslat();

async function baslat() {
  const kullanici = await girisGerekli().catch(() => null);
  if (!kullanici) return;
  hepsiDugmesi.addEventListener('click', () => butonBekle(hepsiDugmesi, async () => {
    try {
      await apiPut('/api/notifications/hepsi-okundu');
      ogeler = ogeler.map((b) => ({ ...b, okundu: true }));
      okunmamis = 0;
      ciz();
      okunmamisSayilariniYenile();
    } catch (hata) {
      toast(hataMetni(hata), 'hata');
    }
  }));
  dahaDugmesi.addEventListener('click', () => { sayfa += 1; yukle(); });
  yukle();
}

async function yukle() {
  if (sayfa === 1) yukleniyorGoster(liste, 4, 'metin');
  try {
    const veri = await apiGet('/api/notifications', { sayfa, limit: LIMIT });
    ogeler = sayfa === 1 ? (veri.kayitlar || []) : [...ogeler, ...(veri.kayitlar || [])];
    okunmamis = veri.okunmamis_sayisi || 0;
    const s = veri.sayfalama || {};
    dahaDugmesi.hidden = !(s.sayfa < s.sayfa_sayisi);
    ciz();
  } catch (hata) {
    hataGoster(liste, hataMetni(hata), yukle);
    ozet.textContent = 'Bildirimler yüklenemedi';
  }
}

/** Bildirimin gideceği sayfa (hedef türüne göre). */
function hedefAdresi(b) {
  switch (b.hedef_tur) {
    case 'hayvan': return b.hedef_id ? `/hayvan.html?id=${encodeURIComponent(b.hedef_id)}` : null;
    case 'konusma': return b.hedef_id ? `/mesajlar.html?id=${encodeURIComponent(b.hedef_id)}` : '/mesajlar.html';
    case 'basvuru': return b.tur === 'yeni_basvuru' ? '/hesabim.html#gelen' : '/hesabim.html#basvurular';
    case 'sahiplendirme': return '/hesabim.html#sahiplendiklerim';
    default: return null;
  }
}

function ciz() {
  ozet.textContent = okunmamis > 0 ? `${okunmamis} okunmamış bildirim` : (ogeler.length ? 'Hepsi okundu' : '');
  hepsiDugmesi.hidden = okunmamis === 0;
  if (!ogeler.length) {
    bosDurumGoster(liste, { baslik: 'Henüz bildirimin yok', aciklama: 'Başvuru, mesaj ve sahiplendirme gelişmeleri burada görünür.', ikon: 'zil' });
    return;
  }
  icerikDegistir(liste, el('ul', { class: 'bildirim-listesi' }, ogeler.map((b) => el('li', {}, [
    el('button', {
      class: ['bildirim-oge', !b.okundu && 'okunmamis'], type: 'button',
      onClick: () => ac(b)
    }, [
      el('strong', { text: b.baslik }),
      b.metin && el('span', { text: b.metin }),
      el('small', { text: sunucuZamaniYerel(b.tarih) })
    ])
  ]))));
}

async function ac(b) {
  if (!b.okundu) {
    try {
      await apiPut(`/api/notifications/${b.id}/okundu`);
    } catch {
      // Okundu işareti başarısız olsa da sayfaya gidilir
    }
  }
  const adres = hedefAdresi(b);
  if (adres) window.location.href = adres;
  else {
    b.okundu = true;
    okunmamis = Math.max(0, okunmamis - 1);
    ciz();
    okunmamisSayilariniYenile();
  }
}
