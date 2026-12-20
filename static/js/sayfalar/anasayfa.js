// =============================================================================
// sayfalar/anasayfa.js – Anasayfa: sayaçlar, acil yuva arayanlar, en yeni ilanlar, yuvasını bulanlar
//   GET /api/stats/public              → yayindaki_ilan, sahiplendirilen_hayvan, aktif_kullanici, acil_ilan
//   GET /api/animals                   → yayındaki ilanlar
//   GET /api/animals/yuvasini-bulanlar → sahiplendirilmiş hayvanlar (en son yuvasına kavuşan önce)
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiGet, sayfaliYanit } from '../api.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { yayindakiIlanParametresi } from '../auth.js';
import { yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, sayiFormatla } from '../ui.js';
import { hayvanKarti, yuvaKarti } from '../kartlar.js';

const SAYACLAR = [
  { anahtar: 'yayindaki_ilan', etiket: 'Yuva arayan hayvan' },
  { anahtar: 'sahiplendirilen_hayvan', etiket: 'Yuvasını buldu' },
  { anahtar: 'aktif_kullanici', etiket: 'Hayvansever' },
  { anahtar: 'acil_ilan', etiket: 'Acil yuva arayan', sinif: 'sayac-acil' }
];

ustMenuyuYerlestir();
altBilgiyiYerlestir();
sayaclariYukle();
hayvanlariYukle();
acilIlanlariYukle();
yuvasiniBulanlariYukle();

async function sayaclariYukle() {
  const kap = document.getElementById('sayaclar');
  icerikDegistir(kap, SAYACLAR.map(() => el('li', { 'aria-hidden': 'true' }, [
    el('span', { class: 'iskelet', style: { width: '64px', height: '38px' } }),
    el('span', { class: 'iskelet iskelet-metin', style: { width: '80%' } })
  ])));
  try {
    const veri = await apiGet('/api/stats/public');
    icerikDegistir(kap, SAYACLAR.map((s) => el('li', { class: s.sinif }, [
      el('span', { class: 'sayac-deger', text: sayiFormatla(veri[s.anahtar] ?? 0) }),
      el('span', { class: 'sayac-etiket', text: s.etiket })
    ])));
  } catch (hata) {
    icerikDegistir(kap, el('li', { style: { gridColumn: '1 / -1' } }, [
      el('p', { class: 'metin-ikincil', style: { margin: 0 }, text: `Sayılar yüklenemedi: ${hataMetni(hata)}` }),
      el('button', { class: 'baglanti', type: 'button', onClick: sayaclariYukle, text: 'Tekrar dene' })
    ]));
  }
}

async function hayvanlariYukle() {
  const kap = document.getElementById('one-cikanlar');
  yukleniyorGoster(kap, 4);
  try {
    const sayfa = sayfaliYanit(await apiGet('/api/animals', { limit: 8, ...(await yayindakiIlanParametresi()) }));
    document.getElementById('tumunu-gor').textContent = `Tümünü gör (${sayiFormatla(sayfa.toplam)})`;
    if (!sayfa.kayitlar.length) {
      bosDurumGoster(kap, { baslik: 'Şu an yayında ilan yok', aciklama: 'İlk ilanı sen açabilirsin.' }, { metin: 'İlan ver', href: '/ilan-ver.html' });
      kap.firstElementChild.style.gridColumn = '1 / -1';
      return;
    }
    icerikDegistir(kap, sayfa.kayitlar.map((h) => hayvanKarti(h, { favori: true })));
  } catch (hata) {
    hataGoster(kap, hataMetni(hata), hayvanlariYukle);
  }
}

/** Acil ilan yoksa bölüm hiç gösterilmez. */
async function acilIlanlariYukle() {
  const bolum = document.getElementById('acil-bolum');
  const kap = document.getElementById('acil-ilanlar');
  try {
    const sayfa = sayfaliYanit(await apiGet('/api/animals', { acil: 'true', limit: 4, ...(await yayindakiIlanParametresi()) }));
    if (!sayfa.kayitlar.length) return;
    icerikDegistir(kap, sayfa.kayitlar.map((h) => hayvanKarti(h, { favori: true })));
    bolum.hidden = false;
  } catch {
    // Acil bölümü isteğe bağlıdır; hata sayfayı bozmasın
  }
}

/** Sahiplendirilmiş hayvan yoksa bölüm hiç gösterilmez. */
async function yuvasiniBulanlariYukle() {
  const bolum = document.getElementById('yuva-bulan-bolum');
  const kap = document.getElementById('yuva-bulanlar');
  try {
    const veri = await apiGet('/api/animals/yuvasini-bulanlar', { limit: 8 });
    const kayitlar = veri?.kayitlar || [];
    if (!kayitlar.length) return;
    icerikDegistir(kap, kayitlar.map((h) => yuvaKarti(h)));
    document.getElementById('yuva-bulan-sayi').textContent =
      `Bugüne kadar ${sayiFormatla(veri.toplam ?? kayitlar.length)} dostumuz yuvasını buldu`;
    bolum.hidden = false;
  } catch {
    // İsteğe bağlı bölüm; hata sayfayı bozmasın
  }
}
