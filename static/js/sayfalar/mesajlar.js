// =============================================================================
// sayfalar/mesajlar.js – Konuşma listesi, sohbet, buluşma önerileri ve teslim kartı
//   GET  /api/conversations                      PUT  /api/conversations/<id>/okundu
//   GET  /api/conversations/<id>/messages        POST /api/conversations/<id>/messages
//   POST /api/conversations/<id>/bulusma         PUT  /api/bulusmalar/<id>/kabul|reddet|iptal
//   GET/POST /api/conversations/<id>/teslim       (buluşma kabul edilince "Teslim ettim / aldım")
// Yeni mesajlar için açık sohbet 8 sn'de bir yoklanır (gerçek zamanlı bağlantı yok).
// =============================================================================
import { el, ikon, icerikDegistir, sayiParametresi } from '../dom.js';
import { apiGet, apiPost, apiPut, sayfaliYanit, ApiHatasi } from '../api.js';
import { girisGerekli } from '../auth.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir, okunmamisSayilariniYenile } from '../layout.js';
import {
  yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, toast, modalAc, butonBekle, etiketRozeti,
  tarihSaatFormatla, sunucuZamaniYerel, formHatalariniTemizle
} from '../ui.js';
import { FOTOGRAF_YOK_KUCUK, kapakUrl } from '../kartlar.js';
import { sikayetBaglantisi } from '../sikayet.js';

// Akıllı yoklama: sohbet açıkken yalnızca "son gördüğümden sonra yeni mesaj var mı?" diye sorulur.
const YOKLAMA_HIZLI_MS = 2000;     // sohbet etkinken
const YOKLAMA_YAVAS_MS = 5000;     // uzun süre mesaj gelmediyse
const YOKLAMA_ARKA_PLAN_MS = 15000; // sekme arka plandayken
const YOKLAMA_HATA_MS = 10000;     // hata / hız sınırı sonrası
const LISTE_YENILEME_MS = 4000;    // konuşma listesi, sekme görünürken
const LISTE_ARKA_PLAN_MS = 20000;  // konuşma listesi, sekme arka plandayken
const YAZIYOR_BILDIRIM_MS = 3000;  // yazarken en sık bu aralıkla "yazıyor" bildirilir
const YAVASLAMA_ESIGI = 30;        // bu kadar boş yoklamadan sonra yavaşla (~1 dk)
const liste = document.getElementById('konusma-listesi');
const pencere = document.getElementById('pencere');
const listeKap = document.getElementById('liste-kap');

let ben = null;
let konusmalar = [];
let seciliId = sayiParametresi('id');
let yoklama = null;
let sohbetNo = 0;

ustMenuyuYerlestir();
altBilgiyiYerlestir();
baslat();

async function baslat() {
  ben = await girisGerekli().catch(() => null);
  if (!ben) return;
  window.addEventListener('popstate', () => { seciliId = sayiParametresi('id'); goster(); });
  await listeyiYukle();
  goster();
  listeDongusunuBaslat();
}

/** Konuşma listesi: görünürken sık, arka plandayken seyrek yenilenir; sekmeye dönünce hemen. */
function listeDongusunuBaslat() {
  let zamanlayici = null;
  const planla = () => {
    clearTimeout(zamanlayici);
    zamanlayici = setTimeout(async () => {
      await listeyiYukle(true);
      planla();
    }, document.visibilityState === 'visible' ? LISTE_YENILEME_MS : LISTE_ARKA_PLAN_MS);
  };
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') listeyiYukle(true).then(planla);
    else planla();
  });
  planla();
}

// -----------------------------------------------------------------------------
// Liste
// -----------------------------------------------------------------------------
async function listeyiYukle(sessiz = false) {
  if (!sessiz) yukleniyorGoster(liste, 3, 'liste');
  try {
    const onceki = JSON.stringify(konusmalar);
    konusmalar = await apiGet('/api/conversations');
    if (!Array.isArray(konusmalar)) konusmalar = konusmalar?.kayitlar || [];
    // Sessiz yenilemede değişiklik yoksa listeyi yeniden çizme (odak ve tıklama bozulmasın)
    if (sessiz && JSON.stringify(konusmalar) === onceki) return;
    listeyiCiz();
  } catch (hata) {
    if (!sessiz) hataGoster(liste, hataMetni(hata), () => listeyiYukle());
  }
}

