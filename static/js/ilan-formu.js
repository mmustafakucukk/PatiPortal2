// =============================================================================
// ilan-formu.js – İlan oluşturma ve düzenleme formu (ilan-ver.html, ilan-duzenle.html)
// Aynı form iki sayfada kullanılır:
//   ilanFormuBaslat({ kap })               → yeni ilan (POST /api/animals)
//   ilanFormuBaslat({ kap, hayvanId: 5 })  → mevcut ilanı düzenle (PUT /api/animals/5)
// Yeni ilanda önce ilan, sonra fotoğraflar kaydedilir. Fotoğraf yüklemesi
// başarısız olursa ilan korunur ve düzenleme sayfasına yönlendirilir.
// =============================================================================
import { el, ikon, icerikDegistir } from './dom.js';
import { apiGet, apiPost, apiPut, apiDelete, apiUpload, ApiHatasi, hayvanTurleriniGetir } from './api.js';
import { girisGerekli, dogrulanmisKullaniciGerekli, yetkisizGoster } from './auth.js';
import { SEHIRLER } from './sehirler.js';
import { fotografSecici, EN_FAZLA_FOTOGRAF } from './fotograf.js';
import { asiBolumu } from './asi-bolumu.js';
import {
  toast, hataGoster, hataMetni, formHatalariniGoster, formHatalariniTemizle, onayIste,
  yasSecimindenAy, aySayisi, bugunIso, etiket
} from './ui.js';
import { ekmekKirintisi, sayfaMesaji } from './kartlar.js';

const UYUM_SECENEKLERI = ['bilinmiyor', 'evet', 'hayir'];
const ASI_BEYANLARI = ['bilinmiyor', 'tam', 'eksik'];
const ILETISIM = ['sadece_mesaj', 'mesaj_ve_telefon'];

export async function ilanFormuBaslat({ kap, hayvanId = null }) {
  const duzenleme = hayvanId !== null;

  const kullanici = duzenleme ? await girisGerekli() : await dogrulanmisKullaniciGerekli();
  if (!kullanici) return;

  icerikDegistir(kap, el('div', { class: 'iskelet', style: { height: '320px', borderRadius: '18px' }, 'aria-hidden': 'true' }));

  let hayvan = null;
  let turler = [];
  try {
    const [t, h] = await Promise.all([
      hayvanTurleriniGetir(),
      duzenleme ? apiGet(`/api/animals/${hayvanId}`) : null
    ]);
    turler = t;
    hayvan = h;
  } catch (hata) {
    if (hata instanceof ApiHatasi && hata.durum === 404) {
      icerikDegistir(kap, sayfaMesaji({
        baslik: 'İlan bulunamadı', aciklama: 'Bu ilan silinmiş ya da bağlantı hatalı olabilir.',
        eylemler: [el('a', { class: 'btn btn-ana', href: '/ilanlarim.html', text: 'İlanlarıma dön' })]
      }));
    } else {
      hataGoster(kap, hataMetni(hata), () => ilanFormuBaslat({ kap, hayvanId }));
    }
    return;
  }
  if (duzenleme && hayvan.sahip?.id !== kullanici.id) {
    yetkisizGoster('Yalnızca ilan sahibi ilanı düzenleyebilir.');
    return;
  }
  if (duzenleme && hayvan.durum === 'sahiplendirildi') {
    icerikDegistir(kap, sayfaMesaji({
      baslik: 'Bu hayvan yuvasını buldu', aciklama: 'Sahiplendirilmiş ilanlar düzenlenemez.',
      eylemler: [el('a', { class: 'btn btn-ana', href: '/ilanlarim.html', text: 'İlanlarıma dön' })]
    }));
    return;
  }

  document.title = `${duzenleme ? `${hayvan.ad} – İlanı düzenle` : 'İlan ver'} – PatiPortal`;
  ciz({ kap, duzenleme, hayvan, turler, kullanici });
}

