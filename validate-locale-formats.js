const { TOKENS, LOCALE_CONFIG } = require("./rates-config.js");

const locales = LOCALE_CONFIG && LOCALE_CONFIG.locales ? LOCALE_CONFIG.locales : {};
const localeNames = Object.keys(locales);
const rateDateFormats =
  (LOCALE_CONFIG && LOCALE_CONFIG.dateFormats && LOCALE_CONFIG.dateFormats.rates) || {};

let checked = 0;
let failures = 0;

if (localeNames.length === 0) {
  console.error("[FAIL] No locales found in LOCALE_CONFIG.locales.");
  process.exitCode = 1;
} else {
  for (const [tokenName, cfg] of Object.entries(TOKENS)) {
    checked += 1;
    const fmtType = cfg && cfg.format ? cfg.format.type : undefined;
    const missingLocales = [];

    if (!fmtType || typeof fmtType !== "string") {
      failures += 1;
      console.error(`[FAIL] ${tokenName}: missing format.type`);
      continue;
    }

    if (fmtType === "date") {
      const hasAnyDateFormat = Object.keys(rateDateFormats).length > 0;
      if (!hasAnyDateFormat) {
        failures += 1;
        console.error(`[FAIL] ${tokenName} (type: "date"): no dateFormats.rates configured`);
      } else {
        console.log(
          `[OK]   ${tokenName} (type: "date") -> supported via dateFormats.rates [${Object.keys(rateDateFormats).join(", ")}]`
        );
      }
      continue;
    }

    for (const locName of localeNames) {
      const locObj = locales[locName] || {};
      if (!Object.prototype.hasOwnProperty.call(locObj, fmtType)) {
        missingLocales.push(locName);
      }
    }

    if (missingLocales.length > 0) {
      failures += 1;
      console.error(
        `[FAIL] ${tokenName} (type: "${fmtType}"): missing in locales [${missingLocales.join(", ")}]`
      );
    } else {
      console.log(
        `[OK]   ${tokenName} (type: "${fmtType}") -> supported across all locales [${localeNames.join(", ")}]`
      );
    }
  }

  console.log(`\nSummary: ${checked - failures}/${checked} tokens passed across ${localeNames.length} locales, ${failures} failed.`);
  if (failures > 0) {
    process.exitCode = 1;
  }
}
