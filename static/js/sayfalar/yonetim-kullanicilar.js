// =============================================================================
// sayfalar/yonetim-kullanicilar.js – Kullanıcı yönetimi (yalnızca admin)
//   GET /api/users?rol=&aktif=&askiya_alindi=&arama=&sayfa=&limit=
//   PUT /api/users/<id> { rol } veya { aktif }
//   PUT /api/moderation/users/<id>/askiya-al { neden, kara_listeye_ekle } · /askidan-cikar
// Kendi hesabının rolü ve durumu bu ekrandan değiştirilemez (backend de engeller).
// =============================================================================
import { el, icerikDegistir, secimParametresi } from '../dom.js';
import { apiGet, apiPut, sayfaliYanit } from '../api.js';
import { yonetimSayfasi, islemMenusu } from '../yonetim.js';
import { sayfalama } from '../kartlar.js';
import {
  yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, toast, onayIste, modalAc, butonBekle,
  etiket, etiketRozeti, debounce, sayiFormatla, tarihFormatla
} from '../ui.js';

const ROLLER = ['kullanici', 'moderator', 'admin'];
const ROL_ACIKLAMALARI = {
  kullanici: 'İlan açar, başvuru yapar, mesajlaşır.',
  moderator: 'İlanları onaylar/kaldırır, şikayetleri sonuçlandırır, kullanıcı askıya alır.',
  admin: 'Moderatör yetkileri + kullanıcı, tür ve işlem kayıtları yönetimi.'
};
const SAYFA_BOYUTU = 20;

const form = document.getElementById('filtre');
const liste = document.getElementById('kullanici-listesi');
const sonucSayisi = document.getElementById('sonuc-sayisi');
let ben = null;
let istekNo = 0;
let sayfa = 1;

baslat();

async function baslat() {
  ben = await yonetimSayfasi('kullanicilar');
  if (!ben) return;
  form.elements.rol.value = secimParametresi('rol', ROLLER, '');
  form.addEventListener('submit', (olay) => olay.preventDefault());
  form.addEventListener('change', (olay) => {
    if (olay.target.name === 'q') return;
    sayfa = 1;
    urlyeYaz();
    yukle();
  });
  form.elements.q.addEventListener('input', debounce(() => { sayfa = 1; yukle(); }, 300));
  yukle();
}

function urlyeYaz() {
  const p = new URLSearchParams();
  if (form.elements.rol.value) p.set('rol', form.elements.rol.value);
  window.history.replaceState(null, '', `${window.location.pathname}${p.toString() ? `?${p}` : ''}`);
}

function durumParametreleri() {
  const d = form.elements.aktif.value;
  if (d === 'askida') return { askiya_alindi: 'true' };
  if (d === 'pasif') return { aktif: 'false' };
  if (d === 'aktif') return { aktif: 'true', askiya_alindi: 'false' };
  return {};
}

async function yukle() {
  const no = ++istekNo;
  yukleniyorGoster(liste, 4, 'liste');
  try {
    const sonuc = sayfaliYanit(await apiGet('/api/users', {
      arama: form.elements.q.value.trim().slice(0, 100),
      rol: form.elements.rol.value,
      ...durumParametreleri(),
      sayfa,
      limit: SAYFA_BOYUTU
    }));
    if (no !== istekNo) return;
    sayfa = sonuc.sayfa;
    sonucSayisi.textContent = `${sayiFormatla(sonuc.toplam)} kullanıcı`;
    if (!sonuc.kayitlar.length) {
      bosDurumGoster(liste, { baslik: 'Bu filtrelere uyan kullanıcı yok', ikon: 'kullanicilar' });
      return;
    }
    icerikDegistir(liste, [
      el('div', { class: 'tablo-kap' }, [
        el('table', { class: 'tablo' }, [
          el('caption', { class: 'gizli-erisim', text: 'Kullanıcılar' }),
          el('thead', {}, [el('tr', {}, [
            el('th', { scope: 'col', text: 'Kullanıcı' }),
            el('th', { scope: 'col', text: 'Rol' }),
            el('th', { scope: 'col', text: 'Durum' }),
            el('th', { scope: 'col', text: 'Kayıt' }),
            el('th', { scope: 'col' }, [el('span', { class: 'gizli-erisim', text: 'İşlemler' })])
          ])]),
          el('tbody', {}, sonuc.kayitlar.map(satir))
        ])
      ]),
      sayfalama(sonuc.sayfa, sonuc.sayfa_sayisi, (yeni) => { sayfa = yeni; yukle(); })
    ]);
  } catch (hata) {
    if (no !== istekNo) return;
    sonucSayisi.textContent = '';
    hataGoster(liste, hataMetni(hata), yukle);
  }
}

function durumRozetleri(k) {
  return el('div', { class: 'rozet-grubu' }, [
    k.askiya_alindi && el('span', { class: 'rozet rozet-acil', text: 'Askıda' }),
    !k.aktif && el('span', { class: 'rozet rozet-notr', text: 'Pasif' }),
    k.aktif && !k.askiya_alindi && el('span', { class: 'rozet rozet-basari', text: 'Aktif' }),
    !k.eposta_dogrulandi && el('span', { class: 'rozet rozet-uyari', text: 'E-posta doğrulanmadı' })
  ]);
}