function listeyiCiz() {
  if (!konusmalar.length) {
    bosDurumGoster(liste, { baslik: 'Henüz konuşman yok', aciklama: 'Bir ilana başvurduğunda ya da sana başvuru geldiğinde konuşma otomatik açılır.' }, { metin: 'Hayvanlara göz at', href: '/hayvanlar.html' });
    return;
  }
  const sirali = [...konusmalar].sort((a, b) => String(b.son_mesaj_tarihi || b.olusturma_tarihi).localeCompare(String(a.son_mesaj_tarihi || a.olusturma_tarihi)));
  icerikDegistir(liste, el('ul', { class: 'sohbet-liste' }, sirali.map((k) => el('li', {}, [
    el('button', {
      class: 'sohbet-oge', type: 'button', 'aria-current': k.id === seciliId ? 'true' : null,
      onClick: () => sec(k.id)
    }, [
      el('img', { src: k.destek ? '/static/img/favicon.svg' : (kapakUrl(k.hayvan) || FOTOGRAF_YOK_KUCUK), alt: '' }),
      el('div', { class: 'sohbet-oge-metin' }, [
        el('strong', { text: k.karsi_taraf?.ad || 'Kullanıcı' }),
        el('span', { text: `${k.destek ? 'İletişim · PatiPortal' : (k.hayvan?.ad || '')}${k.kapanma_tarihi ? ' · kapandı' : ''}` })
      ]),
      k.okunmamis > 0 && el('span', { class: 'menu-rozeti', text: String(k.okunmamis), 'aria-label': `${k.okunmamis} okunmamış mesaj` })
    ])
  ]))));
}

function sec(id) {
  seciliId = id;
  window.history.pushState(null, '', `?id=${id}`);
  goster();
}

/** Mobilde seçili sohbet varsa yalnızca sohbet, yoksa yalnızca liste görünür. */
function goster() {
  const mobil = window.matchMedia('(max-width: 899px)').matches;
  const var_ = seciliId !== null;
  pencere.hidden = !var_;
  listeKap.hidden = mobil && var_;
  listeyiCiz();
  if (var_) sohbetiAc(seciliId);
  else {
    sohbetNo++;
    clearTimeout(yoklama);
    if (!mobil && konusmalar.length) sec(konusmalar[0].id);
  }
}

