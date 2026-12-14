// =============================================================================
// sayfalar/hesabim.js – Hesabım: başvurularım, gelen başvurular, sahiplendirmeler, profil
//   GET /api/applications/giden · /gelen      PUT /api/applications/<id>/onayla · /reddet · /geri-cek
//   GET /api/adoptions/me                     GET/PUT /api/users/me · PUT /api/auth/password
//   DELETE /api/users/me (KVKK hesap kapatma)
// Mesajlaşma /mesajlar.html'de; teslim onayı, değerlendirme ve takip teslim.js'te.
// =============================================================================
import { el, ikon, icerikDegistir } from '../dom.js';
import { sifreHatasi } from '../sifre.js';
import { apiGet, apiPut, apiPost, apiDelete, apiUpload, hayvanTurleriniGetir, ApiHatasi } from '../api.js';
import { girisGerekli, cikisYap, oturumOnbelleginiTemizle, mevcutKullanici } from '../auth.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { SEHIRLER } from '../sehirler.js';
import {
  yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, toast, etiket, etiketRozeti, tarihFormatla,
  formHatalariniGoster, formHatalariniTemizle, butonBekle, onayIste, modalAc, telefonGecerliMi, sekmeKlavyesiBagla
} from '../ui.js';
import { hayvanOzetSatiri, FOTOGRAF_YOK_KUCUK, asiKarnesiTablosu, deneyimSatiri } from '../kartlar.js';
import { fotografKucult } from '../fotograf.js';
import { teslimKarti, tamamlandiGorunumu } from '../teslim.js';

const SEKMELER = ['basvurular', 'gelen', 'sahiplendiklerim', 'profil'];
const liste = (v) => (Array.isArray(v) ? v : (v?.kayitlar || []));

let kullanici = null;
const yuklendi = new Set();

ustMenuyuYerlestir();
altBilgiyiYerlestir();
baslat();

async function baslat() {
  kullanici = await girisGerekli().catch((hata) => {
    hataGoster(document.getElementById('icerik'), hataMetni(hata), () => window.location.reload());
    return null;
  });
  if (!kullanici) return;
  document.getElementById('selam').textContent = `Merhaba ${kullanici.ad_soyad.split(' ')[0]}! Başvurularını, ilanlarına gelen başvuruları ve profilini buradan yönet.`;
  if (!kullanici.eposta_dogrulandi) epostaUyarisi();

  document.querySelectorAll('.sekme').forEach((s) => s.addEventListener('click', () => sekmeAc(s.dataset.sekme, true)));
  sekmeKlavyesiBagla(document.querySelector('[role="tablist"]'));
  // Yalnızca geçerli bir sekme adı hash olunca sekme değişir (ör. #icerik sekmeyi sıfırlamaz)
  window.addEventListener('hashchange', () => {
    if (SEKMELER.includes(window.location.hash.replace('#', ''))) sekmeAc(hashSekmesi(), false);
  });
  sekmeAc(hashSekmesi(), false);
}

function hashSekmesi() {
  const ad = window.location.hash.replace('#', '');
  return SEKMELER.includes(ad) ? ad : 'basvurular';
}

function epostaUyarisi() {
  document.getElementById('hesap-sekmeleri').before(el('div', { class: 'uyari-kutusu uyari-kutusu-uyari', role: 'status', style: { marginBottom: '16px' } }, [
    ikon('uyari'),
    el('div', { class: 'uyari-kutusu-metin' }, [
      el('strong', { text: 'E-postanı henüz doğrulamadın' }),
      el('p', {}, ['İlan açmak, başvuru yapmak ve mesajlaşmak için doğrulama gerekir. ', el('a', { href: '/eposta-dogrula.html', text: 'Şimdi doğrula' })])
    ])
  ]));
}

function sekmeAc(ad, hashYaz) {
  document.querySelectorAll('.sekme').forEach((s) => {
    const aktif = s.dataset.sekme === ad;
    s.setAttribute('aria-selected', String(aktif));
    s.classList.toggle('aktif', aktif);
    document.getElementById(`panel-${s.dataset.sekme}`).hidden = !aktif;
  });
  if (hashYaz) window.history.replaceState(null, '', `#${ad}`);
  if (!yuklendi.has(ad)) {
    yuklendi.add(ad);
    ({ basvurular: basvurularim, gelen: gelenBasvurular, sahiplendiklerim, profil: profilCiz })[ad]();
  }
}

const panel = (ad) => document.getElementById(`panel-${ad}`);

