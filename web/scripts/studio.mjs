import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../../", import.meta.url));
const web = fileURLToPath(new URL("../", import.meta.url));
const next = fileURLToPath(new URL("../node_modules/next/dist/bin/next", import.meta.url));
if (!existsSync(next)) {
  console.error("Установите зависимости: npm --prefix web ci");
  process.exit(1);
}
const python = process.env.STUDIO_PYTHON || (process.platform === "win32" ? "python" : "python3");
const live = process.argv.includes("--local-sirius") ? ["--local-sirius"] : [];
const apiPort = process.env.STUDIO_API_PORT || "8772";
const webPort = process.env.STUDIO_WEB_PORT || "3002";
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
launch(python, ["-B", "backend/server.py", "--port", apiPort, ...live], root);
launch(process.execPath, [next, process.argv.includes("--production") ? "start" : "dev", "--hostname", "127.0.0.1", "--port", webPort], web);
