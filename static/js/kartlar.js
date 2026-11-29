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

/** Hayvanın kısa bilgi satırı: "Kedi · Dişi · 2 yaş · Kısırlaştırılmış" */
export function hayvanBilgiMetni(h, { kisir = true } = {}) {
  return [
    turAdi(h),
    h.cinsiyet && h.cinsiyet !== 'bilinmiyor' ? etiket('cinsiyet', h.cinsiyet) : null,
    h.yas_metni && h.yas_metni !== 'Bilinmiyor' ? h.yas_metni : null,
    kisir && h.kisirlastirildi ? 'Kısırlaştırılmış' : null
  ].filter(Boolean).join(' · ');
}

/** Aşı durumu rozeti: karnedeki kayıtlara göre (asilari_tam) ya da sahibin beyanına göre. */
export function asiRozeti(h, ekSinif = '') {
  if (h.asilari_tam === true) return el('span', { class: ['rozet', 'rozet-basari', ekSinif], text: 'Aşıları tam' });
  if (h.asilari_tam === false) return el('span', { class: ['rozet', 'rozet-uyari', ekSinif], text: 'Aşı bekliyor' });
  if (h.asi_beyani === 'tam') return el('span', { class: ['rozet', 'rozet-bilgi', ekSinif], text: 'Aşıları tam (beyan)' });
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
        alt: foto ? `${h.ad} fotoğrafı` : '',
        loading: 'lazy', decoding: 'async', width: '600', height: '400'
      }),
      !yayinda && etiketRozeti('durum', h.durum),
      yayinda && h.acil && el('span', { class: 'rozet rozet-acil', text: 'Acil yuva aranıyor' })
    ]),
    el('div', { class: 'hayvan-karti-govde' }, [
      el('div', { class: 'hayvan-karti-ust' }, [
        el('h3', { class: 'hayvan-karti-ad', text: h.ad }),
        asiRozeti(h)
      ]),
      el('span', { class: 'hayvan-karti-bilgi', text: hayvanBilgiMetni(h, { kisir }) || '—' }),
      konumGoster && konumMetni(h) && el('span', { class: 'hayvan-karti-kurum' }, [ikon('konum'), konumMetni(h)])
    ])
  ]);
  if (!favori) return kart;
  return el('div', { class: 'hayvan-karti-kap' }, [kart, favoriDugmesi(h.id, { ad: h.ad })]);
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
 * Aşı karnesi tablosu. Kayıt yoksa null döner.
 *   asiKarnesiTablosu('Pamuk', karne)   // karne: GET /api/animals/<id>/vaccinations yanıtı
 *   karne = { asilar: [...], eksik_zorunlu_asilar: [{ id, ad }] }
 */
export function asiKarnesiTablosu(hayvanAdi, karne) {
  const asilar = [...(karne?.asilar || [])].sort((a, b) => a.uygulama_tarihi.localeCompare(b.uygulama_tarihi) || a.id - b.id);
  const eksikler = karne?.eksik_zorunlu_asilar || [];
  if (!asilar.length && !eksikler.length) return null;

  const satirlar = [
    ...asilar.map((a) => el('tr', {}, [
      el('td', { class: 'tablo-baslik-hucre', 'data-etiket': 'Aşı', text: a.asi_turu?.ad || '' }),
      el('td', { 'data-etiket': 'Yapıldığı tarih', text: tarihFormatla(a.uygulama_tarihi) }),
      el('td', { 'data-etiket': 'Uygulanan yer', text: a.uygulayan_yer || '—' }),
      el('td', { 'data-etiket': 'Sonraki doz', text: a.sonraki_tarih ? tarihFormatla(a.sonraki_tarih) : '—' }),
      el('td', { 'data-etiket': 'Durum' }, [etiketRozeti('asi_durum', a.durum || asiDurumu(a.sonraki_tarih))]),
      el('td', { 'data-etiket': 'Belge' }, [a.belge_url
        ? el('a', { href: a.belge_url, target: '_blank', rel: 'noopener noreferrer' }, ['Belgeyi gör', el('span', { class: 'gizli-erisim', text: ` (${a.asi_turu?.ad || 'aşı'}, yeni sekmede açılır)` })])
        : el('span', { class: 'metin-ikincil', text: 'Sahibin beyanı' })])
    ])),
    ...eksikler.map((e) => el('tr', { class: 'soluk' }, [
      el('td', { class: 'tablo-baslik-hucre', 'data-etiket': 'Aşı', text: e.ad }),
      el('td', { 'data-etiket': 'Yapıldığı tarih', text: '—' }),
      el('td', { 'data-etiket': 'Uygulanan yer', text: '—' }),
      el('td', { 'data-etiket': 'Sonraki doz', text: '—' }),
      el('td', { 'data-etiket': 'Durum' }, [etiketRozeti('asi_durum', 'yapilmadi')]),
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
        el('th', { scope: 'col', text: 'Durum' }),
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
