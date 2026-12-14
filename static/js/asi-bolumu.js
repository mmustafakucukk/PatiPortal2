// =============================================================================
// asi-bolumu.js – İlan düzenleme sayfasındaki aşı karnesi bölümü
// Aşı ekleme (belge isteğe bağlı), listeleme ve silme. Yalnızca ilan sahibi görür.
//   GET  /api/animals/<id>/vaccinations      GET /api/vaccinations/turler
//   POST /api/animals/<id>/vaccinations      POST /api/vaccinations/<id>/belge
//   DELETE /api/vaccinations/<id>
// =============================================================================
import { el, ikon, icerikDegistir } from './dom.js';
import { apiGet, apiPost, apiDelete, apiUpload, ApiHatasi } from './api.js';
import { toast, hataGoster, hataMetni, formHatalariniGoster, formHatalariniTemizle, onayIste, bugunIso, butonBekle } from './ui.js';
import { asiKarnesiTablosu } from './kartlar.js';

export async function asiBolumu(kap, hayvan) {
  const liste = el('div');
  const form = el('form', { novalidate: true, style: { marginTop: '16px' } });
  icerikDegistir(kap, el('section', { class: 'kart', 'aria-labelledby': 'asi-baslik' }, [
    el('div', { class: 'kart-baslik', style: { flexDirection: 'column', alignItems: 'flex-start', gap: '4px' } }, [
      el('h2', { id: 'asi-baslik', text: 'Aşı karnesi' }),
      el('p', { text: `${hayvan.tur?.ad || 'Bu tür'} için önerilen aşılar aşağıda listelenir. Yaptırdığın aşıları gir; belge yüklersen ilan sayfasında "Belgeyi gör" bağlantısı çıkar.` })
    ]),
    liste,
    el('h3', { class: 'alt-baslik', text: 'Aşı ekle' }),
    form
  ]));

  let turler = [];
  try {
    turler = await apiGet('/api/vaccinations/turler', { hayvan_turu_id: hayvan.tur?.id });
    if (!turler.length) turler = await apiGet('/api/vaccinations/turler');
  } catch (hata) {
    hataGoster(kap, hataMetni(hata), () => asiBolumu(kap, hayvan));
    return;
  }

  // Önce hayvanın türüne ait aşılar (kedi, köpek, kuş, tavşan için farklı), sonra diğerleri
  const turunAsilari = turler.filter((t) => t.zorunlu);
  const digerAsilar = turler.filter((t) => !t.zorunlu);
  const secenek = (t) => el('option', { value: t.id, text: t.tekrar_araligi_gun ? `${t.ad} (${t.tekrar_araligi_gun >= 365 ? 'yılda bir' : `${t.tekrar_araligi_gun} günde bir`})` : t.ad });
  const turSecimi = el('select', { id: 'asi_turu_id', name: 'asi_turu_id', required: true }, [
    el('option', { value: '', text: 'Aşı türü seçin' }),
    ...(turunAsilari.length
      ? [
        el('optgroup', { label: `${hayvan.tur?.ad || 'Bu tür'} aşıları` }, turunAsilari.map(secenek)),
        digerAsilar.length > 0 && el('optgroup', { label: 'Diğer' }, digerAsilar.map(secenek))
      ]
      : turler.map(secenek))
  ]);
  const belge = el('input', { id: 'belge', name: 'belge', type: 'file', accept: 'application/pdf,image/*' });
  const gonder = el('button', { class: 'btn btn-ana', type: 'submit', text: 'Aşıyı ekle' });
  icerikDegistir(form, [
    el('div', { class: 'form-alan' }, [el('label', { for: 'asi_turu_id', text: 'Aşı' }), turSecimi]),
    el('div', { class: 'form-satir' }, [
      el('div', { class: 'form-alan' }, [
        el('label', { for: 'uygulama_tarihi', text: 'Yapıldığı tarih' }),
        el('input', { id: 'uygulama_tarihi', name: 'uygulama_tarihi', type: 'date', max: bugunIso(), value: bugunIso() })
      ]),
      el('div', { class: 'form-alan' }, [
        el('label', { for: 'sonraki_tarih', text: 'Sonraki doz (isteğe bağlı)' }),
        el('input', { id: 'sonraki_tarih', name: 'sonraki_tarih', type: 'date' }),
        el('p', { class: 'form-yardim', text: 'Boş bırakırsan aşı türünün tekrar aralığından hesaplanır.' })
      ])
    ]),
    el('div', { class: 'form-alan' }, [
      el('label', { for: 'uygulayan_yer', text: 'Nerede yapıldı? (isteğe bağlı)' }),
      el('input', { id: 'uygulayan_yer', name: 'uygulayan_yer', type: 'text', maxlength: '100', placeholder: 'Örn. Güneş Veteriner Kliniği' })
    ]),
    el('div', { class: 'form-alan' }, [el('label', { for: 'belge', text: 'Belge (isteğe bağlı: PDF veya fotoğraf)' }), belge]),
    gonder
  ]);

  async function yenile() {
    icerikDegistir(liste, el('div', { class: 'iskelet iskelet-metin' }));
    try {
      const karne = await apiGet(`/api/animals/${hayvan.id}/vaccinations`);
      const tablo = asiKarnesiTablosu(hayvan.ad, karne, { durumGoster: true });
      if (!tablo) {
        icerikDegistir(liste, el('p', { class: 'form-yardim', text: 'Henüz aşı kaydı yok.' }));
        return;
      }
      const silListesi = el('ul', { class: 'liste-yalin', style: { marginTop: '8px' } }, (karne.asilar || []).map((a) => el('li', {
        class: 'satir', style: { justifyContent: 'space-between', gap: '8px' }
      }, [
        el('span', { text: `${a.asi_turu?.ad || 'Aşı'} – ${a.uygulama_tarihi}` }),
        el('button', {
          class: 'btn btn-tehlike', type: 'button',
          onClick: async (olay) => {
            const dugme = olay.currentTarget;
            if (!(await onayIste('Bu aşı kaydı silinecek.', { baslik: 'Aşı silinsin mi?', onayMetni: 'Sil', tehlike: true }))) return;
            await butonBekle(dugme, async () => {
              try {
                await apiDelete(`/api/vaccinations/${a.id}`);
                toast('Aşı kaydı silindi.', 'basari');
                yenile();
              } catch (hata) {
                toast(hataMetni(hata), 'hata');
              }
            });
          }
        }, [ikon('cop'), 'Sil', el('span', { class: 'gizli-erisim', text: `: ${a.asi_turu?.ad || 'aşı'}` })])
      ])));
      icerikDegistir(liste, [tablo, silListesi]);
    } catch (hata) {
      hataGoster(liste, hataMetni(hata), yenile);
    }
  }

  form.addEventListener('submit', async (olay) => {
    olay.preventDefault();
    formHatalariniTemizle(form);
    if (!turSecimi.value) {
      formHatalariniGoster(form, { asi_turu_id: 'Aşı türünü seç.' });
      return;
    }
    const govde = { asi_turu_id: Number(turSecimi.value), uygulama_tarihi: form.elements.uygulama_tarihi.value || bugunIso() };
    if (form.elements.sonraki_tarih.value) govde.sonraki_tarih = form.elements.sonraki_tarih.value;
    if (form.elements.uygulayan_yer.value.trim()) govde.uygulayan_yer = form.elements.uygulayan_yer.value.trim();
    await butonBekle(gonder, async () => {
      let kayit;
      try {
        kayit = await apiPost(`/api/animals/${hayvan.id}/vaccinations`, govde);
      } catch (hata) {
        if (hata instanceof ApiHatasi && hata.durum === 400) formHatalariniGoster(form, hata.alanlar, Object.keys(hata.alanlar).length ? '' : hata.message);
        else formHatalariniGoster(form, {}, hataMetni(hata));
        return;
      }
      if (belge.files?.length) {
        const veri = new FormData();
        veri.append('belge', belge.files[0]);
        try {
          await apiUpload(`/api/vaccinations/${kayit.id}/belge`, veri);
        } catch (hata) {
          toast(`Aşı eklendi ama belge yüklenemedi: ${hataMetni(hata)}`, 'uyari', 7000);
        }
      }
      form.reset();
      form.elements.uygulama_tarihi.value = bugunIso();
      toast('Aşı eklendi.', 'basari');
      yenile();
    });
  });

  await yenile();
}
