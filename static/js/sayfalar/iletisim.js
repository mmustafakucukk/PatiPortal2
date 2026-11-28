// =============================================================================
// sayfalar/iletisim.js – İletişim: site yöneticisine doğrudan mesaj
//   POST /api/conversations/destek { metin }  → yöneticiyle konuşma (yoksa açılır)
// Yanıtlar Mesajlar sayfasında aynı konuşmaya gelir.
// =============================================================================
import { el, ikon, icerikDegistir } from '../dom.js';
import { apiPost } from '../api.js';
import { mevcutKullanici, moderatorMu, girisAdresi } from '../auth.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { hataMetni, butonBekle, formHatalariniGoster, formHatalariniTemizle } from '../ui.js';

const kap = document.getElementById('iletisim-kap');

ustMenuyuYerlestir();
altBilgiyiYerlestir();
baslat();

async function baslat() {
  const kullanici = await mevcutKullanici().catch(() => null);

  if (!kullanici) {
    icerikDegistir(kap, bilgi('Mesaj göndermek için giriş yap', 'Yöneticiye yazabilmek ve yanıtı görebilmek için hesabına giriş yapmalısın.', [
      el('a', { class: 'btn btn-ana', href: girisAdresi(), text: 'Giriş yap' }),
      el('a', { class: 'btn btn-cerceve', href: '/kayit.html', text: 'Kayıt ol' })
    ]));
    return;
  }
  if (moderatorMu(kullanici)) {
    icerikDegistir(kap, bilgi('Gelen iletişim mesajları', 'Kullanıcıların bu sayfadan gönderdiği mesajlar Mesajlar sayfanda "İletişim" olarak görünür; oradan yanıtlayabilirsin.', [
      el('a', { class: 'btn btn-ana', href: '/mesajlar.html', text: 'Mesajlara git' })
    ]));
    return;
  }
  if (!kullanici.eposta_dogrulandi) {
    icerikDegistir(kap, bilgi('Önce e-postanı doğrula', 'Mesaj gönderebilmek için e-posta adresini doğrulaman gerekir.', [
      el('a', { class: 'btn btn-ana', href: '/eposta-dogrula.html', text: 'E-postanı doğrula' })
    ]));
    return;
  }

  const konu = el('select', { id: 'konu', name: 'konu' }, ['Soru', 'Öneri', 'Sorun bildirimi', 'Şikayet', 'KVKK talebi', 'Diğer'].map((k) => el('option', { value: k, text: k })));
  const metin = el('textarea', { id: 'metin', name: 'metin', rows: '6', maxlength: '950', required: true, placeholder: 'Mesajını yaz…' });
  const gonder = el('button', { class: 'btn btn-ana btn-buyuk', type: 'submit' }, [ikon('mesaj'), 'Yöneticiye gönder']);
  const form = el('form', { class: 'iletisim-formu', novalidate: true }, [
    el('div', { class: 'form-alan' }, [el('label', { for: 'konu', text: 'Konu' }), konu]),
    el('div', { class: 'form-alan' }, [el('label', { for: 'metin', text: 'Mesajın' }), metin]),
    gonder
  ]);
  form.addEventListener('submit', async (olay) => {
    olay.preventDefault();
    formHatalariniTemizle(form);
    const yazi = metin.value.trim();
    if (yazi.length < 5) {
      formHatalariniGoster(form, { metin: 'Mesajın en az 5 karakter olmalı.' });
      return;
    }
    await butonBekle(gonder, async () => {
      try {
        const konusma = await apiPost('/api/conversations/destek', { metin: `[${konu.value}] ${yazi}` });
        window.location.href = `/mesajlar.html?id=${encodeURIComponent(konusma.id)}`;
      } catch (hata) {
        formHatalariniGoster(form, {}, hataMetni(hata));
      }
    });
  });
  icerikDegistir(kap, form);
}

function bilgi(baslik, metin, eylemler = []) {
  return el('div', { class: 'iletisim-bilgi' }, [
    el('h2', { text: baslik }),
    el('p', { text: metin }),
    el('div', { class: 'satir', style: { gap: '12px' } }, eylemler)
  ]);
}
