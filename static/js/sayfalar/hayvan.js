// =============================================================================
// sayfalar/hayvan.js – İlan detayı: galeri, bilgiler, ilan sahibi, başvuru
// butonu ve aşı karnesi
// =============================================================================
import { el, ikon, icerikDegistir, sayiParametresi } from '../dom.js';
import { apiGet, apiPost, ApiHatasi } from '../api.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { mevcutKullanici, girisAdresi } from '../auth.js';
import { favoriDugmesi } from '../favori.js';
import { sikayetBaglantisi } from '../sikayet.js';
import {
  hataGoster, bosDurumGoster, hataMetni, toast, etiket, etiketRozeti, ayYil,
  belirtmeHali, tarihFormatla, sayfaMetasiniGuncelle
} from '../ui.js';
import { FOTOGRAF_YOK, FOTOGRAF_YOK_KUCUK, ekmekKirintisi, asiKarnesiTablosu, turAdi, turBasligi, konumMetni } from '../kartlar.js';

const kap = document.getElementById('hayvan-detay');
const hayvanId = sayiParametresi('id');

ustMenuyuYerlestir();
altBilgiyiYerlestir();
yukle();

function iskeletGoster() {
  icerikDegistir(kap, el('div', { 'aria-hidden': 'true' }, [
    el('div', { class: 'iskelet iskelet-metin', style: { width: '200px', marginBottom: '20px' } }),
    el('div', { class: 'detay-duzeni' }, [
      el('div', {}, [el('div', { class: 'iskelet galeri-ana' })]),
      el('div', {}, [
        el('div', { class: 'iskelet iskelet-metin', style: { width: '45%' } }),
        el('div', { class: 'iskelet', style: { height: '48px', width: '50%', margin: '12px 0 16px' } }),
        el('div', { class: 'iskelet iskelet-metin' }),
        el('div', { class: 'iskelet', style: { height: '140px', marginTop: '20px', borderRadius: '18px' } }),
        el('div', { class: 'iskelet', style: { height: '110px', marginTop: '20px', borderRadius: '18px' } })
      ])
    ]),
    el('span', { class: 'gizli-erisim', role: 'status', text: 'Hayvan bilgileri yükleniyor…' })
  ]));
}

function bulunamadi() {
  document.title = 'Hayvan bulunamadı – PatiPortal';
  icerikDegistir(kap, el('div', { style: { paddingBlock: '24px 56px' } }, [
    ekmekKirintisi([['Anasayfa', '/index.html'], ['Hayvanlar', '/hayvanlar.html'], ['Bulunamadı']]),
    el('div', { class: 'bos-durum' }, [
      el('span', { class: 'bos-durum-ikon' }, [ikon('pati')]),
      el('h1', { style: { fontSize: '22px', margin: 0 }, text: 'Bu ilanı bulamadık' }),
      el('p', { text: 'Aradığın ilan kaldırılmış, yayından alınmış ya da bağlantı hatalı olabilir. Yuva arayan diğer dostlarımıza göz atabilirsin.' }),
      el('a', { class: 'btn btn-ana', href: '/hayvanlar.html', text: 'Hayvanlara göz at' })
    ])
  ]));
}

async function yukle() {
  if (!hayvanId) {
    bulunamadi();
    return;
  }
  iskeletGoster();
  let hayvan;
  try {
    hayvan = await apiGet(`/api/animals/${hayvanId}`);
  } catch (hata) {
    if (hata instanceof ApiHatasi && hata.durum === 404) bulunamadi();
    else hataGoster(kap, hataMetni(hata), yukle);
    return;
  }
  sayfaMetasiniGuncelle({
    baslik: `${hayvan.ad} – yuva arıyor – PatiPortal`,
    aciklama: hayvan.karakter_notu || `${hayvan.ad}: ${[hayvan.tur?.ad, hayvan.yas_metni, konumMetni(hayvan)].filter(Boolean).join(', ')}. PatiPortal'da yuva arıyor.`,
    gorsel: hayvan.kapak_fotografi?.url_buyuk
  });
  const kullanici = await mevcutKullanici().catch(() => null);
  ciz(hayvan, kullanici);
  asiKarnesiniYukle(hayvan);
}

