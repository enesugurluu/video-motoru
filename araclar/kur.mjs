// npm install sonrası: depoda tutulmayan boş arşiv kaydını oluşturur (dolu olana dokunmaz).
import {existsSync, mkdirSync, writeFileSync} from 'node:fs';

const yol = new URL('../public/arsiv/arsiv.json', import.meta.url);
if (!existsSync(yol)) {
  mkdirSync(new URL('.', yol), {recursive: true});
  writeFileSync(yol, '{}\n');
}
