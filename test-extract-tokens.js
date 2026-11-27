const fs = require("fs");
const path = require("path");
const { TOKENS, ENDPOINTS, LOCALE_CONFIG } = require("./rates-config.js");

const SAMPLE_RESPONSES = {
  "gicRates.prime": {
    data: [
      {
        PRIME_RATE: 6.45,
        CHANGED_DATE: "2025-03-13"
      }
    ]
  },
  "gicRates.base": {
    data: [
      { LABEL: "Bank of Canada", RATE: 2.75, DATE: "2025-03-12" },
      { LABEL: "BNS CAD Base", RATE: 4.5, DATE: "2025-03-12" },
      { LABEL: "BNS USD Base", RATE: 5.25, DATE: "2025-03-12" },
      { LABEL: "US Fed", RATE: 4.5, DATE: "2025-03-12" }
    ]
  }
};

function parseCliArgs(argv) {
  let filePath = null;
  let locale = null;

  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === "--file" || arg === "-f") {
      filePath = argv[i + 1] || null;
      i += 1;
    } else if (arg.startsWith("--file=")) {
      filePath = arg.slice("--file=".length);
    } else if (arg.endsWith(".json") || fs.existsSync(arg)) {
      filePath = arg;
    } else if (!locale) {
      locale = arg;
    }
  }

  return {
    filePath,
    locale: locale || (LOCALE_CONFIG && LOCALE_CONFIG.defaultLocale) || "en_ca"
  };
}

function loadPayloads(filePath) {
  if (!filePath) {
    return { responses: SAMPLE_RESPONSES, source: "built-in sample data" };
  }

  const resolved = path.resolve(filePath);
  const rawText = fs.readFileSync(resolved, "utf8");
  const parsed = JSON.parse(rawText);

  return { responses: parsed, source: resolved };
}

function formatRate(value, fmtCfg, localeName) {
  const num = Number(value);
  if (Number.isNaN(num)) return String(value);

  const localeObj = (LOCALE_CONFIG && LOCALE_CONFIG.locales && LOCALE_CONFIG.locales[localeName]) || {};
  const rule = localeObj[fmtCfg.type];

  if (!rule) {
    return `${num} [no "${fmtCfg.type}" rule in ${localeName}]`;
  }

  const precision = typeof rule.precision === "number" ? rule.precision : 2;
  const decimal = rule.decimal || ".";
  const thousand = rule.thousand || ",";
  const percent = fmtCfg.showSymbol && rule.percent ? rule.percent : "";

  const fixed = num.toFixed(precision);
  const [intPart, fracPart] = fixed.split(".");
  const groupedInt = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, thousand);
  const formattedNum = fracPart !== undefined ? `${groupedInt}${decimal}${fracPart}` : groupedInt;

  return `${formattedNum}${percent}`;
}

function formatDate(value, lang = "en") {
  const pattern =
    (LOCALE_CONFIG &&
      LOCALE_CONFIG.dateFormats &&
      LOCALE_CONFIG.dateFormats.rates &&
      LOCALE_CONFIG.dateFormats.rates[lang]) ||
    "YYYY-MM-DD";

  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) {
    return `${value} [unparsed date, pattern: ${pattern}]`;
  }

  const formatted = parsed.toLocaleDateString("en-CA", {
    year: "numeric",
    month: "long",
    day: "numeric",
    timeZone: "UTC"
  });
  return `${formatted} (pattern: ${pattern})`;
}

const { filePath, locale: activeLocale } = parseCliArgs(process.argv.slice(2));
const activeLang = activeLocale.startsWith("fr") ? "fr" : activeLocale.startsWith("es") ? "es" : "en";
const { responses, source } = loadPayloads(filePath);

let extracted = 0;
let missing = 0;

console.log(`Source: ${source}`);
console.log(`Locale: "${activeLocale}" (lang: "${activeLang}")\n`);

for (const [tokenName, cfg] of Object.entries(TOKENS)) {
  const routeKey = `${cfg.api}.${cfg.name}`;
  const endpoint = ENDPOINTS[cfg.api] && ENDPOINTS[cfg.api][cfg.name];
  const apiField = endpoint && endpoint.propKey ? endpoint.propKey[cfg.prop] : undefined;

  const payload =
    responses && Object.prototype.hasOwnProperty.call(responses, routeKey)
      ? responses[routeKey]
      : responses;

  const list = payload && cfg.array ? payload[cfg.array.key] : undefined;
  const item = Array.isArray(list) && cfg.array ? list[cfg.array.index] : undefined;
  const rawValue = item && apiField ? item[apiField] : undefined;

  if (rawValue === undefined || rawValue === null) {
    missing += 1;
    console.error(`[MISS] ${tokenName} -> ${routeKey}.${cfg.array.key}[${cfg.array.index}].${apiField}`);
    continue;
  }

  extracted += 1;
  let rendered = String(rawValue);
  if (cfg.format && cfg.format.type === "date") {
    rendered = formatDate(rawValue, activeLang);
  } else if (cfg.format) {
    rendered = formatRate(rawValue, cfg.format, activeLocale);
  }

  console.log(`[OK]   ${tokenName.padEnd(26)} raw=${String(rawValue).padEnd(10)} -> ${rendered}`);
}

console.log(`\nSummary: ${extracted}/${extracted + missing} tokens extracted, ${missing} missing.`);
if (missing > 0) {
  process.exitCode = 1;
}
