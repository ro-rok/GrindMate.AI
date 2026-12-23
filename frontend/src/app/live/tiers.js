// The same company groups as the current app (data/companyPriority.ts).
const T = {
  top: 'Google|Meta|Amazon|Microsoft|Apple|Netflix|OpenAI|Uber|Stripe|Databricks|Snowflake|Atlassian|Salesforce|Palantir|Coinbase|DoorDash|Airbnb|LinkedIn|Nvidia|Oracle|Walmart Labs',
  quant: 'Jane Street|Citadel|Hudson River Trading|Two Sigma|Jump Trading|DRW|IMC|Optiver|AQR', india: 'Flipkart|Swiggy|Zomato|Razorpay|PhonePe|Paytm|Meesho|CRED|Zerodha|Myntra'
};
const at = new Map(); let i = 0; for (const [k, v] of Object.entries(T)) for (const n of v.split('|')) at.set(n.toLowerCase(), [k, i++]);
export const groupOf = (n) => at.get(n.toLowerCase().trim())?.[0] || 'other';
export const byTier = (a, b) => (at.get(a.name.toLowerCase().trim())?.[1] ?? 999) - (at.get(b.name.toLowerCase().trim())?.[1] ?? 999) || a.name.localeCompare(b.name);
