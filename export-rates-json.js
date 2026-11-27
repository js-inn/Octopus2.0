const fs = require("fs");
const path = require("path");
const { TOKEN_SELECTOR, TOKEN_SYNTAX, TOKENS, ENDPOINTS, LOCALE_CONFIG } = require("./rates-config.js");

const payload = {
  tokenSelector: TOKEN_SELECTOR,
  tokenSyntax: TOKEN_SYNTAX,
  tokens: TOKENS,
  endpoints: ENDPOINTS,
  locales: Object.keys(LOCALE_CONFIG.locales)
};

const jsonOutput = JSON.stringify(payload, null, 2);
console.log(jsonOutput);

const outPath = path.resolve("rates-summary.json");
fs.writeFileSync(outPath, jsonOutput + "\n", "utf8");
console.error(`Saved JSON to ${outPath}`);