// -----------------------------------------------------------------------------
// Sohbet
// -----------------------------------------------------------------------------
async function sohbetiAc(id) {
  const no = ++sohbetNo;
  clearTimeout(yoklama);
  const konusma = konusmalar.find((k) => k.id === id);
  if (!konusma) {
    icerikDegistir(pencere, el('div', { style: { padding: '24px' } }, [el('p', { text: 'Bu konuşma bulunamadı.' }), el('a', { class: 'baglanti', href: '/mesajlar.html', text: 'Mesajlara dön' })]));
    return;
  }

  const mesajKabi = el('div', { class: 'sohbet-mesajlar', role: 'log', 'aria-live': 'polite', 'aria-label': 'Mesajlar' });
  const ekKabi = el('div');
  const yaziyorGostergesi = el('div', { class: 'sohbet-yaziyor', role: 'status', 'aria-live': 'polite', hidden: true });
  const kapali = !!konusma.kapanma_tarihi;
  const metin = el('textarea', { rows: '1', maxlength: '1000', 'aria-label': 'Mesajın', placeholder: kapali ? 'Bu konuşma kapandı' : 'Mesaj yaz…', disabled: kapali });
  const gonder = el('button', { class: 'btn btn-ana', type: 'submit', text: 'Gönder', disabled: kapali });
  const bulusma = !konusma.destek && el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Buluşma öner', disabled: kapali });
  const form = el('form', { class: 'sohbet-form', novalidate: true }, [metin, bulusma, gonder]);
  const geri = el('a', { class: 'btn btn-ikon btn-sade sohbet-geri', href: '/mesajlar.html', 'aria-label': 'Konuşmalara dön' }, ['←']);
  geri.addEventListener('click', (olay) => { olay.preventDefault(); seciliId = null; window.history.pushState(null, '', '/mesajlar.html'); goster(); });

  icerikDegistir(pencere, [
    el('div', { class: 'sohbet-baslik' }, [
      geri,
      el('div', {}, [
        el('h2', {}, [el('a', { href: `/profil.html?id=${encodeURIComponent(konusma.karsi_taraf?.id)}`, text: konusma.karsi_taraf?.ad || 'Kullanıcı' })]),
        el('p', {}, [
          konusma.destek
            ? 'İletişim · PatiPortal yönetimi'
            : el('a', { href: `/hayvan.html?id=${encodeURIComponent(konusma.hayvan?.id)}`, text: konusma.hayvan?.ad || 'İlan' }),
          kapali ? ' · konuşma kapandı' : ''
        ])
      ])
    ]),
    ekKabi,
    !konusma.destek && el('div', { class: 'sohbet-guvenlik', text: 'Güvenliğin için: para, ücret veya kapora gönderme; hayvanı kamuya açık bir yerde görmeden anlaşma yapma. Şüpheli bir durumu bildir.' }),
    mesajKabi,
    yaziyorGostergesi,
    form
  ]);

  // Teslim paneli: buluşma kabul edilince sohbetin üstünde "Teslim ettim / Teslim aldım" düğmesi
  const teslimYenile = () => {
    if (konusma.destek) return;
    teslimPaneli(id, ekKabi, () => no === sohbetNo, async () => {
      await listeyiYukle(true);
      okunmamisSayilariniYenile();
      if (no === sohbetNo) sohbetiAc(id); // konuşma kapanmış olabilir: yeniden çiz
    });
  };

  let sonId = 0;
  let bulusmaImzasi = null; // buluşma kartlarının durumu; değişirse sohbet yeniden çizilir
  async function mesajlariYukle(ilk = false) {
    try {
      let s = sayfaliYanit(await apiGet(`/api/conversations/${id}/messages`, { sayfa: 1, limit: 100 }));
      if (s.sayfa_sayisi > 1) s = sayfaliYanit(await apiGet(`/api/conversations/${id}/messages`, { sayfa: s.sayfa_sayisi, limit: 100 }));
      if (no !== sohbetNo) return;
      const yeniSon = s.kayitlar.length ? s.kayitlar[s.kayitlar.length - 1].id : 0;
      if (!ilk && yeniSon === sonId && !s.kayitlar.some((m) => m.bulusma)) return;
      const altta = mesajKabi.scrollHeight - mesajKabi.scrollTop - mesajKabi.clientHeight < 80;
      sonId = yeniSon;
      bulusmaImzasi = null; // bir sonraki yoklama yeni bir başlangıç değeri alır
      teslimYenile(); // buluşma kabul edildiyse teslim düğmesi çıksın
      icerikDegistir(mesajKabi, s.kayitlar.length ? s.kayitlar.map((m) => mesajOgesi(m, () => mesajlariYukle(true))) : el('p', { class: 'metin-ikincil sohbet-bos', style: { textAlign: 'center' }, text: 'Henüz mesaj yok. İlk mesajı sen yaz.' }));
      if (ilk || altta) mesajKabi.scrollTop = mesajKabi.scrollHeight;
      if (s.kayitlar.some((m) => m.gonderen_id !== ben.id && m.gonderen_id !== null && !m.okundu)) {
        apiPut(`/api/conversations/${id}/okundu`).then(() => { listeyiYukle(true); okunmamisSayilariniYenile(); }).catch(() => {});
      }
    } catch (hata) {
      if (ilk && no === sohbetNo) icerikDegistir(mesajKabi, el('p', { class: 'form-hata', role: 'alert', text: hataMetni(hata) }));
    }
  }

  const karsiAd = konusma.karsi_taraf?.ad || 'Karşı taraf';
  function yaziyorGoster(goster) {
    if (goster === !yaziyorGostergesi.hidden) return;
    if (goster) {
      icerikDegistir(yaziyorGostergesi, [
        `${karsiAd} yazıyor`,
        el('span', { class: 'yaziyor-noktalar', 'aria-hidden': 'true' }, [el('span'), el('span'), el('span')])
      ]);
      const altta = mesajKabi.scrollHeight - mesajKabi.scrollTop - mesajKabi.clientHeight < 80;
      yaziyorGostergesi.hidden = false;
      if (altta) mesajKabi.scrollTop = mesajKabi.scrollHeight;
    } else {
      yaziyorGostergesi.hidden = true;
    }
  }

  // Ben yazarken karşı tarafa haber ver (en sık 3 sn'de bir; hata olursa sessizce geç)
  let sonYaziyorBildirimi = 0;
  metin.addEventListener('input', () => {
    if (kapali || !metin.value.trim()) return;
    const simdi = Date.now();
    if (simdi - sonYaziyorBildirimi < YAZIYOR_BILDIRIM_MS) return;
    sonYaziyorBildirimi = simdi;
    apiPost(`/api/conversations/${id}/yaziyor`, {}).catch(() => {});
  });

  let kontrolde = false;
  let bosSayac = 0;
  /** Yeni mesajları sorar ve sohbetin sonuna ekler. Bir değişiklik olduysa true döner. */
  async function yeniKontrol(altaKaydir = false) {
    if (kontrolde) return false;
    kontrolde = true;
    try {
      const s = await apiGet(`/api/conversations/${id}/messages`, { sonra_id: sonId });
      if (no !== sohbetNo) return false;

      yaziyorGoster(!!s.karsi_yaziyor);

      const imza = JSON.stringify(s.bulusmalar || {});
      if (bulusmaImzasi === null) bulusmaImzasi = imza; // ilk yoklama: başlangıç değeri
      else if (imza !== bulusmaImzasi) { // bir buluşma kartının durumu değişti
        kontrolde = false;
        await mesajlariYukle(true);
        return true;
      }

      if (!s.kayitlar.length) return !!s.karsi_yaziyor; // yazıyorsa yoklama hızlı kalır
      const altta = mesajKabi.scrollHeight - mesajKabi.scrollTop - mesajKabi.clientHeight < 80;
      mesajKabi.querySelector('.sohbet-bos')?.remove();
      s.kayitlar.forEach((m) => mesajKabi.append(mesajOgesi(m, () => mesajlariYukle(true))));
      sonId = s.son_id;
      if (s.kayitlar.some((m) => m.tur === 'sistem')) teslimYenile(); // ör. karşı taraf teslimi onayladı
      if (altaKaydir || altta) mesajKabi.scrollTop = mesajKabi.scrollHeight;
      if (s.kayitlar.some((m) => m.gonderen_id !== ben.id && m.gonderen_id !== null && !m.okundu)) {
        apiPut(`/api/conversations/${id}/okundu`).then(() => { listeyiYukle(true); okunmamisSayilariniYenile(); }).catch(() => {});
      }
      if (s.devami_var) { kontrolde = false; await yeniKontrol(altaKaydir); }
      return true;
    } finally {
      kontrolde = false;
    }
  }

  function sonrakiGecikme() {
    if (document.visibilityState !== 'visible') return YOKLAMA_ARKA_PLAN_MS;
    return bosSayac >= YAVASLAMA_ESIGI ? YOKLAMA_YAVAS_MS : YOKLAMA_HIZLI_MS;
  }
  async function yoklamaDongusu() {
    if (no !== sohbetNo) return;
    let gecikme;
    try {
      bosSayac = (await yeniKontrol()) ? 0 : bosSayac + 1;
      gecikme = sonrakiGecikme();
    } catch (hata) {
      gecikme = YOKLAMA_HATA_MS;
    }
    if (no === sohbetNo) yoklama = setTimeout(yoklamaDongusu, gecikme);
  }
  // Sekmeye dönünce beklemeden hemen kontrol et
  const gorunurlukDegisti = () => {
    if (no !== sohbetNo) { document.removeEventListener('visibilitychange', gorunurlukDegisti); return; }
    if (document.visibilityState === 'visible') { bosSayac = 0; clearTimeout(yoklama); yoklamaDongusu(); }
  };
  document.addEventListener('visibilitychange', gorunurlukDegisti);

  form.addEventListener('submit', async (olay) => {
    olay.preventDefault();
    formHatalariniTemizle(form);
    const m = metin.value.trim();
    if (!m) return;
    await butonBekle(gonder, async () => {
      try {
        const yeni = await apiPost(`/api/conversations/${id}/messages`, { metin: m });
        metin.value = '';
        if (yeni?.uyari_var) toast('Mesajında telefon, IBAN veya ücret/kapora ifadesi var. Güvenliğin için kişisel veya ödeme bilgisi paylaşma.', 'uyari', 8000);
        bosSayac = 0;
        await yeniKontrol(true);
        listeyiYukle(true);
      } catch (hata) {
        toast(hata instanceof ApiHatasi && hata.durum === 403 ? `${hata.message} E-postanı doğrulamış olman gerekir.` : hataMetni(hata), 'hata', 7000);
      }
    });
  });
  metin.addEventListener('keydown', (olay) => {
    if (olay.key === 'Enter' && !olay.shiftKey) { olay.preventDefault(); form.requestSubmit(); }
  });
  if (bulusma) bulusma.addEventListener('click', () => bulusmaModali(id, () => mesajlariYukle(true)));

  await mesajlariYukle(true);
  yoklama = setTimeout(yoklamaDongusu, YOKLAMA_HIZLI_MS);
}

