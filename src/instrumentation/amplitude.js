import { init } from '@amplitude/analytics-node';

const key = process.env.AMPLITUDE_API_KEY;
if (!key) {
  console.error('[amplitude] AMPLITUDE_API_KEY is not set — no events will be sent');
} else {
  // serverZone is 'US' by default; pass 'EU' only for EU-residency projects.
  init(key, { serverZone: 'US' });
}
