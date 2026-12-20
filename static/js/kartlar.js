// =============================================================================
// kartlar.js – Birden fazla sayfada kullanılan kart ve liste parçaları
// (ilan kartı, aşı karnesi, sayfalama, ekmek kırıntısı, uyarı kutusu)
// =============================================================================
import { el, ikon } from './dom.js';
import { etiket, etiketRozeti, tarihFormatla, asiDurumu } from './ui.js';
import { favoriDugmesi } from './favori.js';

export const FOTOGRAF_YOK = '/static/img/fotograf-yok.svg';
/** Küçük görseller (≤ 72px) için yazısız yer tutucu. */
export const FOTOGRAF_YOK_KUCUK = '/static/img/fotograf-yok-kucuk.svg';

/** Tür adı: liste/detayda { id, ad }, başka kayıtların içinde düz metin gelir. */
export const turAdi = (h) => (h?.tur && typeof h.tur === 'object' ? h.tur.ad : h?.tur) || '';
/** Kapak fotoğrafı adresi ('kucuk' | 'buyuk'); yoksa null. */
export const kapakUrl = (h, boyut = 'kucuk') => h?.kapak_fotografi?.[`url_${boyut}`] || null;
/** İlanın konumu: "Konya, Selçuklu" */
export const konumMetni = (h) => [h?.sehir, h?.ilce].filter(Boolean).join(', ');

/** Kart başlığı: hayvanın adı yerine türü ve cinsi – "Kedi / British Shorthair" */
export const turBasligi = (h) => [turAdi(h), h?.cins].filter(Boolean).join(' / ') || h?.ad || 'Hayvan';

/** PatiPortal'dan sahiplenilen hayvan için otomatik eklenen bakım deneyimi mi? */
export const sahiplendirmeDeneyimiMi = (d) => String(d?.aciklama || '').startsWith("PatiPortal'dan sahiplendi");

/**
 * Bakım deneyimi satırı: "Kedi · 2 yıl · hâlâ yanında – açıklama"
 * Sahiplendirmeden gelen satırda süre yerine "PatiPortal'dan sahiplendi: Pamuk" yazar.
 */
export function deneyimSatiri(d) {
  if (sahiplendirmeDeneyimiMi(d)) {
    return el('li', { class: 'deneyim-satiri' }, [el('strong', { text: d.tur || 'Hayvan' }), ` · ${d.aciklama}`]);
  }
  return el('li', { class: 'deneyim-satiri' }, [
    el('strong', { text: d.tur || 'Hayvan' }),
    ` · ${d.sure_metni || `${d.sure_ay} ay`}${d.hala_yaninda ? ' · hâlâ yanında' : ''}`,
    d.aciklama && el('span', { class: 'metin-ikincil', text: ` – ${d.aciklama}` })
  ]);
}

/** Hayvanın kısa bilgi satırı: "Kedi · Dişi · 2 yaş · Kısırlaştırılmış" (adSoyle: tür yerine ad) */
export function hayvanBilgiMetni(h, { kisir = true, adIle = false } = {}) {
  return [
    adIle ? h.ad : turAdi(h),
    h.cinsiyet && h.cinsiyet !== 'bilinmiyor' ? etiket('cinsiyet', h.cinsiyet) : null,
    h.yas_metni && h.yas_metni !== 'Bilinmiyor' ? h.yas_metni : null,
    kisir && h.kisirlastirildi ? 'Kısırlaştırılmış' : null
  ].filter(Boolean).join(' · ');
}

/**
 * Aşı rozeti artık ilan kartında ve ilan sayfasında gösterilmez ("aşı bekliyor" gibi ifadeler
 * kaldırıldı); aşı bilgisi ilan sayfasındaki aşı karnesinden görülür. Eski çağrılar bozulmasın diye durur.
 */
export function asiRozeti() {
  return null;
}

/**
 * İlan kartı (bağlantı).
 *   hayvanKarti(h, { konumGoster: false, href: '/ilan-duzenle.html?id=3', favori: true })
 * favori: true ise kartın köşesine kalp düğmesi konur (kart bir sarmalayıcı içinde döner).
 * Yayında olmayan ilanlarda durum rozeti gösterilir; acil ilanlarda "Acil" rozeti.
 */
