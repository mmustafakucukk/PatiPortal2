// =============================================================================
// sayfalar/yonetim-ilan-kuyrugu.js – İlan moderasyon kuyruğu (moderatör/admin)
//   GET /api/moderation/animals?durum=&sayfa=&limit=
//   PUT /api/moderation/animals/<id>/onayla | /reddet | /kaldir  { not_metni }
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiGet, apiPut, sayfaliYanit } from '../api.js';
import { yonetimSayfasi } from '../yonetim.js';
import { sayfalama, kapakUrl, FOTOGRAF_YOK_KUCUK, konumMetni } from '../kartlar.js';
import {
  yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, toast, modalAc, butonBekle, onayIste, etiket, etiketRozeti, sayiFormatla, sunucuZamaniYerel
} from '../ui.js';

const SAYFA_BOYUTU = 10;
const form = document.getElementById('filtre');
const liste = document.getElementById('liste');
const sonucSayisi = document.getElementById('sonuc-sayisi');
let sayfa = 1;
let istekNo = 0;

baslat();

async function baslat() {
  const kullanici = await yonetimSayfasi('ilan-kuyrugu');
  if (!kullanici) return;
  form.addEventListener('submit', (olay) => olay.preventDefault());
  form.addEventListener('change', () => { sayfa = 1; yukle(); });
  yukle();
}

async function yukle() {
  const no = ++istekNo;
  yukleniyorGoster(liste, 3, 'liste');
  try {
    const sonuc = sayfaliYanit(await apiGet('/api/moderation/animals', { durum: form.elements.durum.value, sayfa, limit: SAYFA_BOYUTU }));
    if (no !== istekNo) return;
    sayfa = sonuc.sayfa;
    sonucSayisi.textContent = `${sayiFormatla(sonuc.toplam)} ilan`;
    if (!sonuc.kayitlar.length) {
      bosDurumGoster(liste, { baslik: 'Bu durumda ilan yok', aciklama: form.elements.durum.value === 'onay_bekliyor' ? 'Onay bekleyen ilan kalmadı.' : '', ikon: 'onay' });
      return;
    }
    icerikDegistir(liste, [
      el('div', { class: 'yigin', style: { gap: '16px' } }, sonuc.kayitlar.map(kart)),
      sayfalama(sonuc.sayfa, sonuc.sayfa_sayisi, (yeni) => { sayfa = yeni; yukle(); })
    ]);
  } catch (hata) {
    if (no !== istekNo) return;
    sonucSayisi.textContent = '';
    hataGoster(liste, hataMetni(hata), yukle);
  }
}

function satir(baslik, deger) {
  return deger ? el('p', { style: { margin: '2px 0' } }, [el('strong', { text: `${baslik}: ` }), deger]) : null;
}

function kart(h) {
  const eylemler = [];
  if (h.durum === 'onay_bekliyor') {
    const onayla = el('button', { class: 'btn btn-ana', type: 'button', text: 'Onayla' });
    const reddet = el('button', { class: 'btn btn-tehlike', type: 'button', text: 'Reddet' });
    onayla.addEventListener('click', () => butonBekle(onayla, async () => {
      try {
        await apiPut(`/api/moderation/animals/${h.id}/onayla`, {});
        toast(`${h.ad} yayına alındı.`, 'basari');
        yukle();
      } catch (hata) {
        toast(hataMetni(hata), 'hata');
      }
    }));
    reddet.addEventListener('click', () => notluIslem(h, 'reddet', 'İlan reddedilsin mi?', 'Reddet', 'İlan reddedildi.', 'Sahibine gösterilecek gerekçe (örn. fotoğraf yok, ücret isteniyor).'));
    eylemler.push(onayla, reddet);
  }
  if (h.durum === 'yayinda') {
    const kaldir = el('button', { class: 'btn btn-tehlike', type: 'button', text: 'Yayından kaldır' });
    kaldir.addEventListener('click', () => notluIslem(h, 'kaldir', 'İlan yayından kaldırılsın mı?', 'Kaldır', 'İlan yayından kaldırıldı.', 'Gerekçe (sahibine bildirilir).'));
    eylemler.push(kaldir);
  }
  return el('article', { class: 'kart' }, [
    el('div', { class: 'satir', style: { gap: '16px', alignItems: 'flex-start', flexWrap: 'wrap' } }, [
      el('img', { src: kapakUrl(h) || FOTOGRAF_YOK_KUCUK, alt: '', width: '120', height: '120', style: { borderRadius: '12px', objectFit: 'cover' } }),
      el('div', { style: { flex: '1', minWidth: '220px' } }, [
        el('h2', { style: { margin: '0 0 4px', fontSize: '20px' } }, [el('a', { href: `/hayvan.html?id=${h.id}`, target: '_blank', rel: 'noopener', text: h.ad })]),
        el('div', { class: 'rozet-grubu', style: { marginBottom: '6px' } }, [etiketRozeti('durum', h.durum), h.acil && el('span', { class: 'rozet rozet-acil', text: 'Acil' })]),
        satir('Tür', [h.tur?.ad, h.cins].filter(Boolean).join(' · ')),
        satir('Konum', konumMetni(h)),
        satir('Cinsiyet', etiket('cinsiyet', h.cinsiyet)),
        satir('Yaş', h.yas_metni),
        satir('Sahibi', h.sahip ? '' : null),
        h.sahip && el('p', { style: { margin: '2px 0' } }, [el('strong', { text: 'Sahibi: ' }), el('a', { href: `/profil.html?id=${h.sahip.id}`, target: '_blank', rel: 'noopener', text: h.sahip.ad })]),
        satir('Fotoğraf', `${(h.fotograflar || []).length} adet`),
        h.moderasyon_notu && satir('Moderasyon notu', h.moderasyon_notu),
        el('small', { class: 'metin-ikincil', text: `Oluşturma: ${sunucuZamaniYerel(h.olusturma_tarihi)}` })
      ])
    ]),
    h.karakter_notu && el('p', { style: { whiteSpace: 'pre-wrap', margin: '12px 0 4px' }, text: h.karakter_notu }),
    h.sahiplendirme_nedeni && el('p', { class: 'metin-ikincil', style: { whiteSpace: 'pre-wrap', margin: '0 0 4px' }, text: `Neden: ${h.sahiplendirme_nedeni}` }),
    eylemler.length > 0 && el('div', { class: 'satir', style: { gap: '12px', flexWrap: 'wrap', marginTop: '12px' } }, eylemler)
  ]);
}

function notluIslem(h, yol, baslik, dugmeMetni, basariMesaji, ipucu) {
  const not = el('textarea', { rows: '3', maxlength: '1000', 'aria-label': 'Not', placeholder: ipucu });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const gonder = el('button', { class: 'btn btn-tehlike-dolu', type: 'button', text: dugmeMetni });
  const modal = modalAc([el('p', { text: `${h.ad} ilanı.` }), el('div', { class: 'form-alan' }, [not]), hata], { baslik, alt: [iptal, gonder] });
  iptal.addEventListener('click', () => modal.kapat());
  gonder.addEventListener('click', () => butonBekle(gonder, async () => {
    try {
      const metin = not.value.trim();
      await apiPut(`/api/moderation/animals/${h.id}/${yol}`, metin ? { not_metni: metin } : {});
      modal.kapat();
      toast(basariMesaji, 'basari');
      yukle();
    } catch (e) {
      hata.textContent = hataMetni(e);
      hata.hidden = false;
    }
  }));
}
