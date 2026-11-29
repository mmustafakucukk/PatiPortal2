// =============================================================================
// teslim.js – Çift onaylı teslim, değerlendirme ve sahiplendirme sonrası takip
//   POST /api/adoptions/complete { application_id, sozlesme_onay, teslim_notu }
//   GET  /api/adoptions/me
//   POST /api/adoptions/<id>/degerlendirme { puan, yorum }
//   GET/POST /api/adoptions/<id>/guncellemeler
// İlk onayda kayıt "onay_bekliyor" açılır, ikinci onayda "tamamlandi" olur.
// =============================================================================
import { el, ikon, icerikDegistir } from './dom.js';
import { apiGet, apiPost, apiUpload, ApiHatasi } from './api.js';
import { toast, hataMetni, modalAc, butonBekle, tarihFormatla, sunucuZamaniYerel } from './ui.js';
import { fotografKucult } from './fotograf.js';

const liste = (v) => (Array.isArray(v) ? v : (v?.kayitlar || []));

/** Başvuruya bağlı sahiplendirme kaydını bulur (yoksa null). */
export async function kayitBul(basvuruId) {
  const kayitlar = liste(await apiGet('/api/adoptions/me'));
  return kayitlar.find((k) => k.basvuru_id === basvuruId) || null;
}

/**
 * Teslim kartı. Başvuru onaylandıktan sonra gösterilir.
 *   const kart = teslimKarti({ basvuru, kullanici, yenile })
 * basvuru: { id, durum, sahip_id, hayvan } – kullanici: giriş yapmış kullanıcı
 */
export function teslimKarti({ basvuru, kullanici, yenile = () => {} }) {
  const kap = el('div', { class: 'teslim-karti', 'aria-live': 'polite' });
  const benSahibim = basvuru.sahip_id === kullanici.id;

  async function ciz() {
    icerikDegistir(kap, el('div', { class: 'iskelet iskelet-metin' }));
    let kayit = null;
    try {
      kayit = await kayitBul(basvuru.id);
    } catch (hata) {
      icerikDegistir(kap, el('p', { class: 'form-hata', text: hataMetni(hata) }));
      return;
    }

    if (kayit?.durum === 'tamamlandi') {
      icerikDegistir(kap, tamamlandiGorunumu(kayit, kullanici));
      return;
    }

    const benimOnayim = kayit && (benSahibim ? kayit.sahip_onay_tarihi : kayit.yeni_sahip_onay_tarihi);
    const karsiOnayladi = kayit && (benSahibim ? kayit.yeni_sahip_onay_tarihi : kayit.sahip_onay_tarihi);

    if (benimOnayim) {
      icerikDegistir(kap, bilgi('Karşı tarafın onayı bekleniyor', `Teslimi onayladın (${sunucuZamaniYerel(benimOnayim)}). Karşı taraf da onaylayınca sahiplendirme tamamlanır.`));
      return;
    }

    const dugme = el('button', { class: 'btn btn-ana', type: 'button', text: benSahibim ? 'Hayvanı teslim ettim' : 'Hayvanı teslim aldım' });
    dugme.addEventListener('click', () => onayModali(basvuru, benSahibim, async () => { await ciz(); yenile(); }));
    icerikDegistir(kap, [
      karsiOnayladi
        ? bilgi('Karşı taraf teslimi onayladı', benSahibim ? 'Yeni sahip hayvanı teslim aldığını bildirdi. Sen de onayla.' : 'İlan sahibi hayvanı teslim ettiğini bildirdi. Sen de onayla.')
        : bilgi('Buluşup teslimi yaptıktan sonra', 'Hayvan teslim edilince iki taraf da buradan onaylar. İkinci onayla sahiplendirme tamamlanır.', 'bilgi'),
      el('div', { style: { marginTop: '8px' } }, [dugme])
    ]);
  }

  ciz();
  return kap;
}

function bilgi(baslik, metin, ikonAdi = 'bilgi') {
  return el('div', { class: 'uyari-kutusu uyari-kutusu-bilgi' }, [
    ikon(ikonAdi),
    el('div', { class: 'uyari-kutusu-metin' }, [el('strong', { text: baslik }), el('p', { text: metin })])
  ]);
}

