import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { resolve } from "node:path";
import { parseArgs } from "node:util";

const root = fileURLToPath(new URL("../../", import.meta.url));
const web = fileURLToPath(new URL("../", import.meta.url));
const next = fileURLToPath(new URL("../node_modules/next/dist/bin/next", import.meta.url));
if (!existsSync(next)) {
  console.error("Установите зависимости: npm --prefix web ci");
  process.exit(1);
}
const python = process.env.STUDIO_PYTHON || (process.platform === "win32" ? "python" : "python3");
const { values } = parseArgs({ options: {
  "local-sirius": { type: "boolean" },
  "preview-archive": { type: "string" },
} });
const serverArgs = values["local-sirius"] ? ["--local-sirius"] : [];
if (values["preview-archive"]) serverArgs.push("--preview-archive", resolve(values["preview-archive"]));
const children = [];
let stopping = false;

function stop(code) {
  if (stopping) return;
  stopping = true;
  process.exitCode = code;
  for (const child of children) child.kill();
}

function launch(command, args, cwd) {
  const child = spawn(command, args, { cwd, stdio: "inherit" });
  children.push(child);
  child.once("error", (error) => {
    console.error(error.message);
    stop(1);
  });
  child.once("exit", (code) => stop(code ?? 0));
}

process.once("SIGINT", () => stop(0));
process.once("SIGTERM", () => stop(0));
launch(python, ["-B", "backend/server.py", ...serverArgs], root);
launch(process.execPath, [next, "dev", "--hostname", "127.0.0.1", "--port", "3002"], web);
