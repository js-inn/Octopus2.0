const TOKEN_SELECTOR = ".dynamic-token";
const TOKEN_SYNTAX = { symbolStart: "[", symbolEnd: "]" };

const TOKENS = {
  prime_rate: { api: "gicRates", name: "prime", prop: "rate", array: { key: "data", index: 0 }, format: { type: "rateMed", showSymbol: true } },
  prime_rate_date: { api: "gicRates", name: "prime", prop: "date", array: { key: "data", index: 0 }, format: { type: "date" } },
  bank_of_canada_rate: { api: "gicRates", name: "base", prop: "rate", array: { key: "data", index: 0 }, format: { type: "rateMed", showSymbol: true } },
  bank_of_canada_rate_date: { api: "gicRates", name: "base", prop: "date", array: { key: "data", index: 0 }, format: { type: "date" } },
  cad_bns_rate: { api: "gicRates", name: "base", prop: "rate", array: { key: "data", index: 1 }, format: { type: "rateMed", showSymbol: true } },
  cad_bns_rate_date: { api: "gicRates", name: "base", prop: "date", array: { key: "data", index: 1 }, format: { type: "date" } },
  usd_bns_rate: { api: "gicRates", name: "base", prop: "rate", array: { key: "data", index: 2 }, format: { type: "rateMed", showSymbol: true } },
  usd_bns_rate_date: { api: "gicRates", name: "base", prop: "date", array: { key: "data", index: 2 }, format: { type: "date" } },
  usd_fed_rate: { api: "gicRates", name: "base", prop: "rate", array: { key: "data", index: 3 }, format: { type: "rateMed", showSymbol: true } },
  usd_fed_rate_date: { api: "gicRates", name: "base", prop: "date", array: { key: "data", index: 3 }, format: { type: "date" } }
};

const BASE_URL = "https://dmtsms.scotiabank.com";
const isLocal = typeof window !== "undefined" && window.location && window.location.href.includes("localhost");
const localOrRemote = (path) =>
  isLocal ? `/etc/designs/bns/data/${path}.json` : `${BASE_URL}/${path}`;

const ENDPOINTS = {
  gicRates: {
    base: {
      url: `${BASE_URL}/api/rates/daily/benchmark`,
      propKey: { label: "LABEL", rate: "RATE", date: "DATE" }
    },
    prime: {
      url: `${BASE_URL}/api/rates/daily/prime`,
      propKey: { rate: "PRIME_RATE", date: "CHANGED_DATE" }
    },
    stnr: `${BASE_URL}/api/rates/daily/snonredeemable`,
    ltnr: `${BASE_URL}/api/rates/daily/lnonredeemgic`,
    cashable: `${BASE_URL}/api/rates/daily/cashablegic`,
    guaranteedIncome: `${BASE_URL}/api/rates/daily/gio`,
    special: `${BASE_URL}/api/rates/daily/specialgic`,
    ipgicCurrent: `${BASE_URL}/api/rates/daily/ipgicc`,
    ipgicMatured: `${BASE_URL}/api/rates/daily/ipgicm`,
    marketLinked: localOrRemote("api/rates/daily/mlgic")
  },
  fxRates: {
    url: `${BASE_URL}/rates/fxr/getRates`,
    fields: ["EFFECTIVE_DATE", "CURRENCY_CODE", "CLIENT_BUY", "CLIENT_SELL"]
  },
  mortgageRates: {
    variable: `${BASE_URL}/api/rates/daily/varmortgage`,
    standard: `${BASE_URL}/api/rates/daily/nonspecialmortgage`,
    closedTermFixed: `${BASE_URL}/api/rates/daily/varmortgage`
  },
  d2dRates: {
    momentumSavings: `${BASE_URL}/api/rates/daily/momsaving`,
    momentumPlusSavings: `${BASE_URL}/api/rates/daily/mompsaving`,
    nonSpecializedAccountRates: `${BASE_URL}/api/rates/daily/nonspecialaccountnew`
  },
  epgic: {
    growthCurrent: `${BASE_URL}/api/rates/daily/epgrc`,
    growthMatured: `${BASE_URL}/api/rates/daily/epgrm`,
    incomeCurrent: `${BASE_URL}/api/rates/daily/epcic`,
    incomeMatured: `${BASE_URL}/api/rates/daily/epcim`
  },
  mutualFunds: {
    usdExchangeRates: `${BASE_URL}/api/rates/mfr/us`,
    priceTablesRates: localOrRemote("api/rates/mfr/ca"),
    fundFacts: `${BASE_URL}/api/rates/mfr/ff`,
    ratesOfReturn: localOrRemote("api/rates/mfr/ror"),
    monthlyDistribution: localOrRemote("api/rates/mfr/dist"),
    annualDistributions: `${BASE_URL}/api/rates/mfr/dist`
  },
  accountRates: {
    businessAccountRates: `${BASE_URL}/api/rates/daily/businessaccount`,
    businessRightSize: `${BASE_URL}/api/rates/daily/businessrightsize`
  },
  pressRelease: {
    en: "https://scotiabank.investorroom.com/api/newsfeed_releases/list.php?format=json",
    fr: "https://scotiabank-fr.investorroom.com/api/newsfeed_releases/list.php?format=json",
    es: "https://scotiabank-es.investorroom.com/api/newsfeed_releases/list.php?format=json"
  }
};