function mesajOgesi(m, yenile) {
  if (m.tur === 'sistem') return el('div', { class: 'balon balon-sistem', text: m.metin });
  if (m.tur === 'bulusma_onerisi' && m.bulusma) return bulusmaKarti(m, yenile);
  const benim = m.gonderen_id === ben.id;
  return el('div', { class: ['balon', benim && 'balon-ben'] }, [
    m.metin,
    m.uyari_var && el('div', { class: 'balon-uyari', text: 'Bu mesajda telefon, IBAN veya ücret/kapora ifadesi var. Dikkatli ol.' }),
    el('small', { text: sunucuZamaniYerel(m.tarih) }),
    !benim && sikayetBaglantisi('Bildir', { hedefTur: 'mesaj', hedefId: m.id, baslik: 'Mesajı bildir' })
  ]);
}

function bulusmaKarti(m, yenile) {
  const b = m.bulusma;
  const benOneren = b.oneren_id === ben.id;
  const islem = async (yol, dugme, mesaj) => {
    await butonBekle(dugme, async () => {
      try {
        await apiPut(`/api/bulusmalar/${b.id}/${yol}`);
        toast(mesaj, 'basari');
        yenile();
      } catch (hata) {
        toast(hataMetni(hata), 'hata');
      }
    });
  };
  const eylemler = [];
  if (b.durum === 'onerildi') {
    if (benOneren) {
      const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Öneriyi iptal et' });
      iptal.addEventListener('click', () => islem('iptal', iptal, 'Öneri iptal edildi.'));
      eylemler.push(iptal);
    } else {
      const kabul = el('button', { class: 'btn btn-ana', type: 'button', text: 'Kabul et' });
      const reddet = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Reddet' });
      kabul.addEventListener('click', () => islem('kabul', kabul, 'Buluşma kabul edildi.'));
      reddet.addEventListener('click', () => islem('reddet', reddet, 'Buluşma reddedildi.'));
      eylemler.push(kabul, reddet);
    }
  }
  return el('div', { class: 'bulusma-karti' }, [
    el('h3', {}, [benOneren ? 'Buluşma önerdin' : `${'Buluşma önerisi'}`]),
    el('p', { style: { margin: '2px 0' } }, [el('strong', { text: 'Zaman: ' }), tarihSaatFormatla(b.tarih_saat)]),
    el('p', { style: { margin: '2px 0' } }, [el('strong', { text: 'Yer: ' }), b.yer]),
    b.not_metni && el('p', { style: { margin: '2px 0' }, text: b.not_metni }),
    el('div', { style: { margin: '8px 0' } }, [etiketRozeti('bulusma_durum', b.durum)]),
    eylemler.length > 0 && el('div', { class: 'satir', style: { gap: '8px', flexWrap: 'wrap' } }, eylemler)
  ]);
}