// -----------------------------------------------------------------------------
// Form parçaları
// -----------------------------------------------------------------------------
const alan = (etiketMetni, girdi, { yardim = null, zorunlu = false, id = null } = {}) => el('div', { class: 'form-alan' }, [
  el('label', { for: id }, [etiketMetni, zorunlu && el('span', { class: 'zorunlu', 'aria-hidden': 'true', text: ' *' })]),
  girdi,
  yardim && el('p', { class: 'form-yardim', text: yardim })
]);

const secenekler = (liste, etiketAlani) => liste.map((d) => el('option', { value: d, text: etiket(etiketAlani, d) }));

function secimGrubu(ad, secenekListesi, secili) {
  return el('div', { class: 'secim-grubu' }, secenekListesi.map(([deger, metin]) => el('label', {}, [
    el('input', { type: 'radio', name: ad, value: deger, checked: deger === secili }),
    el('span', { text: metin })
  ])));
}

/** Yeni ilanda isteğe bağlı bölümler kapalı bir "Daha fazla bilgi" altında durur (form kısa görünsün). */
function ekBilgi(duzenleme, cocuklar) {
  if (duzenleme) return cocuklar;
  return el('details', { class: 'ek-bilgi' }, [
    el('summary', {}, [el('span', { text: 'Daha fazla bilgi ekle' }), el('span', { class: 'ek-bilgi-alt', text: 'Karakteri, uyumu, neden yuva aradığı (isteğe bağlı)' })]),
    ...cocuklar
  ]);
}

function kart(baslik, aciklama, cocuklar) {
  return el('section', { class: 'kart', style: { marginBottom: '16px' } }, [
    el('div', { class: 'kart-baslik', style: { flexDirection: 'column', alignItems: 'flex-start', gap: '4px' } }, [el('h2', { text: baslik }), aciklama && el('p', { text: aciklama })]),
    ...cocuklar
  ]);
}