const LOCALE_CONFIG = {
  defaultLocale: "en_ca",
  dateFormats: {
    base: { en: "YYYY-M-D", fr: "YYYY-M-D" },
    rates: { en: "MMMM D, YYYY", fr: "D MMMM YYYY", es: "MMMM D, YYYY" },
    inceptDate: { en: "MMM YYYY", fr: "MMMM YYYY" },
    funds: { en: "dddd, MMMM D, YYYY", fr: "D MMMM YYYY" }
  },
  locales: {
    en_ca: {
      currency: { symbol: "$", format: "%s%v", decimal: ".", thousand: ",", precision: 0 },
      currencyReg: { symbol: "$", format: "%s%v", decimal: ".", thousand: ",", precision: 2 },
      currencyMed: { symbol: "$", format: "%s%v", decimal: ".", thousand: ",", precision: 3 },
      currencyLong: { symbol: "$", format: "%s%v", decimal: ".", thousand: ",", precision: 4 },
      float: { precision: 6, thousand: ",", decimal: "." },
      rate: { precision: 2, thousand: ",", decimal: ".", percent: "%" },
      rateMed: { precision: 3, thousand: ",", decimal: ".", percent: "%" },
      rateLong: { precision: 4, thousand: ",", decimal: ".", percent: "%" },
      points: { precision: 0, thousand: ",", decimal: "." }
    },
    fr_ca: {
      currency: { symbol: "$", format: "%v %s", decimal: ",", thousand: " ", precision: 0 },
      currencyReg: { symbol: "$", format: "%v %s", decimal: ",", thousand: " ", precision: 2 },
      currencyMed: { symbol: "$", format: "%v %s", decimal: ",", thousand: " ", precision: 3 },
      float: { precision: 6, thousand: " ", decimal: "," },
      rate: { precision: 2, thousand: " ", decimal: ",", percent: " %" },
      rateMed: { precision: 3, thousand: " ", decimal: ",", percent: " %" },
      rateLong: { precision: 4, thousand: " ", decimal: ",", percent: " %" },
      points: { precision: 0, thousand: " ", decimal: "," }
    },
    es_mx: {
      currency: { symbol: "$", format: "%s%v", decimal: ".", thousand: ",", precision: 0 },
      float: { precision: 6, thousand: ",", decimal: "." },
      rate: { precision: 2, thousand: ",", decimal: ".", percent: "%" },
      points: { precision: 0, thousand: ",", decimal: "." }
    }
  }
};

if (typeof module !== "undefined" && module.exports) {
  module.exports = { TOKEN_SELECTOR, TOKEN_SYNTAX, TOKENS, ENDPOINTS, LOCALE_CONFIG };
}
