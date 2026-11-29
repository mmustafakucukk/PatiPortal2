// =============================================================================
// sayfalar/yonetim-ozet.js – Yönetim özeti (GET /api/stats)
// İlan, kullanıcı, başvuru ve moderasyon sayıları.
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiGet } from '../api.js';
import { yonetimSayfasi } from '../yonetim.js';
import { hataGoster, hataMetni, sayiFormatla } from '../ui.js';

baslat();

async function baslat() {
  const kullanici = await yonetimSayfasi('ozet');
  if (!kullanici) return;
  sayaclariYukle();
  if (kullanici.rol === 'admin') sonIslemler();
  else document.getElementById('son-islemler').closest('section').hidden = true;
}

function iskelet(kap, adet) {
  icerikDegistir(kap, Array.from({ length: adet }, () => el('div', { class: 'sayac', 'aria-hidden': 'true' }, [
    el('span', { class: 'iskelet', style: { width: '56px', height: '34px' } }),
    el('span', { class: 'iskelet iskelet-metin' })
  ])));
}

function sayac({ deger, etiket, alt = '', href = null, sinif = '' }) {
  return el(href ? 'a' : 'div', { class: ['sayac', sinif], href }, [
    el('span', { class: 'sayac-deger', text: sayiFormatla(deger ?? 0) }),
    el('span', { class: 'sayac-etiket', text: etiket }),
    alt && el('span', { class: 'sayac-etiket metin-kucuk', style: { marginTop: '2px', fontSize: '13px' }, text: alt })
  ]);
}

async function sayaclariYukle() {
  const ana = document.getElementById('sayaclar');
  const surec = document.getElementById('surec-sayaclari');
  iskelet(ana, 4);
  iskelet(surec, 4);
  try {
    const ist = await apiGet('/api/stats');
    icerikDegistir(ana, [
      sayac({ deger: ist.toplam_ilan, etiket: 'İlan', alt: `${sayiFormatla(ist.yayindaki_ilan)} yayında · ${sayiFormatla(ist.rezerve_ilan)} rezerve` }),
      sayac({ deger: ist.toplam_kullanici, etiket: 'Kullanıcı', href: '/yonetim/kullanicilar.html', alt: `${sayiFormatla(ist.askidaki_kullanici)} askıda` }),
      sayac({ deger: ist.sahiplendirilen_hayvan, etiket: 'Yuvasını bulan hayvan', sinif: 'sayac-basari' }),
      sayac({ deger: ist.aylik_sahiplendirme, etiket: 'Bu ay sahiplendirme', sinif: 'sayac-basari', alt: `${sayiFormatla(ist.aylik_basvuru)} başvuru bu ay` })
    ]);
    icerikDegistir(surec, [
      sayac({ deger: ist.onay_bekleyen_ilan, etiket: 'Onay bekleyen ilan', sinif: ist.onay_bekleyen_ilan ? 'sayac-uyari' : '' }),
      sayac({ deger: ist.bekleyen_basvuru, etiket: 'Bekleyen başvuru', sinif: 'sayac-bilgi' }),
      sayac({ deger: ist.onay_bekleyen_teslim, etiket: 'Teslim onayı bekleyen', sinif: 'sayac-bilgi' }),
      sayac({ deger: ist.acik_sikayet, etiket: 'Açık şikayet', sinif: ist.acik_sikayet ? 'sayac-acil' : '' })
    ]);
  } catch (hata) {
    hataGoster(ana, hataMetni(hata), sayaclariYukle);
    ana.firstElementChild.style.gridColumn = '1 / -1';
    icerikDegistir(surec, []);
  }
}

async function sonIslemler() {
  const kap = document.getElementById('son-islemler');
  try {
    const veri = await apiGet('/api/audit-logs', { limit: 8 });
    const kayitlar = veri?.kayitlar || [];
    if (!kayitlar.length) {
      icerikDegistir(kap, el('p', { class: 'metin-ikincil', text: 'Henüz işlem kaydı yok.' }));
      return;
    }
    icerikDegistir(kap, el('ul', { class: 'liste-yalin' }, kayitlar.map((k) => el('li', { style: { padding: '6px 0' } }, [
      el('strong', { text: k.islem_turu }),
      ` · ${k.kullanici?.ad_soyad || 'Sistem'}`,
      k.hedef_tablo ? ` · ${k.hedef_tablo}${k.hedef_id ? ` #${k.hedef_id}` : ''}` : ''
    ]))));
  } catch (hata) {
    hataGoster(kap, hataMetni(hata), sonIslemler);
  }
}