function ciz({ kap, duzenleme, hayvan, turler, kullanici }) {
  const h = hayvan || {};
  const sehirSecimi = el('select', { id: 'sehir', name: 'sehir', required: true }, [
    el('option', { value: '', text: 'Şehir seçin' }),
    ...SEHIRLER.map((s) => el('option', { value: s, text: s }))
  ]);
  sehirSecimi.value = h.sehir || kullanici.sehir || '';

  const turSecimi = el('select', { id: 'tur_id', name: 'tur_id', required: true }, [
    el('option', { value: '', text: 'Tür seçin' }),
    ...turler.map((t) => el('option', { value: t.id, text: t.ad }))
  ]);
  turSecimi.value = h.tur?.id ? String(h.tur.id) : '';

  const yasSecimi = el('select', { id: 'yas', name: 'yas' }, [
    el('option', { value: 'bilinmiyor', text: 'Bilinmiyor' }),
    el('option', { value: 'yavru', text: 'Yavru (0–1 yaş)' }),
    el('option', { value: 'genc', text: 'Genç (1–3 yaş)' }),
    el('option', { value: 'yetiskin', text: 'Yetişkin (3+ yaş)' }),
    el('option', { value: 'yil', text: 'Yaklaşık … yaş (gir)' })
  ]);
  const yasYilGirdisi = el('input', { id: 'yas_yil', name: 'yas_yil', type: 'number', inputmode: 'decimal', min: '0.1', max: '30', step: '0.1', placeholder: 'Örn. 2' });
  const yasYilAlani = alan('Kaç yaşında? (yaklaşık)', yasYilGirdisi, { id: 'yas_yil' });
  yasYilAlani.hidden = true;
  yasSecimi.addEventListener('change', () => {
    yasYilAlani.hidden = yasSecimi.value !== 'yil';
    if (!yasYilAlani.hidden) yasYilGirdisi.focus();
  });
  const dogumGirdisi = el('input', { id: 'dogum_tarihi', name: 'dogum_tarihi', type: 'date', max: bugunIso(), value: h.dogum_tarihi || '' });
  if (h.dogum_tarihi && h.dogum_tarihi_tahmini) {
    // Tahmini yaş daha önce aydan hesaplanmış: yıl alanına geri yaz
    yasSecimi.value = 'yil';
    yasYilGirdisi.value = String(Math.round(((aySayisi(h.dogum_tarihi) || 0) / 12) * 10) / 10);
    yasYilAlani.hidden = false;
    dogumGirdisi.value = '';
  }

  const fotoGirdisi = el('input', { type: 'file', name: 'fotograf_sec', accept: 'image/*', multiple: true, 'aria-describedby': 'foto-yardim' });
  const fotoOnizleme = el('ul', { class: 'foto-onizleme', 'aria-label': 'Seçilen fotoğraflar', hidden: true });
  const fotoBaslik = el('span', { class: 'foto-yukle-baslik', text: 'Fotoğraf çek veya seç' });
  const secici = fotografSecici({
    girdi: fotoGirdisi, liste: fotoOnizleme,
    degisince: (sayi) => { fotoBaslik.textContent = sayi > 0 ? `Fotoğraf ekle (${sayi} seçili)` : 'Fotoğraf çek veya seç'; },
    hataBildir: (m) => toast(m, 'uyari')
  });
  const mevcutFotolar = el('div', { id: 'mevcut-fotolar' });

  const form = el('form', { id: 'ilan-formu', novalidate: true }, [
    kart('Fotoğraflar', `İyi fotoğraf başvuruları artırır. En fazla ${EN_FAZLA_FOTOGRAF} fotoğraf; ilk fotoğraf kapak olur.`, [
      duzenleme && mevcutFotolar,
      el('div', { class: 'form-alan' }, [
        el('label', { class: 'foto-yukle' }, [
          fotoGirdisi,
          ikon('foto'),
          fotoBaslik,
          el('span', { class: 'foto-yukle-alt', id: 'foto-yardim', text: 'JPG, PNG veya WEBP' })
        ]),
        fotoOnizleme
      ])
    ]),
    kart('Temel bilgiler', null, [
      alan('Adı', el('input', { id: 'ad', name: 'ad', type: 'text', maxlength: '50', placeholder: 'Örn. Pamuk', autocomplete: 'off', value: h.ad || '', required: true }), { zorunlu: true, id: 'ad' }),
      alan('Tür', turSecimi, { zorunlu: true, id: 'tur_id' }),
      alan('Cins', el('input', { id: 'cins', name: 'cins', type: 'text', maxlength: '50', placeholder: 'Örn. Tekir', autocomplete: 'off', value: h.cins || '' }), { id: 'cins' }),
      el('fieldset', { class: 'form-alan' }, [
        el('legend', { class: 'form-etiket' }, ['Cinsiyet', el('span', { class: 'zorunlu', 'aria-hidden': 'true', text: ' *' })]),
        secimGrubu('cinsiyet', [['disi', 'Dişi'], ['erkek', 'Erkek'], ['bilinmiyor', 'Bilinmiyor']], h.cinsiyet || '')
      ]),
      alan('Yaklaşık yaş', yasSecimi, { id: 'yas' }),
      yasYilAlani,
      alan('Kesin doğum tarihi (biliyorsan)', dogumGirdisi, { id: 'dogum_tarihi', yardim: 'Girersen yaklaşık yaş yerine bu kullanılır.' })
    ]),
    kart('Nerede?', null, [
      alan('Şehir', sehirSecimi, { zorunlu: true, id: 'sehir' }),
      alan('İlçe', el('input', { id: 'ilce', name: 'ilce', type: 'text', maxlength: '50', autocomplete: 'off', value: h.ilce || '' }), { id: 'ilce' })
    ]),
    kart('Sağlık ve aşı', 'Aşı kayıtlarını ilan kaydedildikten sonra aşı karnesinden ekleyebilirsin.', [
      el('div', { class: 'form-alan' }, [
        el('label', { class: 'secim-kutusu' }, [el('input', { type: 'checkbox', name: 'kisirlastirildi', checked: !!h.kisirlastirildi }), ' Kısırlaştırıldı'])
      ]),
      alan('Aşı durumu (beyanın)', Object.assign(el('select', { id: 'asi_beyani', name: 'asi_beyani' }, secenekler(ASI_BEYANLARI, 'asi_beyani')), { value: h.asi_beyani || 'bilinmiyor' }), { id: 'asi_beyani' }),
      alan('Sağlık notu', el('textarea', { id: 'saglik_durumu', name: 'saglik_durumu', rows: '3', maxlength: '2000', placeholder: 'Genel sağlık durumu, tedaviler, özel bakım ihtiyacı', text: h.saglik_durumu || '' }), { id: 'saglik_durumu' })
    ]),
    ekBilgi(duzenleme, [
    kart('Karakteri ve uyumu', null, [
      alan('Karakteri', el('textarea', { id: 'karakter_notu', name: 'karakter_notu', rows: '3', maxlength: '1000', placeholder: 'İlk cümle ilan sayfasında özet olarak görünür.', text: h.karakter_notu || '' }), { id: 'karakter_notu' }),
      alan('Çocuklarla uyumu', Object.assign(el('select', { id: 'uyum_cocuk', name: 'uyum_cocuk' }, secenekler(UYUM_SECENEKLERI, 'uyum')), { value: h.uyum_cocuk || 'bilinmiyor' }), { id: 'uyum_cocuk' }),
      alan('Diğer hayvanlarla uyumu', Object.assign(el('select', { id: 'uyum_diger_hayvan', name: 'uyum_diger_hayvan' }, secenekler(UYUM_SECENEKLERI, 'uyum')), { value: h.uyum_diger_hayvan || 'bilinmiyor' }), { id: 'uyum_diger_hayvan' })
    ]),
    kart('Sahiplendirme', null, [
      alan('Neden yuva arıyor?', el('textarea', { id: 'sahiplendirme_nedeni', name: 'sahiplendirme_nedeni', rows: '3', maxlength: '1000', text: h.sahiplendirme_nedeni || '' }), { id: 'sahiplendirme_nedeni' }),
      alan('Nasıl bir yuva arıyorsun?', el('textarea', { id: 'ev_ortami_notu', name: 'ev_ortami_notu', rows: '3', maxlength: '1000', placeholder: 'Ör. bahçeli ev, deneyimli sahip, çocuksuz aile', text: h.ev_ortami_notu || '' }), { id: 'ev_ortami_notu' }),
      el('div', { class: 'form-alan' }, [
        el('label', { class: 'secim-kutusu' }, [el('input', { type: 'checkbox', name: 'acil', checked: !!h.acil }), ' Acil yuva aranıyor (ilanda rozet gösterilir)'])
      ]),
      alan('İletişim tercihin', Object.assign(el('select', { id: 'iletisim_tercihi', name: 'iletisim_tercihi' }, secenekler(ILETISIM, 'iletisim_tercihi')), { value: h.iletisim_tercihi || 'sadece_mesaj' }), {
        id: 'iletisim_tercihi', yardim: 'Telefonun yalnızca bir başvuruyu onaylarsan ve profilindeki gizlilik ayarı izin verirse paylaşılır.'
      })
    ])
    ])
  ]);

  const kaydetDugmeleri = duzenleme ? duzenlemeEylemleri(form, hayvan, secici) : olusturmaEylemleri(form, secici, kap);

  icerikDegistir(kap, [
    ekmekKirintisi([['Anasayfa', '/index.html'], ['İlanlarım', '/ilanlarim.html'], [duzenleme ? hayvan.ad : 'Yeni ilan']]),
    el('h1', { style: { fontSize: '26px', margin: '8px 0 4px' }, text: duzenleme ? `${hayvan.ad} – ilanı düzenle` : 'İlan ver' }),
    el('p', { class: 'sayfa-giris', text: duzenleme ? `Durum: ${etiket('durum', hayvan.durum)}` : 'Fotoğraf ekle, birkaç bilgi yaz ve paylaş. İlanın hemen herkese açık olur.' }),
    form,
    kaydetDugmeleri,
    duzenleme && el('div', { id: 'asi-bolumu', style: { marginTop: '24px' } })
  ]);

  if (duzenleme) {
    fotolariCiz(mevcutFotolar, hayvan);
    // İlanlarım'daki aşı takibinden gelindiyse (#asi-bolumu) bölüm çizildikten sonra aşı karnesine kaydır
    asiBolumu(document.getElementById('asi-bolumu'), hayvan).then(() => {
      if (window.location.hash === '#asi-bolumu') document.getElementById('asi-bolumu').scrollIntoView({ block: 'start' });
    });
  }
  form.addEventListener('submit', (olay) => olay.preventDefault());
}

