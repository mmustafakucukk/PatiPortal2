// =============================================================================
// sayfalar/yonetim-sikayetler.js – Şikayet yönetimi (moderatör/admin)
//   GET /api/reports?durum=&hedef_tur=&sayfa=     PUT /api/reports/<id> { durum, karar }
//   Hızlı işlemler: ilanı kaldır, kullanıcıyı askıya al (moderasyon uç noktaları)
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiGet, apiPut, sayfaliYanit } from '../api.js';
import { yonetimSayfasi } from '../yonetim.js';
import { sayfalama } from '../kartlar.js';
import { SIKAYET_NEDENLERI } from '../sikayet.js';
import {
  yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, toast, modalAc, butonBekle, sayiFormatla, sunucuZamaniYerel
} from '../ui.js';

const SAYFA_BOYUTU = 15;
const NEDEN = Object.fromEntries(SIKAYET_NEDENLERI);
const HEDEF = { ilan: 'İlan', kullanici: 'Kullanıcı', mesaj: 'Mesaj' };
const DURUM = { acik: 'Açık', inceleniyor: 'İnceleniyor', sonuclandi: 'Sonuçlandı', reddedildi: 'Reddedildi' };
const DURUM_RENK = { acik: 'uyari', inceleniyor: 'bilgi', sonuclandi: 'basari', reddedildi: 'notr' };

const form = document.getElementById('filtre');
const liste = document.getElementById('liste');
const sonucSayisi = document.getElementById('sonuc-sayisi');
let sayfa = 1;
let istekNo = 0;

baslat();

async function baslat() {
  const kullanici = await yonetimSayfasi('sikayetler');
  if (!kullanici) return;
  form.addEventListener('submit', (olay) => olay.preventDefault());
  form.addEventListener('change', () => { sayfa = 1; yukle(); });
  yukle();
}

async function yukle() {
  const no = ++istekNo;
  yukleniyorGoster(liste, 3, 'liste');
  try {
    const sonuc = sayfaliYanit(await apiGet('/api/reports', { durum: form.elements.durum.value, hedef_tur: form.elements.hedef.value, sayfa, limit: SAYFA_BOYUTU }));
    if (no !== istekNo) return;
    sayfa = sonuc.sayfa;
    sonucSayisi.textContent = `${sayiFormatla(sonuc.toplam)} şikayet`;
    if (!sonuc.kayitlar.length) {
      bosDurumGoster(liste, { baslik: 'Bu filtrelere uyan şikayet yok', ikon: 'onay' });
      return;
    }
    icerikDegistir(liste, [
      el('div', { class: 'yigin', style: { gap: '12px' } }, sonuc.kayitlar.map(kart)),
      sayfalama(sonuc.sayfa, sonuc.sayfa_sayisi, (yeni) => { sayfa = yeni; yukle(); })
    ]);
  } catch (hata) {
    if (no !== istekNo) return;
    sonucSayisi.textContent = '';
    hataGoster(liste, hataMetni(hata), yukle);
  }
}

function hedefBaglantisi(s) {
  if (s.hedef_tur === 'ilan') return el('a', { href: `/hayvan.html?id=${s.hedef_id}`, target: '_blank', rel: 'noopener', text: `İlan #${s.hedef_id}` });
  if (s.hedef_tur === 'kullanici') return el('a', { href: `/profil.html?id=${s.hedef_id}`, target: '_blank', rel: 'noopener', text: `Kullanıcı #${s.hedef_id}` });
  return el('span', { text: `Mesaj #${s.hedef_id}` });
}