// -----------------------------------------------------------------------------
// Başvurularım (giden)
// -----------------------------------------------------------------------------
async function basvurularim() {
  const kap = panel('basvurular');
  yukleniyorGoster(kap, 3, 'metin');
  try {
    const basvurular = liste(await apiGet('/api/applications/giden'));
    if (!basvurular.length) {
      bosDurumGoster(kap, { baslik: 'Henüz başvurun yok', aciklama: 'Sahiplenmek istediğin bir dost bulduğunda buradan takip edebilirsin.' }, { metin: 'Hayvanlara göz at', href: '/hayvanlar.html' });
      return;
    }
    icerikDegistir(kap, el('div', { class: 'yigin', style: { gap: '16px' } }, basvurular.map(basvuruKarti)));
  } catch (hata) {
    hataGoster(kap, hataMetni(hata), () => { yuklendi.delete('basvurular'); sekmeAc('basvurular', false); });
  }
}

function basvuruKarti(b) {
  const geriCek = ['beklemede', 'onaylandi'].includes(b.durum) && el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Başvuruyu geri çek' });
  if (geriCek) {
    geriCek.addEventListener('click', async () => {
      if (!(await onayIste('Başvurun iptal edilir; istersen sonra yeniden başvurabilirsin.', { baslik: 'Başvuru geri çekilsin mi?', onayMetni: 'Geri çek', tehlike: true }))) return;
      await butonBekle(geriCek, async () => {
        try {
          await apiPut(`/api/applications/${b.id}/geri-cek`);
          toast('Başvurun geri çekildi.', 'basari');
          yeniden('basvurular');
        } catch (hata) {
          toast(hataMetni(hata), 'hata');
        }
      });
    });
  }
  return el('article', { class: 'kart' }, [
    hayvanOzetSatiri(b.hayvan, { ek: el('span', { class: 'metin-ikincil metin-kucuk', text: `Başvuru: ${tarihFormatla(b.basvuru_tarihi)}` }) }),
    el('div', { style: { marginBlock: '12px' } }, [etiketRozeti('basvuru_durum', b.durum, 'rozet-buyuk')]),
    b.durum === 'onaylandi' && el('p', { class: 'metin-ikincil', text: 'Başvurun onaylandı! İlan sahibiyle mesajlaşıp buluşma ayarlayabilirsin.' }),
    b.durum === 'onaylandi' && mesajlasDugmesi(b),
    b.durum === 'onaylandi' && el('div', { style: { marginTop: '12px' } }, [teslimKarti({ basvuru: b, kullanici })]),
    b.durum === 'reddedildi' && b.degerlendirme_notu && el('p', { class: 'metin-ikincil', text: `İlan sahibinin notu: ${b.degerlendirme_notu}` }),
    geriCek
  ]);
}

/** Başvuruya bağlı konuşmayı açar (başvuru oluşunca konuşma otomatik açılır). */
function mesajlasDugmesi(b) {
  const dugme = el('button', { class: 'btn btn-cerceve', type: 'button', style: { marginTop: '8px' } }, [ikon('mesaj'), 'Mesajlaş']);
  dugme.addEventListener('click', () => butonBekle(dugme, async () => {
    try {
      const konusma = liste(await apiGet('/api/conversations')).find((c) => c.basvuru_id === b.id);
      if (konusma) window.location.href = `/mesajlar.html?id=${konusma.id}`;
      else toast('Bu başvuru için konuşma bulunamadı.', 'uyari');
    } catch (hata) {
      toast(hataMetni(hata), 'hata');
    }
  }));
  return dugme;
}

function yeniden(ad) {
  yuklendi.delete(ad);
  sekmeAc(ad, false);
}

// -----------------------------------------------------------------------------
// Gelen başvurular (ilan sahibi olarak)
// -----------------------------------------------------------------------------
async function gelenBasvurular() {
  const kap = panel('gelen');
  yukleniyorGoster(kap, 3, 'metin');
  try {
    const basvurular = liste(await apiGet('/api/applications/gelen'));
    if (!basvurular.length) {
      bosDurumGoster(kap, { baslik: 'Henüz başvuru gelmedi', aciklama: 'İlanlarına gelen başvurular burada görünür.' }, { metin: 'İlanlarım', href: '/ilanlarim.html' });
      return;
    }
    icerikDegistir(kap, el('div', { class: 'yigin', style: { gap: '16px' } }, basvurular.map(gelenKarti)));
  } catch (hata) {
    hataGoster(kap, hataMetni(hata), () => yeniden('gelen'));
  }
}

function bilgiSatiri(baslik, deger) {
  return deger ? el('p', { style: { margin: '2px 0' } }, [el('strong', { text: `${baslik}: ` }), deger]) : null;
}