// -----------------------------------------------------------------------------
// Doğrulama ve gövde
// -----------------------------------------------------------------------------
function dogrula(form) {
  const v = form.elements;
  const hatalar = {};
  if (v.ad.value.trim().length < 2) hatalar.ad = 'Adını yaz (en az 2 harf).';
  if (!v.tur_id.value) hatalar.tur_id = 'Türünü seç.';
  if (!form.querySelector('input[name="cinsiyet"]:checked')) hatalar.cinsiyet = 'Cinsiyeti seç (bilmiyorsan "Bilinmiyor").';
  if (!v.sehir.value) hatalar.sehir = 'Şehri seç.';
  if (v.yas.value === 'yil' && !v.dogum_tarihi.value) {
    const yil = Number(String(v.yas_yil.value).replace(',', '.'));
    if (!Number.isFinite(yil) || yil <= 0 || yil > 30) hatalar.yas_yil = 'Yaklaşık yaşı 0,1 ile 30 arasında gir.';
  }
  if (v.dogum_tarihi.value && v.dogum_tarihi.value > bugunIso()) hatalar.dogum_tarihi = 'Doğum tarihi gelecekte olamaz.';
  return hatalar;
}

function govdeOlustur(form) {
  const v = form.elements;
  const bos = (x) => x.value.trim() || null;
  const govde = {
    ad: v.ad.value.trim(),
    tur_id: Number(v.tur_id.value),
    cins: bos(v.cins),
    cinsiyet: form.querySelector('input[name="cinsiyet"]:checked').value,
    sehir: v.sehir.value,
    ilce: bos(v.ilce),
    kisirlastirildi: v.kisirlastirildi.checked,
    asi_beyani: v.asi_beyani.value,
    saglik_durumu: bos(v.saglik_durumu),
    karakter_notu: bos(v.karakter_notu),
    uyum_cocuk: v.uyum_cocuk.value,
    uyum_diger_hayvan: v.uyum_diger_hayvan.value,
    sahiplendirme_nedeni: bos(v.sahiplendirme_nedeni),
    ev_ortami_notu: bos(v.ev_ortami_notu),
    acil: v.acil.checked,
    iletisim_tercihi: v.iletisim_tercihi.value
  };
  // Doğum tarihi ya da yaklaşık yaş: ikisi birden gönderilmez
  if (v.dogum_tarihi.value) {
    govde.dogum_tarihi = v.dogum_tarihi.value;
  } else if (v.yas.value !== 'bilinmiyor') {
    const secim = v.yas.value === 'yil' ? Number(String(v.yas_yil.value).replace(',', '.')) : v.yas.value;
    const ay = yasSecimindenAy(secim);
    if (ay !== null) govde.yaklasik_yas_ay = ay;
  }
  return govde;
}

