// =============================================================================
// sayfalar/ilanlarim.js – Kullanıcının kendi ilanları (tüm durumlar)
//   GET /api/animals/benim?durum=&sayfa=&limit=
//   GET /api/applications/gelen?durum=beklemede   → ilan başına bekleyen başvuru sayısı
//   GET /api/vaccinations/gecikmis · /yaklasan    → aşı takibi
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiGet, sayfaliYanit } from '../api.js';
import { girisGerekli } from '../auth.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, sayiFormatla, tarihFormatla, gunFarki, bugunIso } from '../ui.js';
import { hayvanKarti, sayfalama } from '../kartlar.js';

const SAYFA_BOYUTU = 12;
const DURUMLAR = ['yayinda', 'onay_bekliyor', 'taslak', 'rezerve', 'sahiplendirildi', 'reddedildi', 'kapatildi'];

const liste = document.getElementById('ilan-listesi');
const sayfalamaKabi = document.getElementById('sayfalama');
const ozet = document.getElementById('ozet');
const filtre = document.getElementById('durum-filtre');

const p = new URLSearchParams(window.location.search);
// Varsayılan "aktif": yuvasını bulan ilanlar gizlenir; "Tüm durumlar" ile geri gelir
let durum = DURUMLAR.includes(p.get('durum')) ? p.get('durum') : (p.get('durum') === 'hepsi' ? '' : 'aktif');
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
  asiTakibi();
}

function urlyeYaz(yeniGecmis = false) {
  const q = new URLSearchParams();
  if (durum === '') q.set('durum', 'hepsi');
  else if (durum !== 'aktif') q.set('durum', durum);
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
    const sonuc = sayfaliYanit(await apiGet('/api/animals/benim', durum === 'aktif'
      ? { aktif: 1, sayfa, limit: SAYFA_BOYUTU }
      : { durum, sayfa, limit: SAYFA_BOYUTU }));
    if (no !== istekNo) return;
    sayfa = sonuc.sayfa;
    ozet.textContent = sonuc.toplam ? `${sayiFormatla(sonuc.toplam)} ilan` : (durum === 'aktif' ? 'Aktif ilanın yok' : 'Henüz ilanın yok');

    if (!sonuc.kayitlar.length) {
      bosDurumGoster(liste, durum === 'aktif'
        ? { baslik: 'Aktif ilanın yok', aciklama: 'Yuvasını bulan ilanlarını "Tüm durumlar" seçeneğiyle görebilirsin.' }
        : durum
        ? { baslik: 'Bu durumda ilanın yok', aciklama: 'Başka bir durum seçebilir ya da tüm ilanlarına bakabilirsin.' }
        : { baslik: 'Henüz ilan açmadın', aciklama: 'Yuva arayan bir dostun varsa birkaç dakikada ilan açabilirsin.' },
      durum ? null : { metin: 'İlan ver', href: '/ilan-ver.html' });
      liste.firstElementChild.style.gridColumn = '1 / -1';
      return;
    }
    // Her kart düzenleme sayfasına gider; yayındaki ilanın herkese açık sayfasına da bağlantı verilir
    const bekleyenler = await bekleyenBasvuruSayilari();
    if (no !== istekNo) return;
    icerikDegistir(liste, sonuc.kayitlar.map((h) => el('div', { class: ['yigin', h.durum === 'sahiplendirildi' && 'ilan-sahiplendirildi'], style: { gap: '8px' } }, [
      hayvanKarti(h, { href: `/ilan-duzenle.html?id=${encodeURIComponent(h.id)}` }),
      bekleyenler[h.id] > 0 && el('a', { class: 'rozet rozet-uyari', href: '/hesabim.html#gelen', style: { alignSelf: 'flex-start' }, text: `${bekleyenler[h.id]} bekleyen başvuru` }),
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

/** İlan kimliği → bekleyen başvuru sayısı (alınamazsa boş: sayılar isteğe bağlıdır). */
async function bekleyenBasvuruSayilari() {
  try {
    const veri = await apiGet('/api/applications/gelen', { durum: 'beklemede' });
    const kayitlar = Array.isArray(veri) ? veri : (veri?.kayitlar || []);
    const sayilar = {};
    for (const b of kayitlar) sayilar[b.hayvan?.id] = (sayilar[b.hayvan?.id] || 0) + 1;
    return sayilar;
  } catch {
    return {};
  }
}

/** Geciken ve 14 gün içinde dozu gelen aşılar; yoksa bölüm gösterilmez. */
async function asiTakibi() {
  const kutu = document.getElementById('asi-takip');
  const ul = document.getElementById('asi-takip-listesi');
  try {
    const [gecikmis, yaklasan] = await Promise.all([
      apiGet('/api/vaccinations/gecikmis'),
      apiGet('/api/vaccinations/yaklasan', { gun: 14 })
    ]);
    const satirlar = [
      ...(Array.isArray(gecikmis) ? gecikmis : []).map((a) => ({ a, gecikti: true })),
      ...(Array.isArray(yaklasan) ? yaklasan : []).map((a) => ({ a, gecikti: false }))
    ];
    if (!satirlar.length) return;
    icerikDegistir(ul, satirlar.map(({ a, gecikti }) => {
      const fark = gunFarki(bugunIso(), a.sonraki_tarih);
      const zaman = fark === null ? '' : (gecikti ? `${Math.abs(fark)} gün gecikti` : (fark === 0 ? 'bugün' : `${fark} gün sonra`));
      return el('li', { class: 'satir', style: { justifyContent: 'space-between', gap: '8px', padding: '6px 0', alignItems: 'center', flexWrap: 'wrap' } }, [
        el('span', {}, [
          el('strong', { text: a.hayvan?.ad || 'Hayvan' }), ` – ${a.asi_turu?.ad || 'Aşı'} · ${tarihFormatla(a.sonraki_tarih)}`,
          ' ', el('span', { class: ['rozet', gecikti ? 'rozet-acil' : 'rozet-uyari'], text: zaman })
        ]),
        el('a', { class: 'baglanti', href: `/ilan-duzenle.html?id=${encodeURIComponent(a.hayvan?.id)}#asi-bolumu`, text: 'Aşı ekle' })
      ]);
    }));
    kutu.hidden = false;
  } catch {
    // Aşı takibi isteğe bağlıdır; hata sayfayı bozmasın
  }
}