function bulusmaModali(konusmaId, bitince) {
  const simdi = new Date(Date.now() + 60 * 60 * 1000);
  const yerel = new Date(simdi.getTime() - simdi.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  const tarih = el('input', { id: 'b_tarih', type: 'datetime-local', min: yerel, value: yerel, required: true });
  const yer = el('input', { id: 'b_yer', type: 'text', maxlength: '200', placeholder: 'Örn. Kent Parkı girişi', required: true });
  const not = el('textarea', { id: 'b_not', rows: '2', maxlength: '500', placeholder: 'Not (isteğe bağlı)' });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const gonder = el('button', { class: 'btn btn-ana', type: 'button', text: 'Öner' });
  const modal = modalAc([
    el('p', { text: 'Güvenliğin için kamuya açık, kalabalık bir yer seç.' }),
    el('div', { class: 'form-alan' }, [el('label', { for: 'b_tarih', text: 'Tarih ve saat' }), tarih]),
    el('div', { class: 'form-alan' }, [el('label', { for: 'b_yer', text: 'Yer' }), yer]),
    el('div', { class: 'form-alan' }, [el('label', { for: 'b_not', text: 'Not' }), not]),
    hata
  ], { baslik: 'Buluşma öner', alt: [iptal, gonder] });
  iptal.addEventListener('click', () => modal.kapat());
  gonder.addEventListener('click', async () => {
    if (!tarih.value || yer.value.trim().length < 2) {
      hata.textContent = 'Tarih, saat ve yer gerekli.';
      hata.hidden = false;
      return;
    }
    await butonBekle(gonder, async () => {
      try {
        await apiPost(`/api/conversations/${konusmaId}/bulusma`, {
          tarih_saat: `${tarih.value}:00`, // yerel saat olarak gönderilir
          yer: yer.value.trim(),
          ...(not.value.trim() ? { not_metni: not.value.trim() } : {})
        });
        modal.kapat();
        toast('Buluşma önerin gönderildi.', 'basari');
        bitince();
      } catch (e) {
        hata.textContent = e instanceof ApiHatasi && Object.keys(e.alanlar).length ? Object.values(e.alanlar).join(' ') : hataMetni(e);
        hata.hidden = false;
      }
    });
  });
}

// -----------------------------------------------------------------------------
// Teslim paneli (sohbetin üstünde)
// -----------------------------------------------------------------------------
async function teslimPaneli(konusmaId, kap, hala, bitince) {
  let d;
  try {
    d = await apiGet(`/api/conversations/${konusmaId}/teslim`);
  } catch {
    return;
  }
  if (!hala()) return;
  if (!d?.gorunur) {
    icerikDegistir(kap, []);
    return;
  }
  const veren = d.rol === 'veren';
  const kayit = d.kayit;
  const ad = d.hayvan?.ad || 'Hayvan';
  let icerik;

  if (kayit?.durum === 'tamamlandi') {
    icerik = [
      el('span', { class: 'teslim-seridi-ikon teslim-seridi-ikon-basari', 'aria-hidden': 'true' }, [ikon('onay')]),
      el('div', { class: 'teslim-seridi-metin' }, [
        el('strong', { text: 'Sahiplendirme tamamlandı' }),
        el('span', { text: veren ? `${ad} yeni yuvasında.` : `${ad} artık seninle. Profilinde bakım deneyimi olarak görünür.` })
      ]),
      el('a', { class: 'btn btn-cerceve', href: '/hesabim.html#sahiplendiklerim', text: 'Değerlendir' })
    ];
  } else if (d.engel) {
    icerik = [
      el('span', { class: 'teslim-seridi-ikon', 'aria-hidden': 'true' }, [ikon('bilgi')]),
      el('div', { class: 'teslim-seridi-metin' }, [el('span', { text: d.engel })])
    ];
  } else {
    const benimOnayim = kayit && (veren ? kayit.sahip_onay_tarihi : kayit.yeni_sahip_onay_tarihi);
    const karsiOnayladi = kayit && (veren ? kayit.yeni_sahip_onay_tarihi : kayit.sahip_onay_tarihi);
    if (benimOnayim) {
      icerik = [
        el('span', { class: 'teslim-seridi-ikon', 'aria-hidden': 'true' }, [ikon('saat')]),
        el('div', { class: 'teslim-seridi-metin' }, [
          el('strong', { text: veren ? 'Teslim ettin' : 'Teslim aldın' }),
          el('span', { text: 'Karşı taraf da onaylayınca sahiplendirme tamamlanır. İlan artık listede görünmüyor.' })
        ])
      ];
    } else {
      const dugme = el('button', { class: 'btn btn-ana', type: 'button' }, [ikon('onay'), veren ? 'Teslim ettim' : 'Teslim aldım']);
      dugme.addEventListener('click', () => teslimModali(konusmaId, veren, ad, bitince));
      icerik = [
        el('span', { class: 'teslim-seridi-ikon', 'aria-hidden': 'true' }, [ikon('kalp')]),
        el('div', { class: 'teslim-seridi-metin' }, [
          el('strong', { text: karsiOnayladi ? (veren ? 'Yeni sahip teslim aldığını bildirdi' : 'İlan sahibi teslim ettiğini bildirdi') : 'Buluştunuz mu?' }),
          el('span', { text: veren ? `${ad} yeni sahibine geçtiyse onayla.` : `${ad} sende ise onayla.` })
        ]),
        dugme
      ];
    }
  }
  icerikDegistir(kap, el('div', { class: 'teslim-seridi', 'aria-live': 'polite' }, icerik));
}

function teslimModali(konusmaId, veren, ad, bitince) {
  const sozlesme = el('input', { type: 'checkbox', id: 'sohbet-sozlesme' });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const onay = el('button', { class: 'btn btn-ana', type: 'button', text: veren ? 'Teslim ettim' : 'Teslim aldım' });
  const modal = modalAc([
    el('p', { text: veren ? `${ad} hayvanını yeni sahibine teslim ettiğini onaylıyorsun. İlan hayvanlar sayfasından kalkar.` : `${ad} hayvanını teslim aldığını onaylıyorsun.` }),
    el('label', { class: 'secim-kutusu secim-kutusu-ust', for: 'sohbet-sozlesme' }, [
      sozlesme,
      el('span', { text: 'Hayvanı satmayacağım, terk etmeyeceğim, ihtiyacı olan bakımı sağlayacağım; bakamaz hâle gelirsem haber vereceğim.' })
    ]),
    hata
  ], { baslik: veren ? 'Teslim ettim' : 'Teslim aldım', alt: [iptal, onay] });
  iptal.addEventListener('click', () => modal.kapat());
  onay.addEventListener('click', async () => {
    if (!sozlesme.checked) {
      hata.textContent = 'Devam etmek için taahhüdü işaretle.';
      hata.hidden = false;
      return;
    }
    await butonBekle(onay, async () => {
      try {
        const sonuc = await apiPost(`/api/conversations/${konusmaId}/teslim`, { sozlesme_onay: true });
        modal.kapat();
        toast(sonuc?.durum === 'tamamlandi' ? 'Sahiplendirme tamamlandı!' : 'Onayın alındı. İlan artık listede görünmüyor.', 'basari', 6000);
        await bitince();
      } catch (e) {
        hata.textContent = hataMetni(e);
        hata.hidden = false;
      }
    });
  });
}
