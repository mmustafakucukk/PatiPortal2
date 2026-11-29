// =============================================================================
// sayfalar/yonetim-islem-kayitlari.js – İşlem kayıtları (GET /api/audit-logs, admin)
// Tarih aralığı ve işlem türüne göre filtrelenir; sayfalıdır.
// =============================================================================
import { el, icerikDegistir } from '../dom.js';
import { apiGet, sayfaliYanit } from '../api.js';
import { yonetimSayfasi } from '../yonetim.js';
import { sayfalama } from '../kartlar.js';
import { yukleniyorGoster, hataGoster, bosDurumGoster, hataMetni, tarihSaatFormatla, debounce, sayiFormatla } from '../ui.js';

const SAYFA_BOYUTU = 25;
const form = document.getElementById('filtre');
const liste = document.getElementById('kayit-listesi');
let sayfa = 1;
let istekNo = 0;

baslat();

async function baslat() {
  const kullanici = await yonetimSayfasi('islem-kayitlari');
  if (!kullanici) return;
  for (const ad of ['baslangic', 'bitis', 'islem']) form.elements[ad].disabled = false;
  // Bu sayfada kullanıcı ve kurum filtresi yok
  form.elements.kullanici.closest('.form-alan').hidden = true;
  form.elements.kurum.closest('.form-alan').hidden = true;
  const islemKutusu = form.elements.islem;
  islemKutusu.replaceWith(el('input', { id: 'islem', name: 'islem', type: 'search', maxlength: '50', placeholder: 'Ör. ilan_yayinlandi' }));
  form.addEventListener('submit', (olay) => olay.preventDefault());
  form.addEventListener('change', () => { sayfa = 1; yukle(); });
  form.elements.islem.addEventListener('input', debounce(() => { sayfa = 1; yukle(); }, 300));
  yukle();
}

async function yukle() {
  const no = ++istekNo;
  yukleniyorGoster(liste, 5, 'liste');
  try {
    const sonuc = sayfaliYanit(await apiGet('/api/audit-logs', {
      baslangic: form.elements.baslangic.value,
      bitis: form.elements.bitis.value,
      islem_turu: form.elements.islem.value.trim(),
      sayfa,
      limit: SAYFA_BOYUTU
    }));
    if (no !== istekNo) return;
    sayfa = sonuc.sayfa;
    if (!sonuc.kayitlar.length) {
      bosDurumGoster(liste, { baslik: 'Bu filtrelere uyan kayıt yok', ikon: 'liste' });
      return;
    }
    icerikDegistir(liste, [
      el('p', { class: 'sonuc-ozeti', text: `${sayiFormatla(sonuc.toplam)} kayıt` }),
      el('div', { class: 'tablo-kap' }, [
        el('table', { class: 'tablo' }, [
          el('caption', { class: 'gizli-erisim', text: 'İşlem kayıtları' }),
          el('thead', {}, [el('tr', {}, ['Tarih', 'Kullanıcı', 'İşlem', 'Hedef', 'IP'].map((b) => el('th', { scope: 'col', text: b })))]),
          el('tbody', {}, sonuc.kayitlar.map((k) => el('tr', {}, [
            el('td', { 'data-etiket': 'Tarih', text: tarihSaatFormatla(k.tarih) }),
            el('td', { 'data-etiket': 'Kullanıcı', text: k.kullanici?.ad_soyad || 'Sistem' }),
            el('td', { 'data-etiket': 'İşlem', text: k.islem_turu }),
            el('td', { 'data-etiket': 'Hedef', text: k.hedef_tablo ? `${k.hedef_tablo}${k.hedef_id ? ` #${k.hedef_id}` : ''}` : '—' }),
            el('td', { 'data-etiket': 'IP', text: k.ip_adresi || '—' })
          ])))
        ])
      ]),
      sayfalama(sonuc.sayfa, sonuc.sayfa_sayisi, (yeni) => { sayfa = yeni; yukle(); })
    ]);
  } catch (hata) {
    if (no !== istekNo) return;
    hataGoster(liste, hataMetni(hata), yukle);
  }
}