const evetHayir = (d) => (d === true ? 'Evet' : (d === false ? 'Hayır' : null));

function gelenKarti(b) {
  const kisi = b.basvuran || {};
  const eylemler = [];
  if (b.durum === 'beklemede') {
    const onayla = el('button', { class: 'btn btn-ana', type: 'button', text: 'Onayla' });
    const reddet = el('button', { class: 'btn btn-tehlike', type: 'button', text: 'Reddet' });
    onayla.addEventListener('click', async () => {
      const tamam = await onayIste(`${kisi.ad || 'Başvuran'} onaylanırsa ilanın "rezerve" olur ve diğer bekleyen başvurular kapanır.`, { baslik: 'Başvuru onaylansın mı?', onayMetni: 'Onayla' });
      if (!tamam) return;
      await butonBekle(onayla, async () => {
        try {
          await apiPut(`/api/applications/${b.id}/onayla`);
          toast('Başvuru onaylandı.', 'basari');
          yeniden('gelen');
        } catch (hata) {
          toast(hataMetni(hata), 'hata');
        }
      });
    });
    reddet.addEventListener('click', () => redNotuIste(b, reddet));
    eylemler.push(onayla, reddet);
  }
  return el('article', { class: 'kart' }, [
    hayvanOzetSatiri(b.hayvan),
    el('div', { style: { marginBlock: '12px' } }, [etiketRozeti('basvuru_durum', b.durum, 'rozet-buyuk')]),
    el('h3', { style: { margin: '0 0 4px' } }, [
      kisi.id ? el('a', { href: `/profil.html?id=${encodeURIComponent(kisi.id)}`, text: kisi.ad || 'Başvuran' }) : (kisi.ad || 'Başvuran'),
      kisi.puan_sayisi > 0 && el('span', { class: 'puan-etiketi', text: ` ★ ${Number(kisi.puan_ortalamasi).toFixed(1)} (${kisi.puan_sayisi})` })
    ]),
    bilgiSatiri('Şehir', [kisi.sehir, kisi.ilce].filter(Boolean).join(', ')),
    bilgiSatiri('Ev tipi', b.ev_tipi),
    bilgiSatiri('Evde çocuk', evetHayir(b.evde_cocuk_var)),
    bilgiSatiri('Evde başka hayvan', evetHayir(b.evde_baska_hayvan_var)),
    bilgiSatiri('Telefon', kisi.telefon),
    el('p', { class: 'detay-metin', style: { whiteSpace: 'pre-wrap' }, text: b.aciklama }),
    bakimDeneyimi(kisi),
    el('p', { class: 'metin-ikincil metin-kucuk', text: `Başvuru: ${tarihFormatla(b.basvuru_tarihi)}` }),
    b.durum !== 'reddedildi' && !['geri_cekildi', 'ilan_kapandi'].includes(b.durum) && mesajlasDugmesi(b),
    b.durum === 'onaylandi' && el('div', { style: { marginTop: '12px' } }, [teslimKarti({ basvuru: b, kullanici })]),
    eylemler.length > 0 && el('div', { class: 'satir', style: { gap: '12px', flexWrap: 'wrap', marginTop: '8px' } }, eylemler)
  ]);
}

/** Başvuranın daha önce baktığı / PatiPortal'dan sahiplendiği hayvanlar (profilindeki bilgi). */
function bakimDeneyimi(kisi) {
  const liste = kisi.deneyimler || [];
  if (!liste.length) {
    return kisi.onceden_hayvan_bakti === false
      ? el('p', { class: 'metin-ikincil metin-kucuk', text: 'Daha önce hayvan bakmadığını belirtmiş.' })
      : null;
  }
  return el('div', { class: 'deneyim-ozet' }, [
    el('strong', { text: 'Hayvan bakım deneyimi' }),
    el('ul', { class: 'liste-yalin' }, liste.map(deneyimSatiri)),
    kisi.id && el('a', { class: 'baglanti metin-kucuk', href: `/profil.html?id=${encodeURIComponent(kisi.id)}`, text: 'Profilini gör' })
  ]);
}

