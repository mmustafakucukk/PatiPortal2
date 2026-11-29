// =============================================================================
// kayitli-arama.js – Kayıtlı aramalar
//   GET/POST /api/kayitli-aramalar    DELETE /api/kayitli-aramalar/<id>
// Filtre, ilan listesi API parametreleriyle aynı adları taşır (tur_id, sehir, cinsiyet,
// yas_min, yas_max, asilar_tam, kisir, acil, uyum_cocuk, uyum_diger_hayvan, arama);
// bu sayede backend yeni yayınlanan ilanları aramayla eşleştirip bildirebilir.
// =============================================================================
import { el } from './dom.js';
import { apiPost, ApiHatasi } from './api.js';
import { mevcutKullanici, girisAdresi } from './auth.js';
import { toast, hataMetni, modalAc, butonBekle } from './ui.js';
import { SEHIRLER } from './sehirler.js';

const KAYDEDILEN = ['tur_id', 'sehir', 'cinsiyet', 'yas_min', 'yas_max', 'asilar_tam', 'kisir', 'acil', 'uyum_cocuk', 'uyum_diger_hayvan', 'arama'];

/** İlan listesi parametrelerinden yalnızca dolu arama alanlarını ayıklar. */
export function aramaFiltresi(parametreler) {
  const filtre = {};
  for (const ad of KAYDEDILEN) {
    const d = parametreler[ad];
    if (d !== null && d !== undefined && d !== '') filtre[ad] = d;
  }
  return filtre;
}

/** Kayıtlı filtreyi hayvanlar.html adresine çevirir. */
export function filtredenAdres(filtre) {
  const p = new URLSearchParams();
  const f = filtre || {};
  if (f.tur_id) p.set('tur', f.tur_id);
  if (SEHIRLER.includes(f.sehir)) p.set('sehir', f.sehir);
  if (f.cinsiyet) p.set('cinsiyet', f.cinsiyet);
  if (f.yas_max === 0 || f.yas_max === '0') p.set('yas', 'yavru');
  else if (Number(f.yas_min) === 1 && Number(f.yas_max) === 2) p.set('yas', 'genc');
  else if (Number(f.yas_min) === 3 && f.yas_max === undefined) p.set('yas', 'yetiskin');
  if (String(f.asilar_tam) === 'true') p.set('asi', '1');
  if (String(f.kisir) === 'true') p.set('kisir', '1');
  if (String(f.acil) === 'true') p.set('acil', '1');
  if (f.uyum_cocuk === 'evet') p.set('cocuk', '1');
  if (f.uyum_diger_hayvan === 'evet') p.set('diger_hayvan', '1');
  if (f.arama) p.set('q', f.arama);
  return `/hayvanlar.html${p.toString() ? `?${p}` : ''}`;
}

/** Filtrenin okunur özeti: "Konya · Acil · Kedi" (tür adı için tur_id → ad haritası verilebilir). */
export function filtreOzeti(filtre, turAdlari = {}) {
  const f = filtre || {};
  return [
    f.sehir, f.tur_id && (turAdlari[f.tur_id] || 'Tür'),
    f.cinsiyet === 'disi' ? 'Dişi' : (f.cinsiyet === 'erkek' ? 'Erkek' : null),
    String(f.acil) === 'true' && 'Acil', String(f.asilar_tam) === 'true' && 'Aşıları tam',
    String(f.kisir) === 'true' && 'Kısırlaştırılmış', f.arama && `"${f.arama}"`
  ].filter(Boolean).join(' · ') || 'Tüm ilanlar';
}

/** "Aramayı kaydet" penceresi. */
export async function aramayiKaydet(filtre) {
  const kullanici = await mevcutKullanici().catch(() => null);
  if (!kullanici) {
    window.location.href = girisAdresi();
    return;
  }
  const ad = el('input', { id: 'arama-adi', type: 'text', maxlength: '100', placeholder: 'Örn. Konya\'daki yavru kediler' });
  const bildirim = el('input', { type: 'checkbox', checked: true });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const kaydet = el('button', { class: 'btn btn-ana', type: 'button', text: 'Kaydet' });
  const modal = modalAc([
    el('div', { class: 'form-alan' }, [el('label', { for: 'arama-adi', text: 'Arama adı (isteğe bağlı)' }), ad]),
    el('label', { class: 'secim-kutusu' }, [bildirim, ' Bu aramaya uyan yeni ilan yayınlanınca bana bildir']),
    hata
  ], { baslik: 'Aramayı kaydet', alt: [iptal, kaydet] });
  iptal.addEventListener('click', () => modal.kapat());
  kaydet.addEventListener('click', () => butonBekle(kaydet, async () => {
    try {
      await apiPost('/api/kayitli-aramalar', { ...(ad.value.trim() ? { ad: ad.value.trim() } : {}), filtre, bildirim_istiyor: bildirim.checked });
      modal.kapat();
      toast('Arama kaydedildi. Favoriler sayfasından görebilirsin.', 'basari', 5000);
    } catch (e) {
      hata.textContent = e instanceof ApiHatasi && e.durum === 409 ? e.message : hataMetni(e);
      hata.hidden = false;
    }
  }));
}