export function hayvanKarti(h, { konumGoster = true, kisir = true, href = null, favori = false } = {}) {
  const yayinda = !h.durum || h.durum === 'yayinda';
  const foto = kapakUrl(h);
  const kart = el('a', { class: ['hayvan-karti', !yayinda && 'hayvan-karti-soluk'], href: href || `/hayvan.html?id=${encodeURIComponent(h.id)}` }, [
    el('div', { class: 'hayvan-karti-foto' }, [
      el('img', {
        src: foto || FOTOGRAF_YOK,
        alt: foto ? `${h.ad} (${turBasligi(h)}) fotoğrafı` : '',
        loading: 'lazy', decoding: 'async', width: '600', height: '400'
      }),
      !yayinda && etiketRozeti('durum', h.durum),
      yayinda && h.acil && el('span', { class: 'rozet rozet-acil', text: 'Acil yuva aranıyor' })
    ]),
    el('div', { class: 'hayvan-karti-govde' }, [
      el('div', { class: 'hayvan-karti-ust' }, [
        el('h3', { class: 'hayvan-karti-ad', text: turBasligi(h) })
      ]),
      el('span', { class: 'hayvan-karti-bilgi', text: hayvanBilgiMetni(h, { kisir, adIle: true }) || '—' }),
      konumGoster && konumMetni(h) && el('span', { class: 'hayvan-karti-kurum' }, [ikon('konum'), konumMetni(h)])
    ])
  ]);
  if (!favori) return kart;
  return el('div', { class: 'hayvan-karti-kap' }, [kart, favoriDugmesi(h.id, { ad: h.ad })]);
}

const AYLAR = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'];

/** "2026-10-03T…" → "Ekim 2026'da" (bulunma eki yılın okunuşuna göre: 2025'te, 2026'da, 2027'de) */
export function ayYilMetni(iso) {
  const tarih = iso ? new Date(iso) : null;
  if (!tarih || Number.isNaN(tarih.getTime())) return '';
  const yil = tarih.getFullYear();
  const birler = ['', 'de', 'de', 'te', 'te', 'te', 'da', 'de', 'de', 'da'];
  const onlar = ['de', 'da', 'de', 'da', 'ta', 'de', 'ta', 'te', 'de', 'da']; // bin, on, yirmi, otuz…
  const ek = yil % 10 ? birler[yil % 10] : onlar[Math.floor(yil / 10) % 10];
  return `${AYLAR[tarih.getMonth()]} ${yil}'${ek}`;
}

/**
 * "Yuvasını bulanlar" kartı (anasayfa): sahiplendirilmiş hayvan, renkli fotoğraf ve
 * "Yuvasını buldu" rozeti ile. h.yuvaya_kavusma_tarihi varsa "Ekim 2026'da yeni ailesine kavuştu" yazar.
 */
export function yuvaKarti(h) {
  const foto = kapakUrl(h);
  const ayYil = ayYilMetni(h.yuvaya_kavusma_tarihi);
  return el('a', { class: 'hayvan-karti yuva-karti', href: `/hayvan.html?id=${encodeURIComponent(h.id)}` }, [
    el('div', { class: 'hayvan-karti-foto' }, [
      el('img', {
        src: foto || FOTOGRAF_YOK,
        alt: foto ? `${h.ad} (${turBasligi(h)}) fotoğrafı` : '',
        loading: 'lazy', decoding: 'async', width: '600', height: '400'
      }),
      el('span', { class: 'rozet rozet-basari yuva-karti-rozet' }, [ikon('kalp'), 'Yuvasını buldu'])
    ]),
    el('div', { class: 'hayvan-karti-govde' }, [
      el('div', { class: 'hayvan-karti-ust' }, [el('h3', { class: 'hayvan-karti-ad', text: h.ad })]),
      el('span', { class: 'hayvan-karti-bilgi', text: [turAdi(h), h.cins].filter(Boolean).join(' · ') || '—' }),
      el('span', { class: 'hayvan-karti-kurum yuva-karti-tarih' }, [
        ikon('ev'),
        ayYil ? `${ayYil} yeni ailesine kavuştu` : 'Yeni ailesine kavuştu'
      ]),
      konumMetni(h) && el('span', { class: 'hayvan-karti-kurum' }, [ikon('konum'), konumMetni(h)])
    ])
  ]);
}

/**
 * Küçük hayvan özeti (başvuru formu, hesabım kartları):
 *   [foto] Pamuk · Kedi · Dişi · 2 yaşında · Konya, Selçuklu
 */