// -----------------------------------------------------------------------------
function ciz(h, kullanici) {
  const { ozet, devami } = aciklamayiBol(h.karakter_notu);
  icerikDegistir(kap, [
    ekmekKirintisi([['Anasayfa', '/index.html'], ['Hayvanlar', '/hayvanlar.html'], [h.ad]]),
    el('div', { class: 'detay-duzeni' }, [
      galeri(h),
      el('div', {}, [
        el('div', { class: 'detay-rozetler' }, rozetler(h)),
        el('h1', { class: 'detay-baslik', text: turBasligi(h) }),
        el('p', { class: 'detay-ad', text: `Adı: ${h.ad}` }),
        ozet && el('p', { class: 'detay-ozet', text: ozet }),
        bilgiTablosu(h),
        h.saglik_durumu && [el('h2', { class: 'alt-baslik', text: 'Sağlık notu' }), el('p', { class: 'detay-metin', text: h.saglik_durumu })],
        devami && [el('h2', { class: 'alt-baslik', text: 'Karakteri' }), el('p', { class: 'detay-metin', text: devami })],
        h.sahiplendirme_nedeni && [el('h2', { class: 'alt-baslik', text: 'Neden yuva arıyor?' }), el('p', { class: 'detay-metin', text: h.sahiplendirme_nedeni })],
        h.ev_ortami_notu && [el('h2', { class: 'alt-baslik', text: 'Nasıl bir yuva arıyor?' }), el('p', { class: 'detay-metin', text: h.ev_ortami_notu })],
        sahiplenmeKarti(h, kullanici),
        el('div', { class: 'satir', style: { gap: '16px', flexWrap: 'wrap', margin: '12px 0' } }, [
          favoriDugmesi(h.id, { ad: h.ad, satir: true }),
          !(kullanici && h.sahip?.id === kullanici.id) && sikayetBaglantisi('Bu ilanı bildir', { hedefTur: 'ilan', hedefId: h.id, baslik: `${h.ad} ilanını bildir` })
        ]),
        sahipKarti(h)
      ])
    ]),
    el('section', { class: 'kart asi-karnesi', 'aria-labelledby': 'karne-baslik', id: 'asi-karnesi' }, [
      el('div', { class: 'kart-baslik' }, [
        el('h2', { id: 'karne-baslik', text: 'Aşı karnesi' }),
        el('p', { text: 'Kayıtları ilan sahibi girer; belgesi olanlar "Belgeyi gör" ile doğrulanabilir.' })
      ]),
      el('div', { id: 'karne-icerik' })
    ])
  ]);
}

/** İlk cümle özet olarak, kalanı "Karakteri" bölümünde gösterilir. */
function aciklamayiBol(metin) {
  const temiz = String(metin || '').trim();
  if (!temiz) return { ozet: '', devami: '' };
  const eslesme = /^(.+?[.!?])\s+(.+)$/s.exec(temiz);
  return eslesme ? { ozet: eslesme[1], devami: eslesme[2] } : { ozet: temiz, devami: '' };
}

function rozetler(h) {
  return [
    h.acil && h.durum === 'yayinda' && el('span', { class: 'rozet rozet-buyuk rozet-acil', text: 'Acil yuva aranıyor' }),
    h.kisirlastirildi && el('span', { class: 'rozet rozet-buyuk rozet-bilgi', text: 'Kısırlaştırılmış' }),
    h.durum !== 'yayinda' && etiketRozeti('durum', h.durum, 'rozet-buyuk')
  ];
}

