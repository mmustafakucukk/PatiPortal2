// =============================================================================
// layout.js – Üst menü, alt bilgi, yönetim menüsü
// =============================================================================
import { el, ikon, icerikDegistir } from './dom.js';
import { mevcutKullanici, moderatorMu, cikisYap, girisAdresi } from './auth.js';
import { apiGet } from './api.js';
import { toast } from './ui.js';

// -----------------------------------------------------------------------------
// "İçeriğe geç" bağlantısı (klavye kullanıcıları menüyü atlayabilsin)
// -----------------------------------------------------------------------------
function atlamaBaglantisiEkle() {
  const ana = document.getElementById('icerik');
  if (!ana || document.querySelector('.atla-baglanti')) return;
  if (!ana.hasAttribute('tabindex')) ana.setAttribute('tabindex', '-1');
  const baglanti = el('a', { class: 'atla-baglanti', href: '#icerik', text: 'İçeriğe geç' });
  // Adres çubuğundaki #hash değişmesin: hesabim/favoriler gibi sayfalar sekmeleri hash ile seçer
  baglanti.addEventListener('click', (olay) => {
    olay.preventDefault();
    ana.focus();
    ana.scrollIntoView({ block: 'start' });
  });
  document.body.prepend(baglanti);
}

// -----------------------------------------------------------------------------
// Üst menü
// -----------------------------------------------------------------------------
const GENEL_LINKLER = [
  { anahtar: 'hayvanlar', metin: 'Hayvanlar', href: '/hayvanlar.html' },
  { anahtar: 'ilan-ver', metin: 'İlan ver', href: '/ilan-ver.html' }
];

