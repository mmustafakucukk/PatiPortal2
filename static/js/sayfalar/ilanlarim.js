// =============================================================================
// sayfalar/ilanlarim.js – Kullanıcının kendi ilanları (tüm durumlar)
//   GET /api/animals/benim?durum=&sayfa=&limit=
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiGet, sayfaliYanit } from '../api.js';
import { girisGerekli } from '../auth.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, sayiFormatla } from '../ui.js';
import { hayvanKarti, sayfalama } from '../kartlar.js';

const SAYFA_BOYUTU = 12;
const DURUMLAR = ['yayinda', 'onay_bekliyor', 'taslak', 'rezerve', 'sahiplendirildi', 'reddedildi', 'kapatildi'];

const liste = document.getElementById('ilan-listesi');
const sayfalamaKabi = document.getElementById('sayfalama');
const ozet = document.getElementById('ozet');
const filtre = document.getElementById('durum-filtre');

const p = new URLSearchParams(window.location.search);
let durum = DURUMLAR.includes(p.get('durum')) ? p.get('durum') : '';
let sayfa = /^\d{1,6}$/.test(p.get('sayfa') || '') ? Math.max(1, Number(p.get('sayfa'))) : 1;
let istekNo = 0;

ustMenuyuYerlestir();
altBilgiyiYerlestir();
baslat();

async function baslat() {
  const kullanici = await girisGerekli().catch(() => null);
  if (!kullanici) return;
  filtre.value = durum;
  filtre.addEventListener('change', () => {
    durum = filtre.value;
    sayfa = 1;
    urlyeYaz();
    listele();
  });
  window.addEventListener('popstate', () => window.location.reload());
  listele();
}

function urlyeYaz(yeniGecmis = false) {
  const q = new URLSearchParams();
  if (durum) q.set('durum', durum);
  if (sayfa > 1) q.set('sayfa', sayfa);
  const adres = `${window.location.pathname}${q.toString() ? `?${q}` : ''}`;
  if (adres === window.location.pathname + window.location.search) return;
  window.history[yeniGecmis ? 'pushState' : 'replaceState'](null, '', adres);
}

async function listele() {
  const no = ++istekNo;
  yukleniyorGoster(liste, 6);
  icerikDegistir(sayfalamaKabi, []);
  try {
    const sonuc = sayfaliYanit(await apiGet('/api/animals/benim', { durum, sayfa, limit: SAYFA_BOYUTU }));
    if (no !== istekNo) return;
    sayfa = sonuc.sayfa;
    ozet.textContent = sonuc.toplam ? `${sayiFormatla(sonuc.toplam)} ilan` : 'Henüz ilanın yok';

    if (!sonuc.kayitlar.length) {
      bosDurumGoster(liste, durum
        ? { baslik: 'Bu durumda ilanın yok', aciklama: 'Başka bir durum seçebilir ya da tüm ilanlarına bakabilirsin.' }
        : { baslik: 'Henüz ilan açmadın', aciklama: 'Yuva arayan bir dostun varsa birkaç dakikada ilan açabilirsin.' },
      durum ? null : { metin: 'İlan ver', href: '/ilan-ver.html' });
      liste.firstElementChild.style.gridColumn = '1 / -1';
      return;
    }
    // Her kart düzenleme sayfasına gider; yayındaki ilanın herkese açık sayfasına da bağlantı verilir
    icerikDegistir(liste, sonuc.kayitlar.map((h) => el('div', { class: 'yigin', style: { gap: '8px' } }, [
      hayvanKarti(h, { href: `/ilan-duzenle.html?id=${encodeURIComponent(h.id)}` }),
      el('a', { class: 'baglanti', href: `/hayvan.html?id=${encodeURIComponent(h.id)}`, text: 'Herkese açık sayfayı gör' })
    ])));
    icerikDegistir(sayfalamaKabi, sayfalama(sonuc.sayfa, sonuc.sayfa_sayisi, (yeni) => {
      sayfa = yeni;
      urlyeYaz(true);
      listele();
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }));
  } catch (hata) {
    if (no !== istekNo) return;
    ozet.textContent = 'İlanlar yüklenemedi';
    hataGoster(liste, hataMetni(hata), listele);
    liste.firstElementChild.style.gridColumn = '1 / -1';
  }
}