function hatalariGoster(form, hata, onEk) {
  if (hata instanceof ApiHatasi && (hata.durum === 400) && Object.keys(hata.alanlar).length) {
    formHatalariniGoster(form, hata.alanlar, '');
  } else {
    formHatalariniGoster(form, {}, `${onEk} ${hataMetni(hata)}`);
  }
}

async function fotograflariYukle(hayvanId, dosyalar) {
  if (!dosyalar.length) return null;
  const veri = new FormData();
  dosyalar.forEach((d) => veri.append('fotograflar', d, d.name));
  try {
    await apiUpload(`/api/animals/${hayvanId}/photos`, veri);
    return null;
  } catch (hata) {
    return hataMetni(hata);
  }
}

// -----------------------------------------------------------------------------
// Yeni ilan: "Yayına gönder" ve "Taslak olarak kaydet"
// -----------------------------------------------------------------------------
function olusturmaEylemleri(form, secici, kap) {
  let gonderiliyor = false;
  const gonder = async (taslak, dugme) => {
    if (gonderiliyor) return;
    formHatalariniTemizle(form);
    const hatalar = dogrula(form);
    if (Object.keys(hatalar).length) {
      formHatalariniGoster(form, hatalar);
      return;
    }
    if (secici.isleniyor()) {
      toast('Fotoğraflar hazırlanıyor, birkaç saniye bekleyip tekrar dene.', 'uyari');
      return;
    }
    gonderiliyor = true;
    dugme.disabled = true;
    dugme.setAttribute('aria-busy', 'true');
    const dosyalar = secici.dosyalar();
    const govde = govdeOlustur(form);
    let hayvan;
    try {
      hayvan = await apiPost('/api/animals', { ...govde, taslak });
    } catch (hata) {
      gonderiliyor = false;
      dugme.disabled = false;
      dugme.removeAttribute('aria-busy');
      hatalariGoster(form, hata, 'İlan kaydedilemedi:');
      return;
    }
    const fotoHatasi = await fotograflariYukle(hayvan.id, dosyalar);
    basariEkrani(kap, hayvan, { taslak, asiBeyani: govde.asi_beyani, fotoHatasi });
  };

  const yayinla = el('button', { class: 'btn btn-ana btn-buyuk', type: 'button', text: 'İlanı paylaş' });
  const taslak = el('button', { class: 'btn btn-sade', type: 'button', text: 'Taslak olarak kaydet' });
  yayinla.addEventListener('click', () => gonder(false, yayinla));
  taslak.addEventListener('click', () => gonder(true, taslak));
  return el('div', { class: 'satir', style: { gap: '12px', flexWrap: 'wrap', marginTop: '8px' } }, [yayinla, taslak]);
}

