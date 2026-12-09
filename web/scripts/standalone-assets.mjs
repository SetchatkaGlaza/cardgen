// После `next build`: output: 'standalone' не копирует public/ и .next/static — докладываем их,
// чтобы `npm start` (node .next/standalone/server.js) отдавал стили, скрипты и картинки.
import { cpSync, existsSync, rmSync } from 'node:fs'

const S = '.next/standalone'
if (existsSync(S)) {
  rmSync(`${S}/.next/static`, { recursive: true, force: true })
  cpSync('.next/static', `${S}/.next/static`, { recursive: true })
  cpSync('public', `${S}/public`, { recursive: true })
  console.log('standalone: public/ и .next/static скопированы')
}