function redNotuIste(b, dugme) {
  const not = el('textarea', { rows: '3', maxlength: '1000', 'aria-label': 'Ret notu (isteğe bağlı)', placeholder: 'İstersen başvurana kısa bir not bırak.' });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const gonder = el('button', { class: 'btn btn-tehlike-dolu', type: 'button', text: 'Reddet' });
  const modal = modalAc([el('p', { text: 'Başvuru reddedilecek. Not isteğe bağlıdır.' }), el('div', { class: 'form-alan' }, [not])], { baslik: 'Başvuru reddedilsin mi?', alt: [iptal, gonder] });
  iptal.addEventListener('click', () => modal.kapat());
  gonder.addEventListener('click', async () => {
    await butonBekle(gonder, async () => {
      try {
        const metin = not.value.trim();
        await apiPut(`/api/applications/${b.id}/reddet`, metin ? { degerlendirme_notu: metin } : {});
        modal.kapat();
        toast('Başvuru reddedildi.', 'basari');
        yeniden('gelen');
      } catch (hata) {
        toast(hataMetni(hata), 'hata');
      }
    });
  });
  dugme.blur();
}

// -----------------------------------------------------------------------------
// Sahiplendirmeler (verdiklerim ve sahiplendiklerim)
// -----------------------------------------------------------------------------
async function sahiplendiklerim() {
  const kap = panel('sahiplendiklerim');
  yukleniyorGoster(kap, 3, 'metin');
  try {
    const kayitlar = liste(await apiGet('/api/adoptions/me'));
    if (!kayitlar.length) {
      bosDurumGoster(kap, { baslik: 'Henüz tamamlanan sahiplendirme yok', aciklama: 'Teslim iki tarafın onayıyla tamamlanınca burada görünür.' });
      return;
    }
    icerikDegistir(kap, el('div', { class: 'yigin', style: { gap: '16px' } }, kayitlar.map((k) => {
      const yeniSahibim = k.yeni_sahip?.id === kullanici.id;
      return el('article', { class: 'kart' }, [
        hayvanOzetSatiri(k.hayvan),
        el('p', { style: { marginTop: '12px' }, text: yeniSahibim ? `Veren: ${k.veren?.ad || '—'}` : `Yeni sahibi: ${k.yeni_sahip?.ad || '—'}` }),
        yeniSahibim && k.asi_karnesi && asiKarnesiKutusu(k),
        k.durum === 'tamamlandi'
          ? tamamlandiGorunumu(k, kullanici)
          : el('p', { class: 'metin-ikincil', text: 'Teslim onayı bekleniyor. Karşı taraf da onaylayınca tamamlanır; onayı mesajlaşma ekranındaki teslim kartından verebilirsin.' })
      ]);
    })));
  } catch (hata) {
    hataGoster(kap, hataMetni(hata), () => yeniden('sahiplendiklerim'));
  }
}

/** Sahiplendirme kaydıyla gelen aşı karnesi (açılır kutu). Kayıt yoksa null. */
function asiKarnesiKutusu(k) {
  const tablo = asiKarnesiTablosu(k.hayvan?.ad || 'Hayvan', k.asi_karnesi);
  if (!tablo) return null;
  return el('details', { style: { margin: '12px 0' } }, [
    el('summary', { style: { cursor: 'pointer', fontWeight: '600' }, text: 'Aşı karnesi' }),
    el('div', { style: { marginTop: '8px' } }, [tablo])
  ]);
}

