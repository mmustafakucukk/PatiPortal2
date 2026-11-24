// =============================================================================
// sayfalar/ilan-ver.js – Yeni ilan oluşturma (form: ilan-formu.js)
// =============================================================================
import { ustMenuyuYerlestir, altBilgiyiYerlestir } from '../layout.js';
import { ilanFormuBaslat } from '../ilan-formu.js';

ustMenuyuYerlestir();
altBilgiyiYerlestir();
ilanFormuBaslat({ kap: document.getElementById('ilan-formu-kap') });