/** Adres çubuğundaki yola göre üst menüde vurgulanacak bölüm. */
function aktifBolum(yol = window.location.pathname) {
  if (/^\/yonetim\//.test(yol)) return 'yonetim';
  const dosya = yol.split('/').pop();
  const harita = {
    'hayvanlar.html': 'hayvanlar', 'hayvan.html': 'hayvanlar', 'basvuru.html': 'hayvanlar',
    'ilan-ver.html': 'ilan-ver', 'ilan-duzenle.html': 'ilanlarim', 'ilanlarim.html': 'ilanlarim',
    'favoriler.html': 'favoriler', 'profil.html': 'hayvanlar',
    'hesabim.html': 'hesabim', 'iletisim.html': 'iletisim'
  };
  return harita[dosya] || null;
}

function kisaAd(adSoyad) {
  return String(adSoyad || '').trim().split(/\s+/)[0] || 'Hesabım';
}

function linkOlustur(link, aktif, sinif) {
  return el('a', {
    class: sinif,
    href: link.href,
    'aria-current': link.anahtar === aktif ? 'page' : null,
    text: link.metin
  });
}

/**
 * #ust-menu kabına üst menüyü yerleştirir.
 *   ustMenuyuYerlestir()
 */
export async function ustMenuyuYerlestir({ kap = null } = {}) {
  if (!kap) atlamaBaglantisiEkle();
  let hedef = kap || document.getElementById('ust-menu');
  if (!hedef) {
    hedef = el('div', { id: 'ust-menu' });
    document.body.prepend(hedef);
  }
  const aktif = aktifBolum();
  const menuId = `mobil-menu-${Math.random().toString(36).slice(2, 8)}`;

  const masaustuListe = el('ul', { class: 'ust-menu-linkler' });
  const mobilListe = el('ul');
  const eylemler = el('div', { class: 'ust-menu-eylem' });
  const mobilMenu = el('nav', { class: 'ust-menu-mobil', id: menuId, 'aria-label': 'Mobil menü', hidden: true }, [mobilListe]);
  const hamburger = el('button', {
    class: 'btn btn-ikon btn-sade ust-menu-hamburger', type: 'button',
    'aria-label': 'Menüyü aç', 'aria-expanded': 'false', 'aria-controls': menuId
  }, [ikon('menu', 'ikon-buyuk')]);

  const menuyuAyarla = (acik) => {
    mobilMenu.hidden = !acik;
    hamburger.setAttribute('aria-expanded', String(acik));
    hamburger.setAttribute('aria-label', acik ? 'Menüyü kapat' : 'Menüyü aç');
    icerikDegistir(hamburger, ikon(acik ? 'kapat' : 'menu', 'ikon-buyuk'));
  };
  hamburger.addEventListener('click', () => menuyuAyarla(mobilMenu.hidden));
  mobilMenu.addEventListener('click', (olay) => { if (olay.target.closest('a')) menuyuAyarla(false); });
  mobilMenu.addEventListener('keydown', (olay) => {
    if (olay.key === 'Escape') {
      menuyuAyarla(false);
      hamburger.focus();
    }
  });

  const header = el('header', { class: 'ust-menu' }, [
    el('div', { class: 'konteyner ust-menu-ic' }, [
      el('a', { class: 'logo', href: '/index.html', 'aria-label': 'PatiPortal anasayfa' }, [
        el('img', { class: 'logo-gorsel', src: '/static/img/logo-yatay.png', alt: 'PatiPortal', width: '673', height: '120' })
      ]),
      el('nav', { 'aria-label': 'Ana menü', class: 'ust-menu-nav' }, [masaustuListe]),
      el('div', { class: 'ust-menu-sag' }, [eylemler, hamburger])
    ]),
    mobilMenu
  ]);
  icerikDegistir(hedef, header);

  // Kullanıcı durumu belli olana kadar ziyaretçi menüsü gösterilir
  const ciz = (kullanici) => {
    const linkler = [...GENEL_LINKLER];
    if (kullanici) {
      linkler.splice(2, 0, { anahtar: 'ilanlarim', metin: 'İlanlarım', href: '/ilanlarim.html' }, { anahtar: 'favoriler', metin: 'Favoriler', href: '/favoriler.html' });
    }
    if (moderatorMu(kullanici)) linkler.push({ anahtar: 'yonetim', metin: 'Yönetim', href: '/yonetim/index.html' });

    icerikDegistir(masaustuListe, linkler.map((l) => el('li', {}, [linkOlustur(l, aktif, 'ust-menu-link')])));

    const mobilOgeler = linkler.map((l) => el('li', {}, [linkOlustur(l, aktif, null)]));
    if (kullanici) {
      mobilOgeler.push(
        el('li', { class: 'ust-menu-mobil-ayrac', 'aria-hidden': 'true' }),
        el('li', {}, [el('a', { href: '/mesajlar.html' }, [ikon('mesaj'), 'Mesajlar'])]),
        el('li', {}, [el('a', { href: '/bildirimler.html' }, [ikon('zil'), 'Bildirimler'])]),
        el('li', {}, [el('a', { href: '/hesabim.html', 'aria-current': aktif === 'hesabim' ? 'page' : null }, [ikon('kullanici'), `Hesabım (${kullanici.ad_soyad})`])]),
        el('li', {}, [el('button', { type: 'button', class: 'ust-menu-mobil-buton', onClick: cikisIslemi }, [ikon('cikis'), 'Çıkış yap'])])
      );
    } else {
      mobilOgeler.push(
        el('li', { class: 'ust-menu-mobil-ayrac', 'aria-hidden': 'true' }),
        el('li', {}, [el('a', { href: '/kayit.html' }, [ikon('kullanici'), 'Kayıt ol'])])
      );
    }
    icerikDegistir(mobilListe, mobilOgeler);

    if (kullanici) {
      icerikDegistir(eylemler, el('div', { class: 'ust-menu-hesap' }, [
        simgeBaglantisi('/mesajlar.html', 'mesaj', 'Mesajlar', 'mesaj-rozeti'),
        simgeBaglantisi('/bildirimler.html', 'zil', 'Bildirimler', 'bildirim-rozeti'),
        el('a', {
          class: 'btn btn-cerceve-ana', href: '/hesabim.html',
          'aria-current': aktif === 'hesabim' ? 'page' : null,
          title: `Hesabım (${kullanici.ad_soyad})`
        }, [ikon('kullanici'), el('span', { text: kisaAd(kullanici.ad_soyad) }), el('span', { class: 'gizli-erisim', text: ' – Hesabım' })]),
        el('button', { class: 'btn btn-ikon btn-sade', type: 'button', 'aria-label': 'Çıkış yap', title: 'Çıkış yap', onClick: cikisIslemi }, [ikon('cikis')])
      ]));
    } else {
      icerikDegistir(eylemler, el('a', { class: 'btn btn-cerceve-ana', href: girisAdresi(), text: 'Giriş Yap' }));
    }
  };

  ciz(null);
  try {
    const kullanici = await mevcutKullanici();
    ciz(kullanici);
    if (kullanici) okunmamisSayaclariniBaslat();
  } catch {
    // Bağlantı hatasında ziyaretçi menüsü kalır
  }
}

// -----------------------------------------------------------------------------
// Okunmamış mesaj ve bildirim sayaçları (üst menüdeki rozetler)
// -----------------------------------------------------------------------------
function simgeBaglantisi(href, ikonAdi, ad, rozetSinifi) {
  return el('a', { class: 'btn btn-ikon btn-sade', href, 'aria-label': ad, title: ad, style: { position: 'relative' } }, [
    ikon(ikonAdi),
    el('span', { class: ['menu-rozeti', rozetSinifi], hidden: true, style: { position: 'absolute', top: '2px', right: '0', marginLeft: '0' } })
  ]);
}

function rozetYaz(sinif, sayi) {
  document.querySelectorAll(`.${sinif}`).forEach((r) => {
    r.hidden = !(sayi > 0);
    r.textContent = sayi > 99 ? '99+' : String(sayi);
    r.setAttribute('aria-label', `${sayi} okunmamış`);
  });
}

let sayacZamanlayici = null;

/** Okunmamış mesaj ve bildirim sayılarını sunucudan okuyup rozetlere yazar. */
export async function okunmamisSayilariniYenile() {
  try {
    // Oturum bittiyse (401) sessizce vazgeç: arka plan yoklaması kullanıcıyı giriş sayfasına atmamalı
    const sessiz = { girisYonlendirmesi: false };
    const [bildirimler, konusmalar] = await Promise.all([
      apiGet('/api/notifications', { limit: 1 }, sessiz),
      apiGet('/api/conversations', {}, sessiz)
    ]);
    rozetYaz('bildirim-rozeti', bildirimler?.okunmamis_sayisi || 0);
    const liste = Array.isArray(konusmalar) ? konusmalar : (konusmalar?.kayitlar || []);
    rozetYaz('mesaj-rozeti', liste.reduce((t, k) => t + (k.okunmamis || 0), 0));
  } catch (hata) {
    // Rozetler isteğe bağlıdır; hata sayfayı bozmasın. Oturum bittiyse yoklama durur.
    if (hata?.durum === 401) clearInterval(sayacZamanlayici);
  }
}

function okunmamisSayaclariniBaslat() {
  okunmamisSayilariniYenile();
  clearInterval(sayacZamanlayici);
  sayacZamanlayici = setInterval(() => { if (document.visibilityState === 'visible') okunmamisSayilariniYenile(); }, 60000);
}

async function cikisIslemi() {
  try {
    await cikisYap();
  } catch {
    toast('Çıkış yapılamadı, tekrar deneyin.', 'hata');
  }
}

// -----------------------------------------------------------------------------
// Alt bilgi
// -----------------------------------------------------------------------------
export function altBilgiyiYerlestir(kap = null) {
  let hedef = kap || document.getElementById('alt-bilgi');
  if (!hedef) {
    hedef = el('div', { id: 'alt-bilgi' });
    document.body.appendChild(hedef);
  }
  icerikDegistir(hedef, el('footer', { class: 'alt-bilgi' }, [
    el('div', { class: 'konteyner alt-bilgi-ic' }, [
      el('div', {}, [
        el('img', { class: 'alt-bilgi-logo', src: '/static/img/logo-kafa.svg', alt: '', width: '44', height: '21' }),
        el('p', { class: 'alt-bilgi-ad', text: 'PatiPortal' }),
        el('p', { text: 'Hayvanseverlerden hayvanseverlere ücretsiz sahiplendirme.' })
      ]),
      el('nav', { 'aria-label': 'Alt bilgi' }, [
        el('ul', {}, [
          el('li', {}, [el('a', { href: '/yardim.html', text: 'Yardım' })]),
          el('li', {}, [el('a', { href: '/kurallar.html', text: 'Topluluk kuralları' })]),
          el('li', {}, [el('a', { href: '/kvkk.html', text: 'KVKK Aydınlatma Metni' })]),
          el('li', {}, [el('a', { href: '/iletisim.html', text: 'İletişim' })])
        ])
      ])
    ])
  ]));
}

// -----------------------------------------------------------------------------
// Yönetim menüsü
// -----------------------------------------------------------------------------
const YONETIM_LINKLERI = [
  { anahtar: 'ozet', metin: 'Özet', ikon: 'grafik', href: '/yonetim/index.html' },
  { anahtar: 'ilan-kuyrugu', metin: 'İlanlar', ikon: 'onay', href: '/yonetim/ilan-kuyrugu.html' },
  { anahtar: 'sikayetler', metin: 'Şikayetler', ikon: 'uyari', href: '/yonetim/sikayetler.html' },
  { anahtar: 'kullanicilar', metin: 'Kullanıcılar', ikon: 'kullanicilar', href: '/yonetim/kullanicilar.html', admin: true },
  { anahtar: 'hayvan-turleri', metin: 'Hayvan türleri', ikon: 'pati', href: '/yonetim/hayvan-turleri.html', admin: true },
  { anahtar: 'asi-turleri', metin: 'Aşı türleri', ikon: 'asi', href: '/yonetim/asi-turleri.html', admin: true },
  { anahtar: 'islem-kayitlari', metin: 'İşlem kayıtları', ikon: 'liste', href: '/yonetim/islem-kayitlari.html', admin: true }
];

/**
 * Yönetim menüsü: masaüstünde sol menü, mobilde üstte yatay kaydırmalı sekmeler.
 *   yonetimMenusunuYerlestir('kullanicilar')   → #yonetim-menu kabına
 */
export function yonetimMenusunuYerlestir(aktif = 'ozet', kap = null, kullanici = null) {
  const hedef = kap || document.getElementById('yonetim-menu');
  if (!hedef) return null;
  const nav = el('nav', { class: 'yonetim-menu', 'aria-label': 'Yönetim menüsü' }, [
    el('ul', {}, YONETIM_LINKLERI.filter((l) => !l.admin || !kullanici || kullanici.rol === 'admin').map((l) => el('li', {}, [
      el('a', { href: l.href, 'aria-current': l.anahtar === aktif ? 'page' : null }, [ikon(l.ikon), l.metin])
    ])))
  ]);
  icerikDegistir(hedef, nav);
  // Mobilde aktif sekme görünür olsun (yalnızca yatay kaydırma; sayfa kaymaz)
  const liste = nav.querySelector('ul');
  const aktifLink = nav.querySelector('[aria-current="page"]');
  if (aktifLink && liste.scrollWidth > liste.clientWidth) {
    liste.scrollLeft = Math.max(0, aktifLink.offsetLeft - 16);
  }
  return nav;
}