// -----------------------------------------------------------------------------
// Profil
// -----------------------------------------------------------------------------
function profilCiz() {
  const kap = panel('profil');
  const k = kullanici;
  const sehir = el('select', { id: 'p_sehir', name: 'sehir' }, [el('option', { value: '', text: 'Şehir seçin' }), ...SEHIRLER.map((s) => el('option', { value: s, text: s }))]);
  sehir.value = k.sehir || '';
  const gorunurluk = el('select', { id: 'p_tel_gor', name: 'telefon_gorunurluk' }, ['onaydan_sonra', 'gizli'].map((d) => el('option', { value: d, text: etiket('telefon_gorunurluk', d) })));
  gorunurluk.value = k.telefon_gorunurluk || 'onaydan_sonra';

  const form = el('form', { novalidate: true }, [
    el('div', { class: 'form-alan' }, [el('label', { for: 'p_ad', text: 'Ad soyad' }), el('input', { id: 'p_ad', name: 'ad_soyad', type: 'text', maxlength: '80', value: k.ad_soyad || '', required: true })]),
    el('div', { class: 'form-alan' }, [
      el('label', { for: 'p_email', text: 'E-posta' }),
      el('input', { id: 'p_email', type: 'email', value: k.email || '', readonly: true }),
      el('p', { class: 'form-yardim', text: k.eposta_dogrulandi ? 'Doğrulanmış' : 'Henüz doğrulanmadı' })
    ]),
    el('div', { class: 'form-alan' }, [el('label', { for: 'p_tel', text: 'Telefon' }), el('input', { id: 'p_tel', name: 'telefon', type: 'tel', maxlength: '20', value: k.telefon || '', placeholder: '05xx xxx xx xx' })]),
    el('div', { class: 'form-alan' }, [
      el('label', { for: 'p_tel_gor', text: 'Telefonum ne zaman paylaşılsın?' }), gorunurluk,
      el('p', { class: 'form-yardim', text: 'Telefon yalnızca onaylanmış bir başvuruda ve bu ayar izin verirse karşı tarafa gösterilir.' })
    ]),
    el('div', { class: 'form-alan' }, [el('label', { for: 'p_sehir', text: 'Şehir' }), sehir]),
    el('div', { class: 'form-alan' }, [el('label', { for: 'p_ilce', text: 'İlçe' }), el('input', { id: 'p_ilce', name: 'ilce', type: 'text', maxlength: '50', value: k.ilce || '' })]),
    el('div', { class: 'form-alan' }, [el('label', { for: 'p_hakkinda', text: 'Hakkımda' }), el('textarea', { id: 'p_hakkinda', name: 'hakkinda', rows: '4', maxlength: '1000', text: k.hakkinda || '', placeholder: 'Kısa bir tanıtım; ilan sahipleri başvurunu değerlendirirken görür.' })]),
    el('div', { class: 'form-alan' }, [
      el('label', { class: 'secim-kutusu' }, [el('input', { type: 'checkbox', name: 'onceden_hayvan_bakti', checked: !!k.onceden_hayvan_bakti }), ' Daha önce hayvan baktım']),
      el('p', { class: 'form-yardim', text: 'Deneyim eklediğinde bu kutu otomatik işaretlenir; başvuranı değerlendiren ilan sahipleri bunu görür.' })
    ]),
    el('button', { class: 'btn btn-ana', type: 'submit', text: 'Profili kaydet' })
  ]);
  form.addEventListener('submit', async (olay) => {
    olay.preventDefault();
    formHatalariniTemizle(form);
    const v = form.elements;
    const hatalar = {};
    if (v.ad_soyad.value.trim().length < 2) hatalar.ad_soyad = 'Ad soyad en az 2 karakter olmalı.';
    if (v.telefon.value.trim() && !telefonGecerliMi(v.telefon.value)) hatalar.telefon = 'Geçerli bir cep telefonu girin.';
    if (Object.keys(hatalar).length) {
      formHatalariniGoster(form, hatalar);
      return;
    }
    await butonBekle(form.querySelector('[type="submit"]'), async () => {
      try {
        kullanici = await apiPut('/api/users/me', {
          ad_soyad: v.ad_soyad.value.trim(),
          telefon: v.telefon.value.trim() || null,
          telefon_gorunurluk: v.telefon_gorunurluk.value,
          sehir: v.sehir.value || null,
          ilce: v.ilce.value.trim() || null,
          hakkinda: v.hakkinda.value.trim() || null,
          onceden_hayvan_bakti: v.onceden_hayvan_bakti.checked
        });
        oturumOnbelleginiTemizle();
        toast('Profilin güncellendi.', 'basari');
      } catch (hata) {
        if (hata instanceof ApiHatasi && hata.durum === 400) formHatalariniGoster(form, hata.alanlar, Object.keys(hata.alanlar).length ? '' : hata.message);
        else formHatalariniGoster(form, {}, hataMetni(hata));
      }
    });
  });

  icerikDegistir(kap, [
    fotoKarti(),
    el('div', { class: 'kart', style: { marginBottom: '16px' } }, [el('h2', { text: 'Profil bilgileri' }), form]),
    deneyimKarti(),
    engellenenKarti(),
    sifreKarti(),
    hesapSilKarti()
  ]);
}

