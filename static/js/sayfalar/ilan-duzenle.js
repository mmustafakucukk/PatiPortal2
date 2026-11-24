// =============================================================================
// sayfalar/ilan-duzenle.js – İlan düzenleme: ?id=<ilan> (form: ilan-formu.js)
// =============================================================================
import { el, icerikDegistir, sayiParametresi } from '../dom.js';
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { ilanFormuBaslat } from '../ilan-formu.js';
import { sayfaMesaji } from '../kartlar.js';

const kap = document.getElementById('ilan-formu-kap');
const id = sayiParametresi('id');

ustMenuyuYerlestir();
altBilgiyiYerlestir();
if (id) {
  ilanFormuBaslat({ kap, hayvanId: id });
} else {
  icerikDegistir(kap, sayfaMesaji({
    baslik: 'İlan seçilmedi', aciklama: 'Düzenlemek için ilanlarından birini seç.',
    eylemler: [el('a', { class: 'btn btn-ana', href: '/ilanlarim.html', text: 'İlanlarım' })]
  }));
}
