/**
 * bundle-primitives.ts
 *
 * Copies shared primitives to all locations that need them:
 *   - /packages/agentic-core-ts/src/primitives/
 *   - /platform/api/src/primitives/
 *
 * Run: npx tsx scripts/bundle-primitives.ts
 */

import * as fs from 'fs';
import * as path from 'path';
import * as readline from 'readline';
import { fileURLToPath } from 'url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

const SHARED_TS = path.join(ROOT, 'shared', 'ts');
const TARGETS = [
  path.join(ROOT, 'packages', 'agentic-core-ts', 'src', 'primitives'),
  path.join(ROOT, 'platform', 'api', 'src', 'primitives'),
];

const MODULES = [
  'agent-brain',
  'policy-engine',
  'tool-registry',
  'session-lane',
  'channel-router',
  'privacy-router',
];

function copyDir(src: string, dest: string): void {
  fs.mkdirSync(dest, { recursive: true });
  const entries = fs.readdirSync(src, { withFileTypes: true });

  for (const entry of entries) {
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);

    if (entry.isDirectory()) {
      copyDir(srcPath, destPath);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

function cleanDir(dir: string): void {
  if (!fs.existsSync(dir)) return;
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  for (const entry of entries) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      cleanDir(fullPath);
      fs.rmdirSync(fullPath);
    } else {
      fs.unlinkSync(fullPath);
    }
  }
}

function confirm(message: string): Promise<boolean> {
  const rl = readline.createInterface({
    input: process.stdin,
    output: process.stdout,
  });

  return new Promise((resolve) => {
    rl.question(`${message} (y/N) `, (answer) => {
      rl.close();
      resolve(answer.toLowerCase() === 'y');
    });
  });
}

async function main() {
  console.log('\n🔧 Primitive Bundler');
  console.log('='.repeat(50));
  console.log(`Shared source: ${SHARED_TS}`);
  console.log('Targets:');
  TARGETS.forEach((t) => console.log(`  - ${t}`));
  console.log('');

  const proceed = await confirm('This will overwrite existing primitives. Continue?');
  if (!proceed) {
    console.log('Aborted.');
    return;
  }

  for (const target of TARGETS) {
    console.log(`\n📦 Processing: ${target}`);

    for (const module of MODULES) {
      const modulePath = path.join(target, module);
      if (fs.existsSync(modulePath)) {
        cleanDir(modulePath);
        console.log(`  ✓ Cleaned: ${module}`);
      }
    }

    for (const module of MODULES) {
      const src = path.join(SHARED_TS, module);
      const dest = path.join(target, module);

      if (!fs.existsSync(src)) {
        console.warn(`  ⚠ Source not found: ${src}`);
        continue;
      }

      copyDir(src, dest);
      console.log(`  ✓ Copied: ${module}`);
    }
  }

  console.log('\n✅ Bundle complete!');
}

main().catch((err) => {
  console.error('Bundle failed:', err);
  process.exit(1);
});