/**
 * İlan kaydedildikten sonra sayfanın ortasında gösterilen ekran.
 * Aşı durumu "bilinmiyor" değilse aşı karnesine yönlendiren düğme de çıkar.
 */
function basariEkrani(kap, hayvan, { taslak, asiBeyani, fotoHatasi }) {
  const duzenleAdresi = `/ilan-duzenle.html?id=${encodeURIComponent(hayvan.id)}`;
  const onayda = hayvan.durum === 'onay_bekliyor';
  const asiDugmesi = !taslak && asiBeyani && asiBeyani !== 'bilinmiyor' && el('a', {
    class: 'btn btn-ana btn-buyuk', href: `${duzenleAdresi}#asi-bolumu`
  }, [ikon('asi'), 'Aşı bilgilerini ekle, sahiplenilme şansını artır']);

  icerikDegistir(kap, el('section', { class: 'basari-ekrani', role: 'status', 'aria-live': 'polite' }, [
    el('span', { class: 'basari-ekrani-ikon', 'aria-hidden': 'true' }, [ikon('onay')]),
    el('h1', { tabindex: '-1', text: taslak ? 'Taslak kaydedildi' : onayda ? 'İlan onaya gönderildi' : 'İlan paylaşıldı' }),
    el('p', { text: taslak
      ? `${hayvan.ad} ilanı taslak olarak kaydedildi. Hazır olduğunda onaya gönderebilirsin.`
      : onayda
        ? `${hayvan.ad} ilanı moderatörlerimiz kontrol ettikten sonra yayına girecek. Onaylanınca sana bildirim göndereceğiz.`
        : `${hayvan.ad} için açtığın ilan şu an herkese açık.` }),
    fotoHatasi && el('p', { class: 'form-hata', text: `Fotoğraflar yüklenemedi: ${fotoHatasi}. İlanı düzenleyerek tekrar ekleyebilirsin.` }),
    el('div', { class: 'basari-ekrani-eylemler' }, [
      asiDugmesi,
      taslak
        ? el('a', { class: 'btn btn-ana btn-buyuk', href: duzenleAdresi, text: 'Taslağı düzenle' })
        : el('a', { class: asiDugmesi ? 'btn btn-cerceve btn-buyuk' : 'btn btn-ana btn-buyuk', href: `/hayvan.html?id=${encodeURIComponent(hayvan.id)}`, text: 'İlanı gör' })
    ]),
    el('p', { class: 'basari-ekrani-alt' }, [
      el('a', { href: '/ilanlarim.html', text: 'İlanlarım' }),
      el('span', { 'aria-hidden': 'true', text: ' · ' }),
      el('a', { href: '/ilan-ver.html', text: 'Yeni ilan ver' })
    ])
  ]));
  window.scrollTo({ top: 0 });
  kap.querySelector('h1')?.focus?.();
}