export function hayvanOzetSatiri(h, { link = true, ek = null } = {}) {
  const ad = link
    ? el('a', { href: `/hayvan.html?id=${encodeURIComponent(h.id)}`, text: h.ad })
    : h.ad;
  return el('div', { class: 'ozet-hayvan' }, [
    el('img', { src: kapakUrl(h) || FOTOGRAF_YOK_KUCUK, alt: '', width: '72', height: '72' }),
    el('div', { class: 'ozet-hayvan-metin' }, [
      el('span', { class: 'ozet-hayvan-ad' }, [ad]),
      el('span', { class: 'ozet-hayvan-alt', text: [hayvanBilgiMetni(h, { kisir: false }) || turAdi(h), konumMetni(h)].filter(Boolean).join(' · ') }),
      ek
    ])
  ]);
}

/**
 * Aşı karnesi tablosu: hayvanın türüne ait aşıların hepsi listelenir (kedi, köpek, kuş ve
 * tavşan için ayrı listeler; bkz. app/ornek_veri.py → ASI_PLANI). Yapılmamış aşılar
 * "—" ile gösterilir; "bekliyor / yapılmadı" gibi uyarı ifadesi kullanılmaz. Hiçbir şey yoksa null.
 *   asiKarnesiTablosu('Pamuk', karne)                       // herkese açık ilan sayfası
 *   asiKarnesiTablosu('Pamuk', karne, { durumGoster: true }) // ilan sahibinin takibi
 *   karne = { asilar: [...], eksik_zorunlu_asilar: [{ id, ad }] }
 */
export function asiKarnesiTablosu(hayvanAdi, karne, { durumGoster = false } = {}) {
  const asilar = [...(karne?.asilar || [])].sort((a, b) => a.uygulama_tarihi.localeCompare(b.uygulama_tarihi) || a.id - b.id);
  const eksikler = karne?.eksik_zorunlu_asilar || [];
  if (!asilar.length && !eksikler.length) return null;

  const belgeHucresi = (a) => el('td', { 'data-etiket': 'Belge' }, [a.belge_url
    ? el('a', { href: a.belge_url, target: '_blank', rel: 'noopener noreferrer' }, ['Belgeyi gör', el('span', { class: 'gizli-erisim', text: ` (${a.asi_turu?.ad || 'aşı'}, yeni sekmede açılır)` })])
    : el('span', { class: 'metin-ikincil', text: 'Sahibin beyanı' })]);

  const satirlar = [
    ...asilar.map((a) => el('tr', {}, [
      el('td', { class: 'tablo-baslik-hucre', 'data-etiket': 'Aşı', text: a.asi_turu?.ad || '' }),
      el('td', { 'data-etiket': 'Yapıldığı tarih', text: tarihFormatla(a.uygulama_tarihi) }),
      el('td', { 'data-etiket': 'Uygulanan yer', text: a.uygulayan_yer || '—' }),
      el('td', { 'data-etiket': 'Sonraki doz', text: a.sonraki_tarih ? tarihFormatla(a.sonraki_tarih) : '—' }),
      durumGoster && el('td', { 'data-etiket': 'Durum' }, [etiketRozeti('asi_durum', a.durum || asiDurumu(a.sonraki_tarih))]),
      belgeHucresi(a)
    ])),
    ...eksikler.map((e) => el('tr', { class: 'soluk' }, [
      el('td', { class: 'tablo-baslik-hucre', 'data-etiket': 'Aşı', text: e.ad }),
      el('td', { 'data-etiket': 'Yapıldığı tarih', text: '—' }),
      el('td', { 'data-etiket': 'Uygulanan yer', text: '—' }),
      el('td', { 'data-etiket': 'Sonraki doz', text: '—' }),
      durumGoster && el('td', { 'data-etiket': 'Durum', text: '—' }),
      el('td', { 'data-etiket': 'Belge', text: '—' })
    ]))
  ];

  return el('div', { class: 'tablo-kap' }, [
    el('table', { class: 'tablo' }, [
      el('caption', { class: 'gizli-erisim', text: `${hayvanAdi} için aşı karnesi` }),
      el('thead', {}, [el('tr', {}, [
        el('th', { scope: 'col', text: 'Aşı' }),
        el('th', { scope: 'col', text: 'Yapıldığı tarih' }),
        el('th', { scope: 'col', text: 'Uygulanan yer' }),
        el('th', { scope: 'col', text: 'Sonraki doz' }),
        durumGoster && el('th', { scope: 'col', text: 'Durum' }),
        el('th', { scope: 'col' }, [el('span', { class: 'gizli-erisim', text: 'Belge' })])
      ])]),
      el('tbody', {}, satirlar)
    ])
  ]);
}