function onayModali(basvuru, benSahibim, bitince) {
  const sozlesme = el('input', { type: 'checkbox', id: 'sozlesme-onay' });
  const not = el('textarea', { rows: '2', maxlength: '500', 'aria-label': 'Teslim notu (isteğe bağlı)', placeholder: 'İstersen kısa bir not ekle.' });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const onay = el('button', { class: 'btn btn-ana', type: 'button', text: 'Teslimi onayla' });
  const modal = modalAc([
    el('p', { text: benSahibim ? 'Hayvanı yeni sahibine teslim ettiğini onaylıyorsun.' : 'Hayvanı ilan sahibinden teslim aldığını onaylıyorsun.' }),
    el('div', { class: 'form-alan' }, [
      el('label', { class: 'secim-kutusu secim-kutusu-ust', for: 'sozlesme-onay' }, [
        sozlesme,
        el('span', { text: 'Sahiplendirme taahhüdünü kabul ediyorum: hayvanı satmayacağım, terk etmeyeceğim, ihtiyacı olan bakımı sağlayacağım; bakamaz hâle gelirsem ilan sahibine ya da platforma haber vereceğim.' })
      ])
    ]),
    el('div', { class: 'form-alan' }, [not]),
    hata
  ], { baslik: 'Teslimi onayla', alt: [iptal, onay] });
  iptal.addEventListener('click', () => modal.kapat());
  onay.addEventListener('click', async () => {
    if (!sozlesme.checked) {
      hata.textContent = 'Devam etmek için taahhüdü kabul etmelisin.';
      hata.hidden = false;
      return;
    }
    await butonBekle(onay, async () => {
      try {
        const metin = not.value.trim();
        const sonuc = await apiPost('/api/adoptions/complete', { application_id: basvuru.id, sozlesme_onay: true, ...(metin ? { teslim_notu: metin } : {}) });
        modal.kapat();
        toast(sonuc?.durum === 'tamamlandi' ? 'Sahiplendirme tamamlandı!' : 'Onayın alındı, karşı tarafın onayı bekleniyor.', 'basari', 6000);
        await bitince();
      } catch (e) {
        hata.textContent = hataMetni(e);
        hata.hidden = false;
      }
    });
  });
}

// -----------------------------------------------------------------------------
// Tamamlanmış sahiplendirme: değerlendirme ve takip güncellemeleri
// -----------------------------------------------------------------------------
export function tamamlandiGorunumu(kayit, kullanici) {
  const yeniSahibim = kayit.yeni_sahip?.id === kullanici.id;
  const karsi = yeniSahibim ? kayit.veren : kayit.yeni_sahip;
  const eylemler = el('div', { class: 'satir', style: { gap: '12px', flexWrap: 'wrap', marginTop: '8px' } });
  const guncellemeKabi = el('div', { style: { marginTop: '12px' } });

  const degerlendir = el('button', { class: 'btn btn-cerceve', type: 'button', text: `${karsi?.ad || 'Karşı tarafı'} değerlendir` });
  degerlendir.addEventListener('click', () => degerlendirmeModali(kayit, karsi, degerlendir));
  eylemler.append(degerlendir);

  if (yeniSahibim) {
    const paylas = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Hayvanın nasıl? Güncelleme paylaş' });
    paylas.addEventListener('click', () => guncellemeModali(kayit, () => guncellemeleriCiz(kayit, guncellemeKabi)));
    eylemler.append(paylas);
  }
  guncellemeleriCiz(kayit, guncellemeKabi);

  return el('div', {}, [
    el('div', { class: 'uyari-kutusu uyari-kutusu-basari' }, [
      ikon('onay'),
      el('div', { class: 'uyari-kutusu-metin' }, [
        el('strong', { text: 'Sahiplendirme tamamlandı' }),
        el('p', { text: kayit.teslim_tarihi ? `Teslim tarihi: ${sunucuZamaniYerel(kayit.teslim_tarihi)}` : '' })
      ])
    ]),
    eylemler,
    guncellemeKabi
  ]);
}

