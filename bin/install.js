#!/usr/bin/env node
"use strict";

const fs = require("fs");
const os = require("os");
const path = require("path");

const SKILL_NAME = "reading-mirror";
const REQUIRED_ENTRIES = [
  "SKILL.md",
  "references",
  "assets",
  "scripts",
  "agents",
];
const SKIP_NAMES = new Set([
  ".git",
  ".gitignore",
  "node_modules",
  ".DS_Store",
  "Thumbs.db",
  "__MACOSX",
  "__pycache__",
  "bin",
  "package.json",
  "package-lock.json",
  "README.md",
  "LICENSE",
]);

function printHelp() {
  console.log(`Usage: npx github:PENGLEI8686/${SKILL_NAME} [options]

Install the ${SKILL_NAME} Agent Skill into a local skills directory.

Options:
  --dest <dir>   Target skills root directory (default: ~/.agents/skills)
  --force        Overwrite an existing ${SKILL_NAME} installation
  -h, --help     Show this help message

Examples:
  npx github:PENGLEI8686/${SKILL_NAME}
  npx github:PENGLEI8686/${SKILL_NAME} -- --force
  npx github:PENGLEI8686/${SKILL_NAME} -- --dest ~/.claude/skills --force
`);
}

function parseArgs(argv) {
  let dest = path.join(os.homedir(), ".agents", "skills");
  let force = false;

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--") {
      continue;
    } else if (arg === "-h" || arg === "--help") {
      printHelp();
      process.exit(0);
    } else if (arg === "--force" || arg === "-f") {
      force = true;
    } else if (arg === "--dest") {
      const next = argv[i + 1];
      if (!next || next.startsWith("-")) {
        console.error("Error: --dest requires a directory path.");
        process.exit(1);
      }
      dest = next.startsWith("~/")
        ? path.join(os.homedir(), next.slice(2))
        : path.resolve(next);
      i += 1;
    } else if (arg.startsWith("--dest=")) {
      const raw = arg.slice("--dest=".length);
      if (!raw) {
        console.error("Error: --dest requires a directory path.");
        process.exit(1);
      }
      dest = raw.startsWith("~/")
        ? path.join(os.homedir(), raw.slice(2))
        : path.resolve(raw);
    } else {
      console.error(`Error: unknown option '${arg}'. Run with --help for usage.`);
      process.exit(1);
    }
  }
  return { dest, force };
}

function shouldSkip(name) {
  return SKIP_NAMES.has(name) || name.startsWith("._");
}

function copyRecursive(src, dst) {
  const stat = fs.statSync(src);
  if (stat.isDirectory()) {
    fs.mkdirSync(dst, { recursive: true });
    for (const entry of fs.readdirSync(src)) {
      if (shouldSkip(entry)) continue;
      copyRecursive(path.join(src, entry), path.join(dst, entry));
    }
  } else if (stat.isFile()) {
    fs.copyFileSync(src, dst);
  }
}

function main() {
  const { dest, force } = parseArgs(process.argv.slice(2));
  const pkgRoot = path.resolve(__dirname, "..");

  for (const req of REQUIRED_ENTRIES) {
    const full = path.join(pkgRoot, req);
    if (!fs.existsSync(full)) {
      console.error(`Error: package is missing required entry '${req}'.`);
      process.exit(1);
    }
  }

  const targetDir = path.join(dest, SKILL_NAME);
  if (fs.existsSync(targetDir)) {
    if (!force) {
      console.error(
        `Error: '${targetDir}' already exists. Re-run with --force to overwrite.`
      );
      process.exit(1);
    }
    fs.rmSync(targetDir, { recursive: true, force: true });
  }

  fs.mkdirSync(targetDir, { recursive: true });
  for (const entry of REQUIRED_ENTRIES) {
    copyRecursive(path.join(pkgRoot, entry), path.join(targetDir, entry));
  }

  // Verify installed files
  const installedSkill = path.join(targetDir, "SKILL.md");
  if (!fs.existsSync(installedSkill)) {
    console.error("Error: installation verification failed (SKILL.md missing).");
    process.exit(1);
  }

  console.log(`Installed ${SKILL_NAME} to: ${targetDir}`);
  console.log(
    "Next step: restart your Agent client or run Force Reload Skills to activate reading-mirror."
  );
}

main();