/**
 * Karnedeki yaklaşan veya gecikmiş dozlar (backend durumuna göre).
 *   dikkatGerekenAsilar(karne) → [{ asi_turu, sonraki_tarih, durum, ... }]
 */
export function dikkatGerekenAsilar(karne) {
  return (karne?.asilar || [])
    .filter((a) => a.sonraki_tarih && (a.durum === 'yaklasiyor' || a.durum === 'gecikti'))
    .sort((a, b) => a.sonraki_tarih.localeCompare(b.sonraki_tarih));
}

/** Tam sayfa "bulunamadı / erişilemez" mesajı. */
export function sayfaMesaji({ baslik, aciklama, ikonAdi = 'pati', eylemler = [], tur = '' }) {
  return el('div', { class: ['bos-durum', tur === 'hata' && 'bos-durum-hata'] }, [
    el('span', { class: 'bos-durum-ikon' }, [ikon(ikonAdi)]),
    el('h1', { style: { fontSize: '22px', margin: 0 }, text: baslik }),
    aciklama && el('p', { text: aciklama }),
    eylemler.length > 0 && el('div', { class: 'satir', style: { justifyContent: 'center', marginTop: '8px' } }, eylemler)
  ]);
}

/**
 * Sayfalama: Önceki 1 2 … 8 Sonraki
 *   sayfalama(3, 8, (sayfa) => yukle(sayfa))
 */
export function sayfalama(sayfa, sayfaSayisi, sec, etiketMetni = 'Sayfalar') {
  if (sayfaSayisi <= 1) return null;
  const numaralar = new Set([1, sayfaSayisi, sayfa - 1, sayfa, sayfa + 1]);
  const sirali = [...numaralar].filter((n) => n >= 1 && n <= sayfaSayisi).sort((a, b) => a - b);
  const ogeler = [];
  const dugme = (metin, hedef, ozellikler = {}) => el('button', {
    type: 'button', ...ozellikler,
    on: { click: () => sec(hedef) }
  }, [metin]);

  ogeler.push(el('li', {}, [dugme('Önceki', sayfa - 1, { disabled: sayfa <= 1, 'aria-label': 'Önceki sayfa' })]));
  let onceki = 0;
  for (const n of sirali) {
    if (n - onceki > 1) ogeler.push(el('li', {}, [el('span', { class: 'sayfalama-bosluk', 'aria-hidden': 'true', text: '…' })]));
    ogeler.push(el('li', {}, [dugme(String(n), n, {
      'aria-current': n === sayfa ? 'page' : null,
      'aria-label': `Sayfa ${n}`
    })]));
    onceki = n;
  }
  ogeler.push(el('li', {}, [dugme('Sonraki', sayfa + 1, { disabled: sayfa >= sayfaSayisi, 'aria-label': 'Sonraki sayfa' })]));
  return el('nav', { 'aria-label': etiketMetni }, [el('ul', { class: 'sayfalama' }, ogeler)]);
}

/** Ekmek kırıntısı: ekmekKirintisi([['Anasayfa', '/index.html'], ['Pamuk']]) */
export function ekmekKirintisi(parcalar) {
  return el('nav', { class: 'ekmek', 'aria-label': 'Konum' }, [
    el('ol', {}, parcalar.map(([metin, href], i) => el('li', {}, [
      href && i < parcalar.length - 1
        ? el('a', { href, text: metin })
        : el('span', { 'aria-current': 'page', text: metin })
    ])))
  ]);
}

/** Uyarı kutusu: uyariKutusu('basari', 'onay', 'Başlık', 'Açıklama') */
export function uyariKutusu(tur, ikonAdi, baslik, metin) {
  return el('div', { class: `uyari-kutusu uyari-kutusu-${tur}` }, [
    ikon(ikonAdi),
    el('div', { class: 'uyari-kutusu-metin' }, [baslik && el('strong', { text: baslik }), metin && el('p', { text: metin })])
  ]);
}