function sifreKarti() {
  const form = el('form', { novalidate: true }, [
    el('div', { class: 'form-alan' }, [el('label', { for: 's_mevcut', text: 'Mevcut şifre' }), el('input', { id: 's_mevcut', name: 'mevcut_sifre', type: 'password', autocomplete: 'current-password', required: true })]),
    el('div', { class: 'form-alan' }, [el('label', { for: 's_yeni', text: 'Yeni şifre (en az 8 karakter, harf ve rakam içermeli)' }), el('input', { id: 's_yeni', name: 'yeni_sifre', type: 'password', autocomplete: 'new-password', required: true })]),
    el('button', { class: 'btn btn-cerceve', type: 'submit', text: 'Şifreyi değiştir' })
  ]);
  form.addEventListener('submit', async (olay) => {
    olay.preventDefault();
    formHatalariniTemizle(form);
    const yeniSifreHatasi = sifreHatasi(form.elements.yeni_sifre.value);
    if (yeniSifreHatasi) {
      formHatalariniGoster(form, { yeni_sifre: yeniSifreHatasi });
      return;
    }
    await butonBekle(form.querySelector('[type="submit"]'), async () => {
      try {
        await apiPut('/api/auth/password', { mevcut_sifre: form.elements.mevcut_sifre.value, yeni_sifre: form.elements.yeni_sifre.value });
        form.reset();
        toast('Şifren değiştirildi.', 'basari');
      } catch (hata) {
        if (hata instanceof ApiHatasi && hata.durum === 400) formHatalariniGoster(form, hata.alanlar, Object.keys(hata.alanlar).length ? '' : hata.message);
        else formHatalariniGoster(form, {}, hataMetni(hata));
      }
    });
  });
  return el('div', { class: 'kart', style: { marginBottom: '16px' } }, [el('h2', { text: 'Şifre' }), form]);
}

function hesapSilKarti() {
  const sil = el('button', { class: 'btn btn-tehlike', type: 'button', text: 'Hesabımı kapat' });
  sil.addEventListener('click', async () => {
    const onay = await onayIste('Açık ilanların kapatılır, bekleyen başvuruların geri çekilir. Bağlı kayıtların varsa hesabın anonimleştirilir, yoksa kalıcı silinir.', {
      baslik: 'Hesabın kapatılsın mı?', onayMetni: 'Hesabı kapat', tehlike: true, uyari: 'Bu işlem geri alınamaz.'
    });
    if (!onay) return;
    await butonBekle(sil, async () => {
      try {
        await apiDelete('/api/users/me');
        toast('Hesabın kapatıldı.', 'basari');
        await cikisYap().catch(() => { window.location.href = '/index.html'; });
      } catch (hata) {
        toast(hataMetni(hata), 'hata', 7000);
      }
    });
  });
  return el('div', { class: 'kart' }, [
    el('h2', { text: 'Hesabı kapat (KVKK)' }),
    el('p', { class: 'metin-ikincil', text: 'Kişisel verilerini silmek istersen hesabını kapatabilirsin.' }),
    sil
  ]);
}

// -----------------------------------------------------------------------------
// Profil fotoğrafı: POST/DELETE /api/users/me/profil-foto (alan: fotograf)
// -----------------------------------------------------------------------------
function fotoKarti() {
  const resim = el('img', { src: kullanici.profil_foto_url || FOTOGRAF_YOK_KUCUK, alt: 'Profil fotoğrafın', width: '96', height: '96', style: { width: '96px', height: '96px', borderRadius: '50%', objectFit: 'cover' } });
  const girdi = el('input', { type: 'file', accept: 'image/*', 'aria-label': 'Profil fotoğrafı seç', hidden: true });
  const sec = el('button', { class: 'btn btn-cerceve', type: 'button', text: kullanici.profil_foto_url ? 'Fotoğrafı değiştir' : 'Fotoğraf ekle' });
  const kaldir = el('button', { class: 'btn btn-tehlike', type: 'button', text: 'Kaldır', hidden: !kullanici.profil_foto_url });
  sec.addEventListener('click', () => girdi.click());
  girdi.addEventListener('change', async () => {
    const dosya = girdi.files?.[0];
    girdi.value = '';
    if (!dosya) return;
    await butonBekle(sec, async () => {
      try {
        const veri = new FormData();
        veri.append('fotograf', await fotografKucult(dosya), 'profil.jpg');
        const yeni = await apiUpload('/api/users/me/profil-foto', veri);
        kullanici = { ...kullanici, profil_foto_url: yeni?.profil_foto_url || kullanici.profil_foto_url };
        resim.src = `${kullanici.profil_foto_url}?v=${Date.now()}`;
        sec.textContent = 'Fotoğrafı değiştir';
        kaldir.hidden = false;
        oturumOnbelleginiTemizle();
        toast('Profil fotoğrafın güncellendi.', 'basari');
      } catch (hata) {
        toast(hataMetni(hata), 'hata', 6000);
      }
    });
  });
  kaldir.addEventListener('click', () => butonBekle(kaldir, async () => {
    try {
      await apiDelete('/api/users/me/profil-foto');
      kullanici = { ...kullanici, profil_foto_url: null };
      resim.src = FOTOGRAF_YOK_KUCUK;
      sec.textContent = 'Fotoğraf ekle';
      kaldir.hidden = true;
      oturumOnbelleginiTemizle();
      toast('Profil fotoğrafın kaldırıldı.', 'basari');
    } catch (hata) {
      toast(hataMetni(hata), 'hata');
    }
  }));
  return el('div', { class: 'kart', style: { marginBottom: '16px' } }, [
    el('h2', { text: 'Profil fotoğrafı' }),
    el('div', { class: 'satir', style: { gap: '16px', alignItems: 'center', flexWrap: 'wrap' } }, [resim, el('div', { class: 'satir', style: { gap: '8px', flexWrap: 'wrap' } }, [sec, kaldir]), girdi])
  ]);
}

