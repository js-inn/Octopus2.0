const { TOKENS, ENDPOINTS } = require("./rates-config.js");

let errors = 0;
let checked = 0;

for (const [tokenName, cfg] of Object.entries(TOKENS)) {
  checked += 1;
  const issues = [];

  const apiGroup = ENDPOINTS[cfg.api];
  if (!apiGroup || typeof apiGroup !== "object") {
    issues.push(`Missing or invalid endpoint group: ENDPOINTS.${cfg.api}`);
  } else {
    const endpoint = apiGroup[cfg.name];
    if (!endpoint || typeof endpoint !== "object") {
      issues.push(`Missing endpoint entry: ENDPOINTS.${cfg.api}.${cfg.name}`);
    } else {
      if (!endpoint.url) {
        issues.push(`Missing url on ENDPOINTS.${cfg.api}.${cfg.name}`);
      }

      const propKeyMap = endpoint.propKey;
      if (!propKeyMap || typeof propKeyMap !== "object") {
        issues.push(`Missing propKey map on ENDPOINTS.${cfg.api}.${cfg.name}`);
      } else if (!Object.prototype.hasOwnProperty.call(propKeyMap, cfg.prop)) {
        issues.push(
          `Property "${cfg.prop}" not found in propKey [${Object.keys(propKeyMap).join(", ")}] on ENDPOINTS.${cfg.api}.${cfg.name}`
        );
      }
    }
  }

  if (!cfg.array || typeof cfg.array.key !== "string" || typeof cfg.array.index !== "number") {
    issues.push(`Invalid array config on token "${tokenName}"`);
  }

  if (!cfg.format || typeof cfg.format.type !== "string") {
    issues.push(`Invalid format config on token "${tokenName}"`);
  }

  if (issues.length > 0) {
    errors += 1;
    console.error(`[FAIL] ${tokenName}:`);
    for (const issue of issues) {
      console.error(`  - ${issue}`);
    }
  } else {
    const mappedField = ENDPOINTS[cfg.api][cfg.name].propKey[cfg.prop];
    const endpointUrl = ENDPOINTS[cfg.api][cfg.name].url;
    console.log(
      `[OK]   ${tokenName} -> ${cfg.api}.${cfg.name} (${cfg.prop} => ${mappedField}) [${cfg.array.key}[${cfg.array.index}]] @ ${endpointUrl}`
    );
  }
}

console.log(`\nSummary: ${checked - errors}/${checked} tokens passed, ${errors} failed.`);
if (errors > 0) {
  process.exitCode = 1;
}