function degerlendirmeModali(kayit, karsi, tetikleyen) {
  const puanlar = [1, 2, 3, 4, 5].map((p) => el('label', {}, [
    el('input', { type: 'radio', name: 'puan', value: p }),
    el('span', { text: String(p) })
  ]));
  const yorum = el('textarea', { rows: '3', maxlength: '500', 'aria-label': 'Yorum (isteğe bağlı)', placeholder: 'Deneyimini kısaca anlat (isteğe bağlı).' });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const gonder = el('button', { class: 'btn btn-ana', type: 'button', text: 'Gönder' });
  const modal = modalAc([
    el('p', { text: `${karsi?.ad || 'Karşı taraf'} ile deneyimini 1 (kötü) – 5 (çok iyi) arasında puanla.` }),
    el('div', { class: 'yildiz-secim', role: 'radiogroup', 'aria-label': 'Puan' }, puanlar),
    el('div', { class: 'form-alan', style: { marginTop: '12px' } }, [yorum]),
    hata
  ], { baslik: 'Değerlendir', alt: [iptal, gonder] });
  iptal.addEventListener('click', () => modal.kapat());
  gonder.addEventListener('click', async () => {
    const puan = modal.govde.querySelector('input[name="puan"]:checked')?.value;
    if (!puan) {
      hata.textContent = 'Bir puan seç.';
      hata.hidden = false;
      return;
    }
    await butonBekle(gonder, async () => {
      try {
        const metin = yorum.value.trim();
        await apiPost(`/api/adoptions/${kayit.id}/degerlendirme`, { puan: Number(puan), ...(metin ? { yorum: metin } : {}) });
        modal.kapat();
        toast('Değerlendirmen kaydedildi, teşekkürler!', 'basari');
        tetikleyen.disabled = true;
        tetikleyen.textContent = 'Değerlendirdin';
      } catch (e) {
        if (e instanceof ApiHatasi && e.durum === 409) {
          modal.kapat();
          toast('Bu sahiplendirme için zaten değerlendirme verdin.', 'bilgi');
          tetikleyen.disabled = true;
          tetikleyen.textContent = 'Değerlendirdin';
          return;
        }
        hata.textContent = hataMetni(e);
        hata.hidden = false;
      }
    });
  });
}

async function guncellemeleriCiz(kayit, kap) {
  try {
    const guncellemeler = liste(await apiGet(`/api/adoptions/${kayit.id}/guncellemeler`));
    if (!guncellemeler.length) {
      icerikDegistir(kap, []);
      return;
    }
    icerikDegistir(kap, [
      el('h3', { class: 'alt-baslik', text: 'Hayvan nasıl?' }),
      ...guncellemeler.map((g) => el('div', { class: 'kart', style: { marginBottom: '8px' } }, [
        g.foto_url && el('img', { src: g.foto_url, alt: 'Güncelleme fotoğrafı', style: { maxWidth: '100%', borderRadius: '12px', marginBottom: '8px' } }),
        el('p', { style: { whiteSpace: 'pre-wrap', margin: 0 }, text: g.metin }),
        el('small', { class: 'metin-ikincil', text: tarihFormatla(g.tarih) })
      ]))
    ]);
  } catch {
    icerikDegistir(kap, []);
  }
}

function guncellemeModali(kayit, bitince) {
  const metin = el('textarea', { rows: '4', maxlength: '1000', 'aria-label': 'Güncelleme metni', placeholder: 'Hayvan nasıl, yeni evine alıştı mı?' });
  const foto = el('input', { type: 'file', accept: 'image/*', 'aria-label': 'Fotoğraf (isteğe bağlı)' });
  const hata = el('p', { class: 'form-hata', role: 'alert', hidden: true });
  const iptal = el('button', { class: 'btn btn-cerceve', type: 'button', text: 'Vazgeç' });
  const gonder = el('button', { class: 'btn btn-ana', type: 'button', text: 'Paylaş' });
  const modal = modalAc([el('div', { class: 'form-alan' }, [metin]), el('div', { class: 'form-alan' }, [foto]), hata], { baslik: 'Güncelleme paylaş', alt: [iptal, gonder] });
  iptal.addEventListener('click', () => modal.kapat());
  gonder.addEventListener('click', async () => {
    if (metin.value.trim().length < 2) {
      hata.textContent = 'Bir şeyler yaz.';
      hata.hidden = false;
      return;
    }
    await butonBekle(gonder, async () => {
      try {
        const veri = new FormData();
        veri.append('metin', metin.value.trim());
        if (foto.files?.length) veri.append('fotograf', await fotografKucult(foto.files[0]));
        await apiUpload(`/api/adoptions/${kayit.id}/guncellemeler`, veri);
        modal.kapat();
        toast('Güncellemen paylaşıldı.', 'basari');
        bitince();
      } catch (e) {
        hata.textContent = hataMetni(e);
        hata.hidden = false;
      }
    });
  });
}