// -----------------------------------------------------------------------------
// Düzenleme: kaydet, yayına gönder, kapat, süre uzat, sil
// -----------------------------------------------------------------------------
function duzenlemeEylemleri(form, hayvan, secici) {
  let mesgul = false;
  const calistir = async (dugme, is) => {
    if (mesgul) return;
    mesgul = true;
    dugme.disabled = true;
    dugme.setAttribute('aria-busy', 'true');
    try {
      await is();
    } finally {
      mesgul = false;
      dugme.disabled = false;
      dugme.removeAttribute('aria-busy');
    }
  };

  const kaydet = async () => {
    formHatalariniTemizle(form);
    const hatalar = dogrula(form);
    if (Object.keys(hatalar).length) {
      formHatalariniGoster(form, hatalar);
      return false;
    }
    if (secici.isleniyor()) {
      toast('Fotoğraflar hazırlanıyor, birkaç saniye bekleyip tekrar dene.', 'uyari');
      return false;
    }
    try {
      await apiPut(`/api/animals/${hayvan.id}`, govdeOlustur(form));
    } catch (hata) {
      hatalariGoster(form, hata, 'Değişiklikler kaydedilemedi:');
      return false;
    }
    const fotoHatasi = await fotograflariYukle(hayvan.id, secici.dosyalar());
    if (fotoHatasi) toast(`Fotoğraflar yüklenemedi: ${fotoHatasi}`, 'hata', 8000);
    return !fotoHatasi;
  };

  const kaydetDugmesi = el('button', { class: 'btn btn-ana btn-buyuk', type: 'button', text: 'Değişiklikleri kaydet' });
  kaydetDugmesi.addEventListener('click', () => calistir(kaydetDugmesi, async () => {
    if (await kaydet()) {
      toast('Değişiklikler kaydedildi.', 'basari');
      window.location.reload();
    }
  }));

  const eylemler = [kaydetDugmesi];

  if (['taslak', 'reddedildi'].includes(hayvan.durum)) {
    const yayinla = el('button', { class: 'btn btn-cerceve btn-buyuk', type: 'button', text: hayvan.durum === 'reddedildi' ? 'Düzeltip onaya gönder' : 'Onaya gönder' });
    yayinla.addEventListener('click', () => calistir(yayinla, async () => {
      if (!(await kaydet())) return;
      try {
        const sonuc = await apiPost(`/api/animals/${hayvan.id}/yayinla`);
        toast(sonuc?.durum === 'yayinda'
          ? 'İlanın yayında!'
          : 'İlanın moderatör onayına gönderildi. Onaylanınca yayına girecek.', 'basari', 7000);
        window.location.reload();
      } catch (hata) {
        toast(hataMetni(hata), 'hata', 7000);
      }
    }));
    eylemler.push(yayinla);
  }
  if (hayvan.durum === 'yayinda') {
    const yenile = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Süreyi 60 gün uzat' });
    yenile.addEventListener('click', () => calistir(yenile, async () => {
      try {
        await apiPost(`/api/animals/${hayvan.id}/yenile`);
        toast('İlan süresi uzatıldı.', 'basari');
      } catch (hata) {
        toast(hataMetni(hata), 'hata');
      }
    }));
    eylemler.push(yenile);
  }
  if (['yayinda', 'rezerve', 'onay_bekliyor'].includes(hayvan.durum)) {
    const kapat = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'İlanı kapat' });
    kapat.addEventListener('click', () => calistir(kapat, async () => {
      const onay = await onayIste('Bekleyen başvurular kapanır ve açık konuşmalar sona erer.', { baslik: 'İlan kapatılsın mı?', onayMetni: 'İlanı kapat', tehlike: true });
      if (!onay) return;
      try {
        await apiPost(`/api/animals/${hayvan.id}/kapat`);
        toast('İlan kapatıldı.', 'basari');
        window.location.href = '/ilanlarim.html';
      } catch (hata) {
        toast(hataMetni(hata), 'hata');
      }
    }));
    eylemler.push(kapat);
  }
  const sil = el('button', { class: 'btn btn-tehlike', type: 'button', text: 'İlanı sil' });
  sil.addEventListener('click', () => calistir(sil, async () => {
    const onay = await onayIste('Bu işlem geri alınamaz.', { baslik: `${hayvan.ad} ilanı silinsin mi?`, onayMetni: 'Sil', tehlike: true });
    if (!onay) return;
    try {
      await apiDelete(`/api/animals/${hayvan.id}`);
      toast('İlan silindi.', 'basari');
      window.location.href = '/ilanlarim.html';
    } catch (hata) {
      // Başvurusu veya konuşması olan ilan silinemez (409): kapatmak gerekir
      toast(hata instanceof ApiHatasi && hata.durum === 409 ? 'Başvurusu veya konuşması olan ilan silinemez; bunun yerine ilanı kapat.' : hataMetni(hata), 'hata', 7000);
    }
  }));
  eylemler.push(sil);

  const notlar = [];
  if (hayvan.durum === 'reddedildi' && hayvan.moderasyon_notu) {
    notlar.push(el('div', { class: 'uyari-kutusu uyari-kutusu-acil', role: 'status' }, [
      ikon('uyari'),
      el('div', { class: 'uyari-kutusu-metin' }, [el('strong', { text: 'İlanın reddedildi' }), el('p', { text: hayvan.moderasyon_notu })])
    ]));
  }
  return el('div', { class: 'yigin', style: { gap: '12px', marginTop: '8px' } }, [
    ...notlar,
    el('div', { class: 'satir', style: { gap: '12px', flexWrap: 'wrap' } }, eylemler)
  ]);
}