function satir(k) {
  const kendisi = k.id === ben.id;
  const eylemler = kendisi
    ? el('span', { class: 'form-yardim', text: 'Kendi hesabın' })
    : el('div', { class: 'tablo-eylem' }, [islemMenusu(k.ad_soyad, [
      { metin: 'Rolü değiştir', ikon: 'kullanici', tikla: () => rolDegistirAc(k) },
      k.askiya_alindi
        ? { metin: 'Askıdan çıkar', ikon: 'onay', tikla: (d) => askidanCikar(k, d) }
        : { metin: 'Askıya al', ikon: 'kapat', tehlike: true, tikla: () => askiyaAlAc(k) },
      k.aktif
        ? { metin: 'Pasifleştir', ikon: 'kapat', tehlike: true, tikla: (d) => aktiflikDegistir(k, false, d) }
        : { metin: 'Aktifleştir', ikon: 'onay', tikla: (d) => aktiflikDegistir(k, true, d) }
    ])]);

  return el('tr', { class: k.aktif ? null : 'soluk' }, [
    el('td', { class: 'tablo-baslik-hucre', 'data-etiket': 'Kullanıcı' }, [el('div', { class: 'hucre-iki-satir' }, [
      el('span', { text: k.ad_soyad }),
      el('small', { text: k.email }),
      k.sehir && el('small', { text: k.sehir })
    ])]),
    el('td', { 'data-etiket': 'Rol' }, [etiketRozeti('rol', k.rol)]),
    el('td', { 'data-etiket': 'Durum' }, [durumRozetleri(k)]),
    el('td', { 'data-etiket': 'Kayıt', text: k.olusturma_tarihi ? tarihFormatla(k.olusturma_tarihi) : '—' }),
    el('td', { 'data-etiket': 'İşlemler' }, [eylemler])
  ]);
}

// -----------------------------------------------------------------------------
async function aktiflikDegistir(k, aktif, dugme) {
  if (!aktif && !(await onayIste(`${k.ad_soyad} pasifleştirilirse giriş yapamaz.`, { baslik: 'Hesap pasifleştirilsin mi?', onayMetni: 'Pasifleştir', tehlike: true }))) return;
  await butonBekle(dugme, async () => {
    try {
      await apiPut(`/api/users/${k.id}`, { aktif });
      toast(`${k.ad_soyad} ${aktif ? 'aktifleştirildi' : 'pasifleştirildi'}.`, 'basari');
      yukle();
    } catch (hata) {
      toast(hataMetni(hata), 'hata');
    }
  });
}

async function askidanCikar(k, dugme) {
  await butonBekle(dugme, async () => {
    try {
      await apiPut(`/api/moderation/users/${k.id}/askidan-cikar`);
      toast(`${k.ad_soyad} askıdan çıkarıldı.`, 'basari');
      yukle();
    } catch (hata) {
      toast(hataMetni(hata), 'hata');
    }
  });
}

function askiyaAlAc(k) {
  const neden = el('textarea', { rows: '3', maxlength: '500', required: true, 'aria-label': 'Askıya alma nedeni', placeholder: 'Neden (kullanıcıya gösterilir)' });
  const kara = el('input', { type: 'checkbox' });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const vazgec = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const kaydet = el('button', { class: 'btn btn-tehlike-dolu', type: 'button', text: 'Askıya al' });
  const modal = modalAc([
    el('p', { text: `${k.ad_soyad} giriş yapamaz, ilanları yayından kalkar.` }),
    el('div', { class: 'form-alan' }, [neden, hata]),
    el('label', { class: 'secim-kutusu' }, [kara, ' Kalıcı engelle (aynı e-postayla yeniden kayıt kapanır)'])
  ], { baslik: 'Kullanıcı askıya alınsın mı?', alt: [vazgec, kaydet] });
  vazgec.addEventListener('click', () => modal.kapat());
  kaydet.addEventListener('click', async () => {
    if (neden.value.trim().length < 3) {
      hata.textContent = 'Bir neden yaz.';
      hata.hidden = false;
      neden.focus();
      return;
    }
    await butonBekle(kaydet, async () => {
      try {
        await apiPut(`/api/moderation/users/${k.id}/askiya-al`, { neden: neden.value.trim(), kara_listeye_ekle: kara.checked });
        modal.kapat();
        toast(`${k.ad_soyad} askıya alındı.`, 'basari');
        yukle();
      } catch (e) {
        hata.textContent = hataMetni(e);
        hata.hidden = false;
      }
    });
  });
}

function rolDegistirAc(k) {
  const secenekler = ROLLER.map((r) => el('label', { class: 'secim-kutusu secim-kutusu-ust' }, [
    el('input', { type: 'radio', name: 'rol', value: r, checked: r === k.rol }),
    el('span', {}, [el('strong', { text: etiket('rol', r) }), el('br'), el('small', { class: 'metin-ikincil', text: ROL_ACIKLAMALARI[r] })])
  ]));
  const rf = el('form', { id: `rol-${k.id}` }, [
    el('p', { style: { marginTop: 0 }, text: `${k.ad_soyad} için yeni rol seç.` }),
    el('fieldset', { class: 'form-alan' }, [el('legend', { class: 'gizli-erisim', text: 'Rol' }), ...secenekler])
  ]);
  const vazgec = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const kaydet = el('button', { class: 'btn btn-ana', type: 'button', text: 'Kaydet' });
  const modal = modalAc(rf, { baslik: 'Rolü değiştir', alt: [vazgec, kaydet] });
  vazgec.addEventListener('click', () => modal.kapat());
  kaydet.addEventListener('click', async () => {
    const yeni = rf.querySelector('input[name="rol"]:checked')?.value;
    if (!yeni || yeni === k.rol) {
      modal.kapat();
      return;
    }
    await butonBekle(kaydet, async () => {
      try {
        await apiPut(`/api/users/${k.id}`, { rol: yeni });
        modal.kapat();
        toast(`${k.ad_soyad}: ${etiket('rol', yeni)}.`, 'basari');
        yukle();
      } catch (hata) {
        toast(hataMetni(hata), 'hata');
      }
    });
  });
}