// -----------------------------------------------------------------------------
// Bakım deneyimleri: POST/DELETE /api/users/me/deneyimler
// -----------------------------------------------------------------------------
function deneyimKarti() {
  const kap = el('div');
  const liste = el('div');
  const formKap = el('div');
  let turler = [];

  async function yenile() {
    try {
      kullanici = await mevcutKullanici({ yenile: true });
    } catch {
      // eski liste gösterilmeye devam eder
    }
    listeyiCiz();
  }

  function listeyiCiz() {
    const d = kullanici.deneyimler || [];
    if (!d.length) {
      icerikDegistir(liste, el('p', { class: 'metin-ikincil', text: 'Henüz deneyim eklemedin.' }));
      return;
    }
    icerikDegistir(liste, el('ul', { class: 'liste-yalin' }, d.map((x) => {
      const sil = el('button', { class: 'btn btn-tehlike', type: 'button' }, [ikon('cop'), 'Sil', el('span', { class: 'gizli-erisim', text: `: ${x.tur || 'deneyim'}` })]);
      sil.addEventListener('click', async () => {
        if (!(await onayIste('Bu deneyim kaydı silinecek.', { baslik: 'Deneyim silinsin mi?', onayMetni: 'Sil', tehlike: true }))) return;
        await butonBekle(sil, async () => {
          try {
            await apiDelete(`/api/users/me/deneyimler/${x.id}`);
            toast('Deneyim silindi.', 'basari');
            await yenile();
          } catch (hata) {
            toast(hataMetni(hata), 'hata');
          }
        });
      });
      return el('li', { class: 'satir', style: { justifyContent: 'space-between', gap: '8px', padding: '6px 0', alignItems: 'center' } }, [
        el('span', {}, [el('strong', { text: x.tur || 'Hayvan' }), ` · ${x.sure_metni || `${x.sure_ay} ay`}${x.hala_yaninda ? ' · hâlâ yanında' : ''}`, x.aciklama && el('span', { class: 'metin-ikincil', text: ` – ${x.aciklama}` })]),
        sil
      ]);
    })));
  }

  function formuCiz() {
    const tur = el('select', { id: 'd_tur', name: 'tur' }, [
      el('option', { value: '', text: 'Tür seçin' }),
      ...turler.map((t) => el('option', { value: t.id, text: t.ad })),
      el('option', { value: 'diger', text: 'Diğer' })
    ]);
    const diger = el('input', { id: 'd_diger', name: 'diger_tur', type: 'text', maxlength: '30', placeholder: 'Örn. Hamster' });
    const digerAlan = el('div', { class: 'form-alan', hidden: true }, [el('label', { for: 'd_diger', text: 'Hangi hayvan?' }), diger]);
    tur.addEventListener('change', () => { digerAlan.hidden = tur.value !== 'diger'; });
    const form = el('form', { novalidate: true, style: { marginTop: '12px' } }, [
      el('div', { class: 'form-alan' }, [el('label', { for: 'd_tur', text: 'Tür' }), tur]),
      digerAlan,
      el('div', { class: 'form-satir' }, [
        el('div', { class: 'form-alan' }, [el('label', { for: 'd_yil', text: 'Kaç yıl baktın?' }), el('input', { id: 'd_yil', name: 'yil', type: 'number', min: '0', max: '50', step: '1', value: '0' })]),
        el('div', { class: 'form-alan' }, [el('label', { for: 'd_ay', text: 'Ek ay' }), el('input', { id: 'd_ay', name: 'ay', type: 'number', min: '0', max: '11', step: '1', value: '0' })])
      ]),
      el('div', { class: 'form-alan' }, [el('label', { class: 'secim-kutusu' }, [el('input', { type: 'checkbox', name: 'hala_yaninda' }), ' Hâlâ yanımda'])]),
      el('div', { class: 'form-alan' }, [el('label', { for: 'd_aciklama', text: 'Not (isteğe bağlı)' }), el('input', { id: 'd_aciklama', name: 'aciklama', type: 'text', maxlength: '300' })]),
      el('button', { class: 'btn btn-cerceve', type: 'submit', text: 'Deneyim ekle' })
    ]);
    form.addEventListener('submit', async (olay) => {
      olay.preventDefault();
      formHatalariniTemizle(form);
      const v = form.elements;
      const hatalar = {};
      const sureAy = (Number(v.yil.value) || 0) * 12 + (Number(v.ay.value) || 0);
      if (!v.tur.value) hatalar.tur = 'Bir tür seç.';
      if (v.tur.value === 'diger' && v.diger_tur.value.trim().length < 2) hatalar.diger_tur = 'Hayvanın adını yaz.';
      if (sureAy < 1) hatalar.yil = 'Süre en az 1 ay olmalı.';
      if (Object.keys(hatalar).length) {
        formHatalariniGoster(form, hatalar);
        return;
      }
      const govde = {
        sure_ay: sureAy,
        hala_yaninda: v.hala_yaninda.checked,
        ...(v.tur.value === 'diger' ? { diger_tur: v.diger_tur.value.trim() } : { hayvan_turu_id: Number(v.tur.value) }),
        ...(v.aciklama.value.trim() ? { aciklama: v.aciklama.value.trim() } : {})
      };
      await butonBekle(form.querySelector('[type="submit"]'), async () => {
        try {
          await apiPost('/api/users/me/deneyimler', govde);
          form.reset();
          digerAlan.hidden = true;
          toast('Deneyim eklendi.', 'basari');
          await yenile();
          const kutu = document.querySelector('#panel-profil input[name="onceden_hayvan_bakti"]');
          if (kutu) kutu.checked = true;
        } catch (hata) {
          if (hata instanceof ApiHatasi && hata.durum === 400 && Object.keys(hata.alanlar).length) formHatalariniGoster(form, hata.alanlar, '');
          else formHatalariniGoster(form, {}, hataMetni(hata));
        }
      });
    });
    icerikDegistir(formKap, [el('h3', { class: 'alt-baslik', text: 'Deneyim ekle' }), form]);
  }

  listeyiCiz();
  hayvanTurleriniGetir().then((t) => { turler = t; formuCiz(); }).catch(() => formuCiz());
  icerikDegistir(kap, el('div', { class: 'kart', style: { marginBottom: '16px' } }, [
    el('h2', { text: 'Hayvan bakım deneyimi' }),
    el('p', { class: 'metin-ikincil', text: 'Daha önce baktığın hayvanlar profilinde görünür; ilan sahipleri başvurunu değerlendirirken bakar.' }),
    liste,
    formKap
  ]));
  return kap;
}