function kart(s) {
  const karar = el('button', { class: 'btn btn-ana', type: 'button', text: 'Karar ver' });
  karar.addEventListener('click', () => kararModali(s));
  const eylemler = [karar];
  if (s.hedef_tur === 'ilan') {
    const kaldir = el('button', { class: 'btn btn-tehlike', type: 'button', text: 'İlanı kaldır' });
    kaldir.addEventListener('click', () => hizliIslem(`/api/moderation/animals/${s.hedef_id}/kaldir`, { not_metni: `Şikayet #${s.id}: ${NEDEN[s.neden] || s.neden}` }, 'İlan yayından kaldırıldı.'));
    eylemler.push(kaldir);
  }
  if (s.hedef_tur === 'kullanici') {
    const askiya = el('button', { class: 'btn btn-tehlike', type: 'button', text: 'Kullanıcıyı askıya al' });
    askiya.addEventListener('click', () => hizliIslem(`/api/moderation/users/${s.hedef_id}/askiya-al`, { neden: `Şikayet #${s.id}: ${NEDEN[s.neden] || s.neden}`, kara_listeye_ekle: false }, 'Kullanıcı askıya alındı.'));
    eylemler.push(askiya);
  }
  return el('article', { class: 'kart' }, [
    el('div', { class: 'rozet-grubu', style: { marginBottom: '6px' } }, [
      el('span', { class: 'rozet rozet-notr', text: HEDEF[s.hedef_tur] || s.hedef_tur }),
      el('span', { class: `rozet rozet-${DURUM_RENK[s.durum] || 'notr'}`, text: DURUM[s.durum] || s.durum })
    ]),
    el('h2', { style: { margin: '0 0 4px', fontSize: '18px' }, text: NEDEN[s.neden] || s.neden }),
    el('p', { style: { margin: '2px 0' } }, [el('strong', { text: 'Hedef: ' }), hedefBaglantisi(s)]),
    el('p', { style: { margin: '2px 0' } }, [el('strong', { text: 'Bildiren: ' }), s.bildiren ? el('a', { href: `/profil.html?id=${s.bildiren.id}`, target: '_blank', rel: 'noopener', text: s.bildiren.ad }) : '—']),
    s.aciklama && el('p', { style: { whiteSpace: 'pre-wrap', margin: '8px 0' }, text: s.aciklama }),
    s.karar && el('p', { class: 'metin-ikincil', style: { margin: '2px 0' }, text: `Karar: ${s.karar}` }),
    el('small', { class: 'metin-ikincil', text: sunucuZamaniYerel(s.tarih) }),
    el('div', { class: 'satir', style: { gap: '12px', flexWrap: 'wrap', marginTop: '12px' } }, eylemler)
  ]);
}

async function hizliIslem(yol, govde, mesaj) {
  try {
    await apiPut(yol, govde);
    toast(mesaj, 'basari');
  } catch (hata) {
    toast(hataMetni(hata), 'hata', 7000);
  }
}

function kararModali(s) {
  const durum = el('select', { 'aria-label': 'Durum' }, [
    el('option', { value: 'inceleniyor', text: 'İnceleniyor' }),
    el('option', { value: 'sonuclandi', text: 'Sonuçlandı (şikayet haklı)' }),
    el('option', { value: 'reddedildi', text: 'Reddedildi (şikayet haksız)' })
  ]);
  durum.value = s.durum === 'acik' ? 'inceleniyor' : s.durum;
  const karar = el('textarea', { rows: '3', maxlength: '1000', 'aria-label': 'Karar notu', placeholder: 'Karar notu (isteğe bağlı)', text: s.karar || '' });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const kaydet = el('button', { class: 'btn btn-ana', type: 'button', text: 'Kaydet' });
  const modal = modalAc([
    el('div', { class: 'form-alan' }, [el('label', { text: 'Durum' }), durum]),
    el('div', { class: 'form-alan' }, [karar]),
    hata
  ], { baslik: 'Şikayete karar ver', alt: [iptal, kaydet] });
  iptal.addEventListener('click', () => modal.kapat());
  kaydet.addEventListener('click', () => butonBekle(kaydet, async () => {
    try {
      const metin = karar.value.trim();
      await apiPut(`/api/reports/${s.id}`, { durum: durum.value, ...(metin ? { karar: metin } : {}) });
      modal.kapat();
      toast('Şikayet güncellendi.', 'basari');
      yukle();
    } catch (e) {
      hata.textContent = hataMetni(e);
      hata.hidden = false;
    }
  }));
}
