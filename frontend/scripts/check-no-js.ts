// Fails if any JavaScript source file exists in the frontend (TypeScript only).
import { readdirSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'

const ROOT = join(import.meta.dirname, '..')
const IGNORED_DIRS = new Set(['node_modules', 'dist', '.git'])
const JS_EXTENSIONS = /\.(js|jsx|mjs|cjs)$/

function findJsFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    if (IGNORED_DIRS.has(name)) return []
    const full = join(dir, name)
    if (statSync(full).isDirectory()) return findJsFiles(full)
    return JS_EXTENSIONS.test(name) ? [relative(ROOT, full)] : []
  })
}

const offenders = findJsFiles(ROOT)
if (offenders.length > 0) {
  console.error('JavaScript files are not allowed; convert to TypeScript:\n  ' + offenders.join('\n  '))
  process.exit(1)
}
console.log('check-no-js: OK (TypeScript only)')
