import { existsSync } from "node:fs";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const localPath = (path) => fileURLToPath(new URL(path, import.meta.url));
const root = localPath("../");
const pkg = "./node_modules/@earendil-works/pi-coding-agent/";
const cli = localPath(pkg + "dist/bundle/cli.js");
const extension = localPath(pkg + "examples/extensions/subagent/index.ts");

if (![cli, extension].every(existsSync)) {
  console.error("Install project Pi first: npm --prefix .pi ci");
  process.exit(1);
}

const args = process.argv.slice(2);
const extensionArgs = ["auth", "mcp"].includes(args[0]) ? [] : ["--extension", extension];
const child = spawn(
  process.execPath,
  [cli, ...extensionArgs, ...args],
  { cwd: root, stdio: "inherit" },
);
child.once("error", (error) => {
  console.error(error.message);
  process.exitCode = 1;
});
child.once("exit", (code, signal) => {
  process.exitCode = code ?? (signal === "SIGINT" ? 130 : 1);
});