// -----------------------------------------------------------------------------
// Engellenen kullanıcılar: GET /api/users/me/engeller, DELETE /api/users/<id>/engelle
// -----------------------------------------------------------------------------
function engellenenKarti() {
  const liste = el('div');
  async function yukle() {
    yukleniyorGoster(liste, 1, 'metin');
    try {
      const kisiler = liste_(await apiGet('/api/users/me/engeller'));
      if (!kisiler.length) {
        icerikDegistir(liste, el('p', { class: 'metin-ikincil', text: 'Kimseyi engellemedin.' }));
        return;
      }
      icerikDegistir(liste, el('ul', { class: 'liste-yalin' }, kisiler.map((k) => {
        const kaldir = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Engeli kaldır' });
        kaldir.addEventListener('click', () => butonBekle(kaldir, async () => {
          try {
            await apiDelete(`/api/users/${k.id}/engelle`);
            toast(`${k.ad} için engel kaldırıldı.`, 'basari');
            yukle();
          } catch (hata) {
            toast(hataMetni(hata), 'hata');
          }
        }));
        return el('li', { class: 'satir', style: { justifyContent: 'space-between', gap: '8px', padding: '6px 0', alignItems: 'center' } }, [
          el('a', { href: `/profil.html?id=${encodeURIComponent(k.id)}`, text: k.ad }),
          kaldir
        ]);
      })));
    } catch (hata) {
      hataGoster(liste, hataMetni(hata), yukle);
    }
  }
  yukle();
  return el('div', { class: 'kart', style: { marginBottom: '16px' } }, [
    el('h2', { text: 'Engellediğin kullanıcılar' }),
    el('p', { class: 'metin-ikincil', text: 'Engellediğin kullanıcılar sana mesaj atamaz ve ilanlarına başvuramaz; sen de onlara yazamazsın.' }),
    liste
  ]);
}

const liste_ = (v) => (Array.isArray(v) ? v : (v?.kayitlar || []));