function galeri(h) {
  // Kapak fotoğrafı önce gösterilir
  const sirali = [...(h.fotograflar || [])].sort((a, b) => (b.kapak_mi - a.kapak_mi) || (a.sira - b.sira) || (a.id - b.id));
  const fotograflar = sirali.length ? sirali : [{ id: 0, url_buyuk: null, url_kucuk: null }];
  const anaGorsel = el('img', {
    src: fotograflar[0].url_buyuk || FOTOGRAF_YOK,
    alt: fotograflar[0].url_buyuk ? `${h.ad} – fotoğraf 1` : `${h.ad} için fotoğraf yok`,
    width: '612', height: '440'
  });
  const kucukler = fotograflar.length > 1 && el('ul', { class: 'galeri-kucukler', 'aria-label': 'Fotoğraflar' }, fotograflar.map((f, i) => {
    const dugme = el('button', {
      class: 'galeri-kucuk', type: 'button',
      'aria-label': `${i + 1}. fotoğrafı göster`, 'aria-pressed': i === 0 ? 'true' : 'false'
    }, [el('img', { src: f.url_kucuk, alt: '', loading: 'lazy', width: '144', height: '92' })]);
    dugme.addEventListener('click', () => {
      anaGorsel.src = f.url_buyuk;
      anaGorsel.alt = `${h.ad} – fotoğraf ${i + 1}`;
      kucukler.querySelectorAll('.galeri-kucuk').forEach((d) => d.setAttribute('aria-pressed', d === dugme ? 'true' : 'false'));
    });
    return el('li', {}, [dugme]);
  }));
  return el('div', {}, [el('div', { class: 'galeri-ana' }, [anaGorsel]), kucukler]);
}

function bilgiTablosu(h) {
  const hucre = (baslik, deger) => el('div', {}, [el('dt', { text: baslik }), el('dd', { text: deger })]);
  return el('dl', { class: 'bilgi-tablosu' }, [
    hucre('Adı', h.ad || '—'),
    hucre('Tür / Cins', [turAdi(h), h.cins].filter(Boolean).join(' · ') || '—'),
    hucre('Cinsiyet', etiket('cinsiyet', h.cinsiyet)),
    hucre('Yaş', h.yas_metni || 'Bilinmiyor'),
    hucre('Konum', konumMetni(h) || '—'),
    hucre('Çocuklarla', etiket('uyum', h.uyum_cocuk)),
    hucre('Diğer hayvanlarla', etiket('uyum', h.uyum_diger_hayvan)),
    hucre('İlan tarihi', h.yayin_tarihi ? tarihFormatla(h.yayin_tarihi) : (h.olusturma_tarihi ? ayYil(h.olusturma_tarihi) : '—'))
  ]);
}

function sahiplenmeKarti(h, kullanici) {
  const benimIlanim = !!kullanici && h.sahip?.id === kullanici.id;
  if (benimIlanim) {
    return el('div', { class: 'cta-karti' }, [
      el('div', { class: 'uyari-kutusu uyari-kutusu-bilgi' }, [
        ikon('bilgi'),
        el('div', { class: 'uyari-kutusu-metin' }, [el('strong', { text: 'Bu senin ilanın' }), el('p', { text: `Durum: ${etiket('durum', h.durum)}` })])
      ]),
      el('a', { class: 'btn btn-cerceve btn-blok', href: `/ilan-duzenle.html?id=${encodeURIComponent(h.id)}`, style: { marginTop: '12px' }, text: 'İlanı düzenle' })
    ]);
  }
  if (h.durum === 'yayinda') {
    const hedef = `/basvuru.html?hayvan=${encodeURIComponent(h.id)}`;
    return el('div', { class: 'cta-karti' }, [
      el('a', { class: 'btn btn-ana btn-buyuk btn-blok', href: kullanici ? hedef : girisAdresi(hedef), text: `${belirtmeHali(h.ad)} sahiplenmek istiyorum` }),
      el('p', { text: kullanici ? 'Başvurun ilan sahibine iletilir; onaylarsa site içinden mesajlaşarak buluşabilirsiniz.' : 'Başvuru yapmak için önce giriş yapman gerekir.' }),
      kullanici && mesajDugmesi(h)
    ]);
  }
  const durumlar = {
    sahiplendirildi: ['basari', 'kalp', 'Yuvasını buldu', 'Bu dostumuz yeni ailesiyle birlikte. Desteğin için teşekkürler!'],
    rezerve: ['bilgi', 'bilgi', 'Rezerve edildi', 'Bir başvuru onaylandı; teslim tamamlanana kadar yeni başvuru alınmıyor.']
  };
  const [tur, ikonAdi, baslik, aciklama] = durumlar[h.durum] || ['bilgi', 'bilgi', 'Şu an başvuruya kapalı', 'Bu ilan şu anda yeni başvuru kabul etmiyor.'];
  return el('div', { class: 'cta-karti' }, [
    el('div', { class: `uyari-kutusu uyari-kutusu-${tur}`, role: 'status' }, [
      ikon(ikonAdi),
      el('div', { class: 'uyari-kutusu-metin' }, [el('strong', { text: baslik }), el('p', { text: aciklama })])
    ]),
    el('a', { class: 'btn btn-cerceve btn-blok', href: '/hayvanlar.html', style: { marginTop: '12px' }, text: 'Diğer dostlara göz at' })
  ]);
}

