// npm install sonrası: depoda tutulmayan boş arşiv kaydını oluşturur (dolu olana dokunmaz).
import {existsSync, writeFileSync} from 'node:fs';

const yol = new URL('../src/kit/arsiv.json', import.meta.url);
if (!existsSync(yol)) writeFileSync(yol, '{}\n');