// -----------------------------------------------------------------------------
// Düzenlemede mevcut fotoğraflar: kapak yap ve sil
// -----------------------------------------------------------------------------
function fotolariCiz(kap, hayvan) {
  const fotolar = [...(hayvan.fotograflar || [])];
  if (!fotolar.length) {
    icerikDegistir(kap, el('p', { class: 'form-yardim', text: 'Henüz fotoğraf yok. Aşağıdan ekleyebilirsin.' }));
    return;
  }
  icerikDegistir(kap, el('ul', { class: 'foto-onizleme', 'aria-label': 'Mevcut fotoğraflar' }, fotolar.map((f, i) => el('li', {}, [
    el('img', { src: f.url_kucuk, alt: `Fotoğraf ${i + 1}` }),
    f.kapak_mi && el('span', { class: 'rozet rozet-notr', text: 'Kapak' }),
    el('button', {
      class: 'btn btn-ikon', type: 'button', 'aria-label': `${i + 1}. fotoğrafı sil`,
      onClick: async () => {
        if (!(await onayIste('Fotoğraf kalıcı olarak silinecek.', { baslik: 'Fotoğraf silinsin mi?', onayMetni: 'Sil', tehlike: true }))) return;
        try {
          await apiDelete(`/api/photos/${f.id}`);
          hayvan.fotograflar = fotolar.filter((x) => x.id !== f.id);
          fotolariCiz(kap, hayvan);
        } catch (hata) {
          toast(hataMetni(hata), 'hata');
        }
      }
    }, [ikon('kapat', 'ikon-kucuk')]),
    !f.kapak_mi && el('button', {
      class: 'btn btn-cerceve kapak-yap', type: 'button', text: 'Kapak yap',
      onClick: async () => {
        try {
          await apiPut(`/api/photos/${f.id}/kapak`);
          hayvan.fotograflar = fotolar.map((x) => ({ ...x, kapak_mi: x.id === f.id }));
          fotolariCiz(kap, hayvan);
          toast('Kapak fotoğrafı değişti.', 'basari');
        } catch (hata) {
          toast(hataMetni(hata), 'hata');
        }
      }
    })
  ]))));
}