/** Başvurmadan önce ilan sahibine soru sormak için konuşma açar. */
function mesajDugmesi(h) {
  const dugme = el('button', { class: 'btn btn-cerceve btn-blok', type: 'button', style: { marginTop: '8px' } }, [ikon('mesaj'), 'İlan sahibine mesaj gönder']);
  dugme.addEventListener('click', async () => {
    dugme.disabled = true;
    try {
      const konusma = await apiPost('/api/conversations', { animal_id: h.id });
      window.location.href = `/mesajlar.html?id=${konusma.id}`;
    } catch (hata) {
      dugme.disabled = false;
      toast(hata instanceof ApiHatasi && hata.durum === 403 ? 'Mesaj göndermek için e-postanı doğrulamalısın.' : hataMetni(hata), 'hata', 6000);
    }
  });
  return dugme;
}

/** İlan sahibinin herkese açık özeti: telefon ve e-posta asla gösterilmez. */
function sahipKarti(h) {
  const k = h.sahip;
  if (!k) return null;
  // Değerlendirmesi olmayan kullanıcıda puan satırı hiç gösterilmez (0 yıldız yok)
  const puan = k.puan_sayisi > 0 ? `★ ${Number(k.puan_ortalamasi).toFixed(1)} / 5 (${k.puan_sayisi} değerlendirme)` : null;
  return el('section', { class: 'kurum-karti detay-kurum', 'aria-labelledby': 'sahip-baslik' }, [
    el('div', { class: 'kurum-karti-ust' }, [
      el('img', { class: 'kurum-karti-logo', src: k.profil_foto_url || FOTOGRAF_YOK_KUCUK, alt: '', width: '56', height: '56' }),
      el('div', {}, [
        el('p', { class: 'metin-ikincil metin-kucuk', style: { margin: 0 }, text: 'İlan sahibi' }),
        el('h2', { class: 'kurum-karti-ad', id: 'sahip-baslik' }, [el('a', { href: `/profil.html?id=${encodeURIComponent(k.id)}`, text: k.ad })]),
        k.eposta_dogrulandi && el('span', { class: 'rozet rozet-basari', text: 'E-postası doğrulanmış' })
      ])
    ]),
    el('ul', { class: 'kurum-karti-bilgi' }, [
      konumMetni(h) && el('li', {}, [ikon('konum'), konumMetni(h)]),
      puan && el('li', {}, [ikon('kalp'), puan])
    ])
  ]);
}

// -----------------------------------------------------------------------------
// Aşı karnesi
// -----------------------------------------------------------------------------
async function asiKarnesiniYukle(h) {
  const icerik = document.getElementById('karne-icerik');
  icerikDegistir(icerik, [
    el('div', { class: 'iskelet iskelet-metin' }), el('div', { class: 'iskelet iskelet-metin' }), el('div', { class: 'iskelet iskelet-metin iskelet-metin-kisa' }),
    el('span', { class: 'gizli-erisim', role: 'status', text: 'Aşı karnesi yükleniyor…' })
  ]);
  try {
    const karne = await apiGet(`/api/animals/${h.id}/vaccinations`);
    asiTablosu(icerik, h, karne);
  } catch (hata) {
    hataGoster(icerik, hataMetni(hata), () => asiKarnesiniYukle(h));
  }
}

function asiTablosu(icerik, h, karne) {
  const tablo = asiKarnesiTablosu(h.ad, karne);
  if (!tablo) {
    bosDurumGoster(icerik, { baslik: 'Henüz aşı kaydı yok', aciklama: `${h.ad} için girilmiş aşı kaydı bulunmuyor.`, ikon: 'asi' });
    return;
  }
  icerikDegistir(icerik, tablo);
}
