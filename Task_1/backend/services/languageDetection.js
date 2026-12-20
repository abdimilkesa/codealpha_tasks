const { spawn } = require("child_process");
const path = require("path");
const readline = require("readline");
const fs = require("fs");

let worker = null;
let pendingRequests = [];

function startWorker() {
  if (worker) return;

  const configuredPythonPath = process.env.PYTHON_PATH;
  const venvPythonPath = path.join(
    __dirname,
    "..",
    ".venv",
    "Scripts",
    "python.exe"
  );
  const pythonPath =
    configuredPythonPath ||
    (fs.existsSync(venvPythonPath) ? venvPythonPath : "python");

  const scriptPath = path.join(__dirname, "..", "glotlid_worker.py");

  worker = spawn(pythonPath, [scriptPath], {
    cwd: path.join(__dirname, ".."),
    windowsHide: true,
    stdio: ["pipe", "pipe", "pipe"],
  });

  const output = readline.createInterface({
    input: worker.stdout,
  });

  output.on("line", (line) => {
    try {
      const result = JSON.parse(line);
      const request = pendingRequests.shift();

      if (request) {
        if (result.error) {
          request.reject(new Error(result.error));
        } else {
          request.resolve(result);
        }
      }
    } catch (error) {
      console.error("Invalid Python response:", line);
    }
  });

  worker.stderr.on("data", (data) => {
    console.log("[GlotLID]", data.toString().trim());
  });

  worker.on("error", (error) => {
    console.error("Failed to start GlotLID worker:", error.message);
    worker = null;

    while (pendingRequests.length) {
      pendingRequests.shift().reject(error);
    }
  });

  worker.on("exit", (code) => {
    console.error(`GlotLID worker exited with code ${code}`);
    worker = null;

    while (pendingRequests.length) {
      pendingRequests
        .shift()
        .reject(new Error("GlotLID worker stopped unexpectedly."));
    }
  });
}

function detectLanguage(text) {
  return new Promise((resolve, reject) => {
    if (typeof text !== "string" || !text.trim()) {
      return resolve(null);
    }

    // Ethiopic script is a strong, deterministic Amharic signal. Check it
    // locally so Amharic detection does not depend on the Python worker.
    if (/[\u1200-\u137F]/u.test(text)) {
      return resolve("am");
    }

    // Arabic script text is an equally strong local signal.
    if (/[\u0600-\u06FF]/u.test(text)) {
      return resolve("ar");
    }

    startWorker();

    pendingRequests.push({
      resolve: (result) => resolve(result.language),
      reject,
    });

    worker.stdin.write(
      JSON.stringify({ text: text.trim() }) + "\n",
      (error) => {
        if (error) {
          const index = pendingRequests.findIndex(
            (request) => request.reject === reject
          );

          if (index !== -1) {
            pendingRequests.splice(index, 1);
          }

          reject(error);
        }
      }
    );
  });
}

module.exports = { detectLanguage };
